"""ErvaServer: explicit-trust SSH operations for authorized Linux hosts."""
from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import re
import shlex
import socket
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

VERSION = "1.0.0"
BRAND = "ERVA Software Tools - Faruk KILINÇ"
MAX_OUTPUT = 256 * 1024
COMMAND_TIMEOUT = 18
CONTAINER = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$")
SSH_USER = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_.-]{0,63}$")
HOSTNAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}$")

# All operational reads are fixed, non-destructive commands. No shell console.
READ_COMMANDS = {
    "overview": "LC_ALL=C cat /proc/loadavg /proc/uptime /proc/meminfo",
    "disk": "LC_ALL=C df -hP",
    "network": "LC_ALL=C ip -brief address",
    "services": "LC_ALL=C systemctl list-units --type=service --state=running --no-pager --plain",
    "docker": "docker ps -a --no-trunc --format '{{json .}}'",
    "security": "LC_ALL=C sh -c 'command -v ufw >/dev/null && ufw status || true; command -v fail2ban-client >/dev/null && fail2ban-client status || true'",
    "journal": "LC_ALL=C journalctl -p err -n 80 --no-pager",
}
ACTIONS = {"start", "stop", "restart"}


class ServerError(Exception):
    pass


def config_home():
    if sys.platform == "win32":
        return Path(os.getenv("APPDATA") or Path.home() / "AppData/Roaming") / "ERVA Software Tools" / "ErvaServer"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/ERVA Software Tools/ErvaServer"
    return Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "ERVA Software Tools" / "ErvaServer"


def validate_host(host):
    host = str(host).strip()
    if not host or len(host) > 253 or any(c in host for c in "@:/\\\n\r\t "):
        raise ServerError("Geçersiz sunucu adresi.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if not HOSTNAME.fullmatch(host) or ".." in host or host.endswith("."):
            raise ServerError("Geçersiz sunucu adresi.")
    return host


def validate_profile(data):
    if not isinstance(data, dict):
        raise ServerError("Profil biçimi hatalı.")
    name = str(data.get("name", "")).strip()
    host = validate_host(data.get("host", ""))
    user = str(data.get("username", "")).strip()
    try:
        port = int(data.get("port", 22))
    except (ValueError, TypeError) as e:
        raise ServerError("Port geçersiz.") from e
    if not name or len(name) > 80 or "\n" in name or "\x00" in name:
        raise ServerError("Profil adı 1–80 karakter olmalı.")
    if not SSH_USER.fullmatch(user):
        raise ServerError("SSH kullanıcı adı geçersiz.")
    if port < 1 or port > 65535:
        raise ServerError("Port aralığı geçersiz.")
    key = str(data.get("key_path", "")).strip()
    if len(key) > 2000 or "\x00" in key or "\n" in key:
        raise ServerError("Anahtar yolu geçersiz.")
    return {"name": name, "host": host, "username": user, "port": port, "key_path": key}


def _safe_config_path(path):
    path = Path(path)
    if path.is_symlink():
        raise ServerError("Sembolik bağlantı üzerinden yapılandırma okunmaz.")
    return path


def load_profiles(home=None):
    p = _safe_config_path(Path(home or config_home()) / "profiles.json")
    if not p.exists():
        return []
    if p.stat().st_size > 128 * 1024:
        raise ServerError("Profil dosyası çok büyük.")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, list) or len(data) > 64:
        raise ServerError("Profil dosyası geçersiz.")
    return [validate_profile(v) for v in data]


