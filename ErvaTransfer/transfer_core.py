"""ErvaTransfer: authenticated encrypted local network transfer; no cloud/telemetry."""
from __future__ import annotations
import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import shutil
import socket
import struct
import threading
import time
from pathlib import Path, PurePosixPath

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VERSION = "1.0.0"
PORT, DISCOVERY_PORT = 48770, 48771
MAGIC, CHUNK = b"EVT1", 128 * 1024
MAX_MSG, MAX_FILES, MAX_BYTES = 1024 * 1024, 20000, 2 * 1024**4


class TransferError(Exception):
    pass


def local_peer(host):
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_link_local or any(ip in ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def secret_code():
    s = base64.b32encode(secrets.token_bytes(12)).decode().rstrip("=")
    return "-".join(s[i:i+4] for i in range(0, len(s), 4))


def code_bytes(text):
    s = "".join(c for c in text.upper() if c not in " -")
    if len(s) != 20 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in s):
        raise TransferError("Eşleştirme kodu 20 karakter olmalı.")
    return s.encode("ascii")


def valid_rel(name):
    if not isinstance(name, str) or len(name) > 2048 or "\\" in name or "\x00" in name or name.startswith("/"):
        raise TransferError("Güvensiz dosya yolu.")
    p = PurePosixPath(name)
    if not name or p.as_posix() != name or len(p.parts) > 32:
        raise TransferError("Geçersiz göreli yol.")
    reserved = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1,10)} | {f"LPT{i}" for i in range(1,10)}
    for x in p.parts:
        if x in ("", ".", "..") or len(x) > 240 or ":" in x or x.endswith((" ", ".")) or x.upper().split(".")[0] in reserved:
            raise TransferError("Güvensiz yol bileşeni.")
    return p


def check(cancel):
    if cancel is not None and cancel.is_set():
        raise InterruptedError("İşlem iptal edildi.")


def exact(sock, size, cancel=None):
    data = bytearray()
    deadline = time.monotonic() + 180
    while len(data) < size:
        check(cancel)
        try:
            part = sock.recv(size-len(data))
        except socket.timeout as e:
            if time.monotonic() >= deadline:
                raise TransferError("Bağlantı zaman aşımına uğradı.") from e
            continue
        if not part:
            raise TransferError("Bağlantı kesildi.")
        data.extend(part)
        deadline = time.monotonic() + 180
    return bytes(data)


class Channel:
    """AES-GCM per frame, unique monotonic 96-bit nonce in each direction."""
    def __init__(self, conn, key, server):
        self.conn, self.aes = conn, AESGCM(key)
        self.tx = b"SRVR" if server else b"CLNT"
        self.rx = b"CLNT" if server else b"SRVR"
        self.tx_n, self.rx_n = 0, 0

    def send(self, kind, payload):
        if len(payload) > MAX_MSG or (kind == b"B" and len(payload) > CHUNK):
            raise TransferError("Paket boyut sınırı.")
        nonce = self.tx + self.tx_n.to_bytes(8,"big")
        self.tx_n += 1
        block = self.aes.encrypt(nonce, kind+payload, MAGIC)
        self.conn.sendall(struct.pack("!I",len(block))+block)

    def recv(self, cancel=None):
        size = struct.unpack("!I", exact(self.conn,4,cancel))[0]
        if size < 17 or size > MAX_MSG+32:
            raise TransferError("Geçersiz paket boyutu.")
        block = exact(self.conn,size,cancel)
        nonce = self.rx + self.rx_n.to_bytes(8,"big")
        self.rx_n += 1
        try:
            plain = self.aes.decrypt(nonce,block,MAGIC)
        except Exception as e:
            raise TransferError("Kod hatalı veya şifreli veri bozulmuş.") from e
        if plain[:1] not in (b"J", b"B"):
            raise TransferError("Bilinmeyen paket.")
        return plain[:1],plain[1:]

    def put(self, value):
        payload = json.dumps(value, ensure_ascii=False, separators=(",",":")).encode()
        self.send(b"J",payload)

    def get(self, cancel=None):
        kind, data = self.recv(cancel)
        if kind != b"J":
            raise TransferError("Beklenmeyen veri paketi.")
        try:
            result = json.loads(data)
        except (ValueError,UnicodeError) as e:
            raise TransferError("Geçersiz meta veri.") from e
        if not isinstance(result,dict):
            raise TransferError("Geçersiz mesaj.")
        return result


