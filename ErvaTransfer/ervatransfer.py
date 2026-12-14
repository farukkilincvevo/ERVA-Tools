"""ERVA Transfer desktop interface — Tkinter, no background listener without consent."""
from __future__ import annotations
import io
import socket
import sys
import threading
import tkinter as tk
from pathlib import Path
from queue import Queue, Empty
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"shared"))
from erva_update import attach_footer, run_app
import transfer_core as core

BG, TEAL, DEEP, LIGHT = "#f1f8f8", "#087f85", "#193e43", "#dcf1ee"


def friendly_size(n):
    x = float(n)
    for suffix in ("B", "KB", "MB", "GB", "TB"):
        if x < 1024 or suffix == "TB":
            return f"{x:.1f} {suffix}"
        x /= 1024


def addresses():
    options = ["127.0.0.1"]
    try:
        for x in socket.gethostbyname_ex(socket.gethostname())[2]:
            if core.local_peer(x) and x not in options:
                options.insert(0,x)
    except OSError:
        pass
    return options


class App(tk.Tk):
    def __init__(self,smoke=False):
        super().__init__()
        self.title("ErvaTransfer | Yerel Dosya Aktarımı")
        self.geometry("1130x765")
        self.minsize(900,660)
        self.configure(bg=BG)
        self.queue = Queue()
        self.receiver = None
        self.cancel = threading.Event()
        self.busy = False
        self.selection = None
        self.smoke = smoke
        self.status = tk.StringVar(value="Bağlantı kurmak için gönderme veya alma bölümünü kullanın.")
        self.progress_label = tk.StringVar(value="Hazır")
        self.my_ip = tk.StringVar(value=addresses()[0])
        self.dest = tk.StringVar(value=str(Path.home()/"Downloads"))
        self.host = tk.StringVar()
        self.port = tk.StringVar(value=str(core.PORT))
        self.code = tk.StringVar()
        self.source_label = tk.StringVar(value="Henüz dosya veya klasör seçilmedi.")
        self.receive_note = tk.StringVar(value="Almayı Başlat dediğinizde yalnız yerel ağdan bağlantı kabul edilir.")
        self.receive_code = tk.StringVar(value="—")
        self.receive_port = tk.StringVar(value="—")
        self._style()
        attach_footer(self,core.VERSION)

        banner = tk.Frame(self,bg=TEAL,height=90)
        banner.pack(fill="x")
        banner.pack_propagate(False)
        tk.Label(banner,text="ERVA",font=("Arial",25,"bold"),bg=TEAL,fg="white").pack(side="left",padx=(24,8))
        tk.Label(banner,text="Transfer",font=("Arial",25),bg=TEAL,fg="#bdfbf0").pack(side="left")
        tk.Label(banner,text="KABLOSUZ DOSYA AKTARIMI  •  v"+core.VERSION,
                 bg=TEAL,fg="white",font=("Arial",10,"bold")).pack(side="right",padx=24)

        subtitle = tk.Frame(self,bg=BG)
        subtitle.pack(fill="x",padx=24,pady=(18,10))
        tk.Label(subtitle,text="Cihazdan cihaza. Doğrudan. Güvenli.",bg=BG,fg=DEEP,
                 font=("Arial",17,"bold")).pack(anchor="w")
        tk.Label(subtitle,text="Windows, macOS ve Linux arasında şifreli aktarım • Bulut hesabı gerekmez • Her aktarım için alıcı onayı",
                 bg=BG,fg="#527579",font=("Arial",10)).pack(anchor="w",pady=(5,0))

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both",expand=True,padx=23,pady=8)
        self.receive = ttk.Frame(self.tabs,padding=17)
        self.send_tab = ttk.Frame(self.tabs,padding=17)
        self.tabs.add(self.receive,text="  DOSYA AL  ")
        self.tabs.add(self.send_tab,text="  DOSYA GÖNDER  ")
        self._receive_ui()
        self._send_ui()

        foot = tk.Frame(self,bg=BG)
        foot.pack(fill="x",padx=24,pady=(5,8))
        self.bar = ttk.Progressbar(foot,mode="determinate",maximum=100)
        self.bar.pack(fill="x",pady=(0,6))
        tk.Label(foot,textvariable=self.progress_label,bg=BG,fg=DEEP).pack(anchor="w")
        tk.Label(foot,textvariable=self.status,bg=BG,fg="#527579",wraplength=1030).pack(anchor="w",pady=(4,0))
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.after(100,self.poll)

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".",font=("Arial",10),background=BG,foreground=DEEP)
        style.configure("TNotebook",background=BG,borderwidth=0)
        style.configure("TNotebook.Tab",padding=(18,11),font=("Arial",11,"bold"))
        style.map("TNotebook.Tab",background=[("selected",LIGHT)])
        style.configure("TButton",padding=(12,8))
        style.configure("Primary.TButton",background=TEAL,foreground="white",font=("Arial",10,"bold"))
        style.map("Primary.TButton",background=[("active","#0ba1a4")])
        style.configure("TEntry",padding=6)
        style.configure("Horizontal.TProgressbar",background=TEAL,troughcolor="#d4e8e7")

    def heading(self,parent,title,description=""):
        ttk.Label(parent,text=title,font=("Arial",14,"bold")).pack(anchor="w",pady=(8,4))
        if description:
            ttk.Label(parent,text=description,wraplength=900).pack(anchor="w",pady=(0,10))

    def entry(self,parent,title,var,width=52):
        ttk.Label(parent,text=title,font=("Arial",10,"bold")).pack(anchor="w",pady=(7,3))
        widget = ttk.Entry(parent,textvariable=var,width=width)
        widget.pack(fill="x")
        return widget

    def _receive_ui(self):
        left = ttk.Frame(self.receive)
        left.pack(side="left",fill="both",expand=True,padx=(0,20))
        right = ttk.Frame(self.receive)
        right.pack(side="right",fill="y",padx=(8,0))
        self.heading(left,"1. Kaydedilecek klasörü belirleyin","Dosyalar önce geçici klasöre alınır. Bütünlük doğrulanırsa yeni bir klasörde görünür.")
        self.entry(left,"Hedef klasör",self.dest)
        ttk.Button(left,text="Klasör seç",command=self.choose_destination).pack(anchor="w",pady=7)
        self.heading(left,"2. Almayı başlatın","Kod her alma oturumunda değişir. Kod bilinmeden dosya gönderilemez.")
        row = ttk.Frame(left)
        row.pack(fill="x",pady=7)
        self.start_btn = ttk.Button(row,text="Almayı başlat",style="Primary.TButton",command=self.start_receiving)
        self.start_btn.pack(side="left",padx=(0,9))
        self.stop_btn = ttk.Button(row,text="Almayı durdur",command=self.stop_receiving,state="disabled")
        self.stop_btn.pack(side="left")
        ttk.Label(left,textvariable=self.receive_note,wraplength=600).pack(anchor="w",pady=(15,6))
        ttk.Label(left,text="Bu bilgisayarın yerel IP adresi",font=("Arial",10,"bold")).pack(anchor="w",pady=(12,3))
        ttk.Label(left,textvariable=self.my_ip,font=("Arial",13,"bold")).pack(anchor="w")
        ttk.Button(left,text="IP adreslerini yenile",command=lambda:self.my_ip.set(addresses()[0])).pack(anchor="w",pady=8)
        ttk.Label(left,text="Aktarım ancak ekranda onay verdiğinizde başlar.",wraplength=570).pack(anchor="w",pady=10)
        card = tk.Frame(right,bg=LIGHT,width=280,height=380,padx=18,pady=18)
        card.pack(fill="y")
        card.pack_propagate(False)
        tk.Label(card,text="EŞLEŞTİRME",bg=LIGHT,fg=DEEP,font=("Arial",12,"bold")).pack(pady=(0,10))
        tk.Label(card,textvariable=self.receive_code,bg=LIGHT,fg=TEAL,font=("Arial",16,"bold"),wraplength=240).pack(pady=5)
        tk.Label(card,textvariable=self.receive_port,bg=LIGHT,fg=DEEP).pack(pady=5)
        self.qr = tk.Label(card,text="Almayı başlatınca\nQR kodu görünür.",bg=LIGHT,fg=DEEP,width=30,height=12)
        self.qr.pack(pady=10)
        ttk.Button(card,text="Kodu kopyala",command=self.copy_code).pack()

    def _send_ui(self):
        self.heading(self.send_tab,"1. Gönderilecek dosyaları seçin")
        selection = ttk.Frame(self.send_tab)
        selection.pack(fill="x",pady=5)
        ttk.Button(selection,text="Dosyaları seç",command=self.choose_files).pack(side="left",padx=(0,9))
        ttk.Button(selection,text="Klasör seç",command=self.choose_folder).pack(side="left")
        ttk.Label(self.send_tab,textvariable=self.source_label,wraplength=980).pack(anchor="w",pady=(8,17))
        self.heading(self.send_tab,"2. Alıcı cihazı seçin","Aynı yerel ağda olmalısınız. Cihaz bulunmazsa IP adresini elle yazabilirsiniz.")
        row = ttk.Frame(self.send_tab)
        row.pack(fill="x")
        ttk.Button(row,text="Yerel ağdaki cihazları bul",style="Primary.TButton",command=self.find_devices).pack(side="left",padx=(0,12))
        self.devices = ttk.Combobox(row,state="readonly",width=62)
        self.devices.pack(side="left",fill="x",expand=True)
        self.devices.bind("<<ComboboxSelected>>",self.use_device)
        conn = ttk.Frame(self.send_tab)
        conn.pack(fill="x",pady=(13,7))
        a,b,c = (ttk.Frame(conn) for _ in range(3))
        for frame in (a,b,c):
            frame.pack(side="left",fill="x",expand=True,padx=(0,9))
        self.entry(a,"Alıcının yerel IP adresi",self.host)
        self.entry(b,"Bağlantı portu",self.port)
        self.entry(c,"Alıcının eşleştirme kodu",self.code)
        row = ttk.Frame(self.send_tab)
        row.pack(fill="x",pady=(20,8))
        self.send_btn = ttk.Button(row,text="GÖNDER",style="Primary.TButton",command=self.start_sending)
        self.send_btn.pack(side="left",padx=(0,12))
        self.cancel_btn = ttk.Button(row,text="Aktarımı iptal et",command=self.cancel.set,state="disabled")
        self.cancel_btn.pack(side="left")
        ttk.Label(self.send_tab,text="Alıcı bilgisayarda dosyalar için açık onay verilmesi gerekir. Klasörler ve boş klasörler korunur.").pack(anchor="w",pady=10)

    def choose_destination(self):
        if self.receiver:
            messagebox.showinfo("ErvaTransfer","Önce almayı durdurun.")
            return
        folder = filedialog.askdirectory()
        if folder:
            self.dest.set(folder)

    def choose_files(self):
        if self.busy:
            return
        files = filedialog.askopenfilenames()
        if files:
            self.selection = ("files",list(files))
            self.source_label.set(f"{len(files)} dosya seçildi: "+", ".join(Path(p).name for p in files[:3]))

    def choose_folder(self):
        if self.busy:
            return
        folder = filedialog.askdirectory()
        if folder:
            self.selection = ("folder",folder)
            self.source_label.set("Klasör: "+folder)

    def copy_code(self):
        if not self.receiver:
            return
        self.clipboard_clear()
        self.clipboard_append(self.receiver.code)
        self.status.set("Eşleştirme kodu panoya kopyalandı.")

    def _qr(self):
        if not self.receiver:
            self.qr.configure(image="",text="Almayı başlatınca\nQR kodu görünür.")
            return
        try:
            import qrcode
            from PIL import ImageTk
            info = f"ERVA_TRANSFER\nHOST={self.my_ip.get()}\nPORT={self.receiver.port}\nCODE={self.receiver.code}"
            img = qrcode.make(info).convert("RGB").resize((190,190))
            self._qrimage = ImageTk.PhotoImage(img)
            self.qr.configure(image=self._qrimage,text="",width=190,height=190)
        except Exception:
            self.qr.configure(image="",text="QR üretilemedi.\nIP, port ve kodu yazın.")

    def start_receiving(self):
        if self.receiver:
            return
        try:
            self.receiver = core.Receiver(self.dest.get(),self.ask_permission,
                                         progress=lambda n,total,path:self.queue.put(("progress",(n,total,path))),
                                         on_event=lambda typ,msg:self.queue.put((typ,msg)))
        except Exception as e:
            messagebox.showerror("ErvaTransfer",str(e))
            return
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.receive_code.set(self.receiver.code)
        self.receive_port.set("Port: "+str(self.receiver.port))
        self.receive_note.set("Alıcı aktif. Bağlantı istekleri için onay penceresi açılır.")
        self.status.set("Yerel ağda alıcı hazır.")
        self._qr()

    def ask_permission(self,ip,offer):
        response = threading.Event()
        answer = {"yes":False}
        self.queue.put(("offer",(ip,offer,response,answer)))
        # Do not block indefinitely; cancellation stops approval.
        for _ in range(170):
            if response.wait(1):
                return answer["yes"]
            if not self.receiver or self.receiver.stop_event.is_set():
                return False
        return False

    def stop_receiving(self):
        if not self.receiver:
            return
        self.receiver.stop()
        self.receiver = None
        self.receive_code.set("—")
        self.receive_port.set("—")
        self.receive_note.set("Alıcı durduruldu.")
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self._qr()

    def find_devices(self):
        self.status.set("Yerel ağ taranıyor…")
        def work():
            try:
                self.queue.put(("devices",core.discover()))
            except Exception as e:
                self.queue.put(("error",str(e)))
        threading.Thread(target=work,daemon=True).start()

    def use_device(self,_event=None):
        idx = self.devices.current()
        if idx >= 0 and idx < len(getattr(self,"found",[])):
            d = self.found[idx]
            self.host.set(d["host"])
            self.port.set(str(d["port"]))

    def start_sending(self):
        if self.busy:
            return
        if not self.selection:
            messagebox.showwarning("ErvaTransfer","Önce dosya veya klasör seçin.")
            return
        kwargs = {self.selection[0]:self.selection[1]}
        try:
            core.code_bytes(self.code.get())
            if not core.local_peer(self.host.get()):
                raise core.TransferError("Geçerli yerel IP adresi girin.")
            p = int(self.port.get())
            if not 0 < p < 65536:
                raise ValueError("Geçersiz port")
        except (ValueError,core.TransferError) as e:
            messagebox.showerror("ErvaTransfer",str(e))
            return
        self.cancel.clear()
        self.busy = True
        self.send_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.tabs.select(self.send_tab)
        self.status.set("Alıcı bağlantısı kuruluyor; alıcının onayı bekleniyor…")
        def work():
            try:
                result = core.send(self.host.get(),p,self.code.get(),cancel=self.cancel,
                                   progress=lambda n,t,path:self.queue.put(("progress",(n,t,path))),**kwargs)
                self.queue.put(("sent",result))
            except InterruptedError:
                self.queue.put(("error","Aktarım iptal edildi."))
            except Exception as e:
                self.queue.put(("error",str(e)))
            finally:
                self.queue.put(("idle",None))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        try:
            while True:
                typ,value = self.queue.get_nowait()
                if typ == "offer":
                    ip,offer,event,answer = value
                    name = str(offer.get("name","Bilinmeyen cihaz"))[:64]
                    text = f"Gönderen cihaz: {name}\nIP: {ip}\nDosya: {len(offer.get('files',[]))}\nToplam: {friendly_size(offer.get('bytes',0))}\n\nBu aktarımı kabul ediyor musunuz?"
                    answer["yes"] = messagebox.askyesno("ErvaTransfer • Dosya alma izni",text,parent=self)
                    event.set()
                elif typ == "progress":
                    done,total,path = value
                    self.bar["value"] = min(100,100*done/max(total,1))
                    self.progress_label.set(f"{friendly_size(done)} / {friendly_size(total)} • {str(path)[:95]}")
                elif typ == "complete":
                    self.status.set("Dosyalar doğrulandı ve kaydedildi: "+value)
                    self.progress_label.set("Dosya alımı tamamlandı.")
                    self.bar["value"] = 100
                elif typ == "sent":
                    self.status.set(f"Alıcıya gönderildi ve doğrulandı: {value['files']} dosya, {friendly_size(value['bytes'])}.")
                    self.bar["value"] = 100
                    self.progress_label.set("Gönderim tamamlandı.")
                elif typ == "error":
                    self.status.set("İşlem başarısız: "+str(value))
                    self.progress_label.set("Aktarım tamamlanmadı.")
                elif typ == "devices":
                    self.found = value
                    self.devices["values"] = [f"{d['name']} • {d['host']}:{d['port']}" for d in value]
                    if value:
                        self.devices.current(0)
                        self.use_device()
                    self.status.set(f"{len(value)} cihaz bulundu. Cihaz bulunmazsa IP girin.")
                elif typ == "idle":
                    self.busy = False
                    self.send_btn.configure(state="normal")
                    self.cancel_btn.configure(state="disabled")
        except Empty:
            pass
        self.after(100,self.poll)

    def close(self):
        self.cancel.set()
        if self.receiver:
            self.stop_receiving()
        self.destroy()


def main():
    if "--smoke" in sys.argv:
        app = App(smoke=True)
        app.update_idletasks()
        app.update()
        if "--screenshot" in sys.argv:
            p = Path(sys.argv[sys.argv.index("--screenshot")+1])
            p.parent.mkdir(parents=True,exist_ok=True)
            from PIL import ImageGrab
            ImageGrab.grab(bbox=(app.winfo_rootx(),app.winfo_rooty(),
                                 app.winfo_rootx()+app.winfo_width(),
                                 app.winfo_rooty()+app.winfo_height())).save(p)
        app.destroy()
        return
    run_app(App,"ErvaTransfer",core.VERSION)


if __name__ == "__main__":
    main()