def save_profiles(profiles, home=None):
    if len(profiles) > 64:
        raise ServerError("En fazla 64 sunucu.")
    valid = [validate_profile(p) for p in profiles]
    if len({p["name"].casefold() for p in valid}) != len(valid):
        raise ServerError("Aynı isimli iki sunucu eklenemez.")
    home = Path(home or config_home())
    home.mkdir(parents=True, exist_ok=True)
    path = _safe_config_path(home / "profiles.json")
    fd, temp = tempfile.mkstemp(prefix=".profiles-", dir=home)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(valid, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        if os.name != "nt":
            os.chmod(temp, 0o600)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def known_hosts(home=None):
    home = Path(home or config_home())
    home.mkdir(parents=True, exist_ok=True)
    return _safe_config_path(home / "known_hosts")


def _paramiko():
    try:
        import paramiko
    except ImportError as e:
        raise ServerError("SSH desteği (paramiko) yüklü değil.") from e
    return paramiko


def fingerprint(key):
    raw = hashlib.sha256(key.asbytes()).digest()
    return "SHA256:" + base64.b64encode(raw).decode().rstrip("=")


def host_entry(host, port):
    host = validate_host(host)
    return host if int(port) == 22 else f"[{host}]:{int(port)}"


def inspect_fingerprint(profile, timeout=8):
    p = validate_profile(profile)
    paramiko = _paramiko()
    sock = socket.create_connection((p["host"], p["port"]), timeout=timeout)
    client = paramiko.Transport(sock)
    try:
        client.start_client(timeout=timeout)
        key = client.get_remote_server_key()
        return {"fingerprint": fingerprint(key), "algorithm": key.get_name(), "entry": host_entry(p["host"], p["port"]), "key": key}
    finally:
        client.close()


def trust_host(profile, observed, home=None):
    p = validate_profile(profile)
    paramiko = _paramiko()
    if observed.get("entry") != host_entry(p["host"], p["port"]):
        raise ServerError("Sunucu adresi ve anahtar eşleşmiyor.")
    key = observed.get("key")
    if key is None or observed.get("fingerprint") != fingerprint(key):
        raise ServerError("Anahtar parmak izi uyuşmuyor.")
    path = known_hosts(home)
    keys = paramiko.HostKeys()
    if path.is_file():
        if path.stat().st_size > 512 * 1024:
            raise ServerError("Known hosts dosyası çok büyük.")
        keys.load(str(path))
    entry = observed["entry"]
    old = keys.lookup(entry)
    if old and any(fingerprint(v) != fingerprint(key) for v in old.values()):
        raise ServerError("Sunucu anahtarı değişmiş! Mevcut güven kaydı silinmeden değiştirilemez.")
    keys.add(entry, key.get_name(), key)
    keys.save(str(path))
    if os.name != "nt":
        os.chmod(path, 0o600)
    return observed["fingerprint"]


def connect(profile, home=None, timeout=9):
    """Reject unknown or changed host keys. No password or key is saved."""
    p = validate_profile(profile)
    pm = _paramiko()
    client = pm.SSHClient()
    kh = known_hosts(home)
    if kh.is_file():
        client.load_host_keys(str(kh))
    client.set_missing_host_key_policy(pm.RejectPolicy())
    args = {
        "hostname": p["host"], "port": p["port"], "username": p["username"],
        "timeout": timeout, "auth_timeout": timeout, "banner_timeout": timeout,
        "look_for_keys": True, "allow_agent": True,
    }
    if p["key_path"]:
        path = Path(p["key_path"]).expanduser()
        if not path.is_file():
            raise ServerError("SSH özel anahtar dosyası bulunamadı.")
        args["key_filename"] = str(path)
    try:
        client.connect(**args)
        return client
    except Exception:
        client.close()
        raise


def run_command(client, command, timeout=COMMAND_TIMEOUT, max_output=MAX_OUTPUT):
    """Bound stdout/stderr/time. Caller must pass an allowlisted command."""
    if not isinstance(command, str) or not command or "\x00" in command:
        raise ServerError("Geçersiz komut.")
    transport = client.get_transport()
    if transport is None or not transport.is_active():
        raise ServerError("SSH oturumu kapalı.")
    channel = transport.open_session(timeout=timeout)
    try:
        channel.settimeout(1.0)
        channel.exec_command(command)
        out, err = bytearray(), bytearray()
        started = time.monotonic()
        while True:
            if time.monotonic() - started > timeout:
                raise ServerError("SSH komutu zaman aşımına uğradı.")
            if channel.recv_ready():
                chunk = channel.recv(min(16384, max_output + 1 - len(out)))
                out.extend(chunk)
            if channel.recv_stderr_ready():
                chunk = channel.recv_stderr(min(16384, max_output + 1 - len(err)))
                err.extend(chunk)
            if len(out) + len(err) >= max_output:
                raise ServerError("Komut çıktısı 256 KiB sınırını aştı.")
            if channel.exit_status_ready() and not channel.recv_ready() and not channel.recv_stderr_ready():
                break
            time.sleep(0.025)
        return {"stdout": out.decode("utf-8", "replace"), "stderr": err.decode("utf-8", "replace"),
                "exit_code": channel.recv_exit_status()}
    finally:
        channel.close()


def read_status(client, name):
    if name not in READ_COMMANDS:
        raise ServerError("İzin verilmeyen izleme komutu.")
    return run_command(client, READ_COMMANDS[name])


def parse_overview(text):
    lines = text.splitlines()
    if len(lines) < 3:
        raise ServerError("Linux sistem bilgisi alınamadı.")
    load = lines[0].split()
    uptime = float(lines[1].split()[0])
    mem = {}
    for line in lines[2:]:
        if ":" in line:
            label, value = line.split(":", 1)
            numbers = re.search(r"\d+", value)
            if numbers:
                mem[label] = int(numbers.group())
    total = mem.get("MemTotal", 0)
    available = mem.get("MemAvailable", 0)
    return {"load1": float(load[0]), "load5": float(load[1]), "load15": float(load[2]),
            "uptime_hours": round(uptime / 3600, 1),
            "ram_total_gib": round(total / 1024 / 1024, 2),
            "ram_used_percent": round(100 * (1 - available / total), 1) if total else None}


def parse_docker(text):
    results = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except ValueError as e:
            raise ServerError("Docker çıktısı beklenen biçimde değil.") from e
        if not isinstance(data, dict):
            raise ServerError("Docker kaydı geçersiz.")
        results.append({"ID": str(data.get("ID", "")), "Names": str(data.get("Names", "")),
                        "Image": str(data.get("Image", "")), "Status": str(data.get("Status", "")),
                        "State": str(data.get("State", ""))})
        if len(results) > 2500:
            raise ServerError("Çok fazla container.")
    return results


def docker_command(action, container):
    if action not in ACTIONS:
        raise ServerError("Bilinmeyen Docker işlemi.")
    if not isinstance(container, str) or not CONTAINER.fullmatch(container):
        raise ServerError("Docker konteyner adı/ID'si geçersiz.")
    return f"docker {action} -- {shlex.quote(container)}"


def docker_action(client, action, container):
    return run_command(client, docker_command(action, container), timeout=30)


def docker_logs(client, container, lines=120):
    if not isinstance(container, str) or not CONTAINER.fullmatch(container):
        raise ServerError("Konteyner adı geçersiz.")
    count = int(lines)
    if not 1 <= count <= 250:
        raise ServerError("Satır sınırı geçersiz.")
    return run_command(client, f"docker logs --tail {count} -- {shlex.quote(container)}", timeout=25)