def handshake(conn, code, server=False, cancel=None):
    token = code_bytes(code)
    if server:
        if exact(conn,4,cancel) != MAGIC:
            raise TransferError("Protokol eşleşmiyor.")
        client = exact(conn,16,cancel)
        host = secrets.token_bytes(16)
        conn.sendall(host)
    else:
        client = secrets.token_bytes(16)
        conn.sendall(MAGIC+client)
        host = exact(conn,16,cancel)
    key = hashlib.sha256(b"ERVA-TRANSFER-1-"+token+client+host).digest()
    ch = Channel(conn,key,server)
    if server:
        ch.put({"type":"hello","version":VERSION})
    elif ch.get(cancel).get("type") != "hello":
        raise TransferError("Cihaz doğrulanamadı.")
    return ch


def inventory(files=None, folder=None):
    if bool(files) == bool(folder):
        raise TransferError("Dosyaları veya tek bir klasörü seçin.")
    entries, dirs = [], set()
    if folder:
        base = Path(folder).absolute()
        if base.is_symlink() or not base.is_dir():
            raise TransferError("Klasör geçersiz.")
        root = valid_rel(base.name).as_posix()
        dirs.add(root)
        for parent, subdirs, names in os.walk(base,followlinks=False):
            for d in subdirs:
                p = Path(parent)/d
                if p.is_symlink():
                    raise TransferError("Sembolik bağlantı aktarılamaz.")
                dirs.add((PurePosixPath(root)/p.relative_to(base).as_posix()).as_posix())
            for n in names:
                p = Path(parent)/n
                entries.append((p,(PurePosixPath(root)/p.relative_to(base).as_posix()).as_posix()))
                if len(entries) > MAX_FILES:
                    raise TransferError("Dosya sayısı sınırı aşıldı.")
    else:
        dirs.add("Dosyalar")
        entries = [(Path(p).absolute(),f"Dosyalar/{Path(p).name}") for p in files]
    seen, data, total = set(), [], 0
    for path, rel in entries:
        key = valid_rel(rel).as_posix().casefold()
        if key in seen or path.is_symlink() or not path.is_file():
            raise TransferError("Tekrarlanan/geçersiz dosya: "+str(path))
        seen.add(key)
        stat = path.stat()
        total += stat.st_size
        if total > MAX_BYTES:
            raise TransferError("Aktarım boyutu sınırı aşıldı.")
        data.append((path,rel,stat.st_size,stat.st_mtime_ns))
    for d in dirs:
        valid_rel(d)
    if len(dirs) > MAX_FILES:
        raise TransferError("Klasör sayısı sınırı aşıldı.")
    data.sort(key=lambda v:v[1])
    offer = {"type":"offer","name":socket.gethostname()[:64],
             "files":[{"path":rel,"size":size} for _,rel,size,_ in data],
             "dirs":sorted(dirs),"bytes":total}
    if len(json.dumps(offer,ensure_ascii=False).encode()) > MAX_MSG:
        raise TransferError("Klasör listesi çok büyük.")
    return offer,data


def verify_offer(offer):
    if offer.get("type") != "offer" or not isinstance(offer.get("files"),list) or not isinstance(offer.get("dirs"),list):
        raise TransferError("Geçersiz teklif.")
    if len(offer["files"]) > MAX_FILES or len(offer["dirs"]) > MAX_FILES:
        raise TransferError("Çok fazla giriş.")
    seen, total = set(), 0
    for d in offer["dirs"]:
        k = valid_rel(d).as_posix().casefold()
        if k in seen:
            raise TransferError("Tekrarlanan klasör.")
        seen.add(k)
    for f in offer["files"]:
        if not isinstance(f,dict) or type(f.get("size")) is not int or not 0 <= f["size"] <= MAX_BYTES:
            raise TransferError("Geçersiz dosya boyutu.")
        k = valid_rel(f.get("path")).as_posix().casefold()
        if k in seen:
            raise TransferError("Yol çakışması.")
        seen.add(k)
        total += f["size"]
    if total > MAX_BYTES or total != offer.get("bytes"):
        raise TransferError("Toplam boyut uyuşmuyor.")
    return total


def send(host,port,code,files=None,folder=None,cancel=None,progress=None):
    if not local_peer(host):
        raise TransferError("Yalnız yerel/özel IPv4 adreslerine izin verilir.")
    code_bytes(code)
    offer,entries = inventory(files,folder)
    with socket.create_connection((host,int(port)),timeout=12) as conn:
        conn.settimeout(4)
        ch = handshake(conn,code,cancel=cancel)
        ch.put(offer)
        response = ch.get(cancel)
        if response.get("type") != "accepted":
            raise TransferError(str(response.get("message","Alıcı reddetti.")))
        done = 0
        for path,rel,size,mtime in entries:
            check(cancel)
            if path.is_symlink() or path.stat().st_size != size or path.stat().st_mtime_ns != mtime:
                raise TransferError("Kaynak dosya değiştirildi.")
            sha = hashlib.sha256()
            sent = 0
            with path.open("rb") as source:
                while sent < size:
                    check(cancel)
                    block = source.read(min(CHUNK,size-sent))
                    if not block:
                        raise TransferError("Kaynak dosya eksildi.")
                    sha.update(block)
                    ch.send(b"B",block)
                    sent += len(block)
                    done += len(block)
                    if progress:
                        progress(done,offer["bytes"],rel)
            if path.stat().st_size != size or path.stat().st_mtime_ns != mtime:
                raise TransferError("Dosya aktarım sırasında değişti.")
            ch.put({"type":"hash","path":rel,"sha256":sha.hexdigest()})
        ch.put({"type":"done"})
        response = ch.get(cancel)
        if response.get("type") != "complete":
            raise TransferError(str(response.get("message","Alıcı doğrulaması başarısız.")))
        return {"bytes":done,"files":len(entries)}


class Receiver:
    def __init__(self,destination,on_offer,progress=None,on_event=None,code=None,port=PORT):
        self.destination = Path(destination).absolute()
        if self.destination.is_symlink() or not self.destination.is_dir():
            raise TransferError("Geçerli hedef klasörü seçin.")
        self.code = code or secret_code()
        code_bytes(self.code)
        self.on_offer,self.progress,self.on_event = on_offer,progress,on_event
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.current = None
        self.workers = []
        self.sock = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        self.sock.bind(("0.0.0.0",int(port)))
        self.sock.listen(5)
        self.sock.settimeout(.4)
        self.port = self.sock.getsockname()[1]
        self.server_thread = threading.Thread(target=self._serve,daemon=True)
        self.discovery_thread = threading.Thread(target=self._discover,daemon=True)
        self.server_thread.start()
        self.discovery_thread.start()

    def _emit(self,kind,value):
        if self.on_event:
            self.on_event(kind,value)

    def _serve(self):
        while not self.stop_event.is_set():
            try:
                conn,addr = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            if not local_peer(addr[0]) or not self.lock.acquire(False):
                conn.close()
                continue
            self.current = conn
            t = threading.Thread(target=self._handle,args=(conn,addr),daemon=True)
            self.workers.append(t)
            t.start()

    def _handle(self,conn,addr):
        stage = None
        try:
            with conn:
                conn.settimeout(4)
                ch = handshake(conn,self.code,server=True,cancel=self.stop_event)
                offer = ch.get(self.stop_event)
                total = verify_offer(offer)
                if self.stop_event.is_set() or not self.on_offer(addr[0],offer):
                    ch.put({"type":"rejected","message":"Alıcı izin vermedi."})
                    return
                if shutil.disk_usage(self.destination).free < total+16*1024*1024:
                    raise TransferError("Diskte yeterli alan yok.")
                stage = self.destination/(".ErvaTransfer-"+secrets.token_hex(8)+".partial")
                stage.mkdir(mode=0o700)
                ch.put({"type":"accepted"})
                for dirname in offer["dirs"]:
                    (stage/valid_rel(dirname)).mkdir(parents=True,exist_ok=True)
                done = 0
                for info in offer["files"]:
                    p = stage/valid_rel(info["path"])
                    p.parent.mkdir(parents=True,exist_ok=True)
                    sha,remaining = hashlib.sha256(), info["size"]
                    with p.open("xb") as output:
                        while remaining:
                            kind,block = ch.recv(self.stop_event)
                            if kind != b"B" or not 0 < len(block) <= min(CHUNK,remaining):
                                raise TransferError("Dosya paketi hatalı.")
                            output.write(block)
                            sha.update(block)
                            remaining -= len(block)
                            done += len(block)
                            if self.progress:
                                self.progress(done,total,info["path"])
                        output.flush()
                        os.fsync(output.fileno())
                    trailer = ch.get(self.stop_event)
                    if trailer.get("type") != "hash" or trailer.get("path") != info["path"] or not hmac.compare_digest(str(trailer.get("sha256","")),sha.hexdigest()):
                        raise TransferError("SHA-256 doğrulaması başarısız.")
                if ch.get(self.stop_event).get("type") != "done":
                    raise TransferError("Tamamlanma onayı eksik.")
                final = self.destination/("ErvaTransfer-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(4))
                stage.rename(final)
                stage = None
                ch.put({"type":"complete"})
                self._emit("complete",str(final))
        except (OSError,TransferError,InterruptedError,ValueError) as e:
            self._emit("error",str(e))
        finally:
            if stage is not None:
                shutil.rmtree(stage,ignore_errors=True)
            self.current = None
            self.lock.release()

    def _discover(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:
                sock.bind(("0.0.0.0",DISCOVERY_PORT))
            except OSError:
                return
            sock.settimeout(.4)
            while not self.stop_event.is_set():
                try:
                    data,peer = sock.recvfrom(256)
                    if data == b"ERVA_DISCOVER_1" and local_peer(peer[0]):
                        sock.sendto(json.dumps({"app":"ErvaTransfer","name":socket.gethostname()[:64],"port":self.port}).encode(),peer)
                except (OSError,socket.timeout):
                    pass

    def stop(self):
        self.stop_event.set()
        self.sock.close()
        if self.current:
            try:
                self.current.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        # Join both listener threads before a new receiver can bind the same UDP port.
        self.server_thread.join(timeout=2)
        self.discovery_thread.join(timeout=2)
        for t in self.workers:
            t.join(timeout=2)


def discover(seconds=1.5):
    found = {}
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
        sock.bind(("0.0.0.0",0))
        sock.settimeout(.2)
        for host in ("255.255.255.255","127.0.0.1"):
            try:
                sock.sendto(b"ERVA_DISCOVER_1",(host,DISCOVERY_PORT))
            except OSError:
                pass
        end = time.monotonic()+seconds
        while time.monotonic() < end:
            try:
                data,peer = sock.recvfrom(1024)
                result = json.loads(data)
                port = result.get("port")
                if result.get("app") == "ErvaTransfer" and local_peer(peer[0]) and type(port) is int and 0 < port < 65536:
                    found[(peer[0],port)] = {"host":peer[0],"port":port,"name":str(result.get("name",""))[:64]}
            except (OSError,socket.timeout,TypeError,ValueError):
                pass
    return list(found.values())
