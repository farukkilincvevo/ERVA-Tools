"""ErvaServer desktop GUI. All network actions require an explicit authorized profile."""
import os
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from tkinter import messagebox, filedialog, ttk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
from erva_update import attach_footer, run_app
import server_core as core

BG = "#F2F9F8"
DARK = "#096C72"
FG = "#163C40"
MUTED = "#5C7B7C"


class App(tk.Tk):
    def __init__(self, smoke=False):
        super().__init__()
        self.title("ErvaServer | Sunucu Yönetim Merkezi")
        self.geometry("1220x820")
        self.minsize(1040, 680)
        self.configure(bg=BG)
        self.queue = Queue()
        self.client = None
        self.smoke = smoke
        self.busy = False
        self.status = tk.StringVar(value="Hazır. Bağlanmadan önce sunucu parmak izini doğrulayın.")
        self.name = tk.StringVar(value="Ubuntu Sunucum")
        self.host = tk.StringVar()
        self.port = tk.StringVar(value="22")
        self.username = tk.StringVar()
        self.key_path = tk.StringVar()
        self.container = tk.StringVar()
        self.profile_names = tk.StringVar(value="")
        self._profiles = []
        self._css()
        attach_footer(self, core.VERSION)

        bar = tk.Frame(self, bg=DARK, height=78)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text="ERVA", bg=DARK, fg="white", font=("Arial", 26, "bold")).pack(side="left", padx=(22, 6))
        tk.Label(bar, text="Server", bg=DARK, fg="#BBF1E8", font=("Arial", 25)).pack(side="left")
        tk.Label(bar, text="SSH  •  DOCKER  •  SİSTEM SAĞLIĞI  •  v" + core.VERSION,
                 bg=DARK, fg="#DBFAF7", font=("Arial", 10, "bold")).pack(side="right", padx=24)

        title = ttk.Frame(self, padding=(20, 16, 20, 8))
        title.pack(fill="x")
        ttk.Label(title, text="Sunucularınız tek kontrol merkezinde",
                  font=("Arial", 17, "bold")).pack(anchor="w")
        ttk.Label(title, text="Parmak izi doğrulamalı SSH • Şifre kaydetmez • Yalnızca onayladığınız Docker işlemleri",
                  foreground=MUTED).pack(anchor="w", pady=(3, 0))
        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=17, pady=6)
        left, right = ttk.Frame(body, padding=12), ttk.Frame(body, padding=12)
        body.add(left, weight=1)
        body.add(right, weight=3)
        self._connection_panel(left)
        self._dashboard(right)
        ttk.Label(self, textvariable=self.status, foreground=MUTED,
                  wraplength=1080).pack(fill="x", padx=24, pady=8)
        self.protocol("WM_DELETE_WINDOW", self._close)
        if not smoke:
            self._load_profiles()
        self.after(100, self._poll)

    def _css(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, font=("Arial", 10))
        st.configure("TButton", padding=(10, 8))
        st.configure("Primary.TButton", background="#098E95", foreground="white", font=("Arial", 10, "bold"))
        st.map("Primary.TButton", background=[("active", DARK)])
        st.configure("Treeview", background="white", fieldbackground="white", rowheight=27)
        st.configure("Treeview.Heading", background="#E1F2EF", font=("Arial", 10, "bold"))
        st.configure("TEntry", padding=5)

    def _field(self, root, label, var, width=25):
        ttk.Label(root, text=label, font=("Arial", 9, "bold")).pack(anchor="w", pady=(11, 3))
        box = ttk.Entry(root, textvariable=var, width=width)
        box.pack(fill="x")
        return box

    def _button(self, root, label, command, primary=False):
        b = ttk.Button(root, text=label, command=command,
                       style="Primary.TButton" if primary else "TButton")
        b.pack(fill="x", pady=4)
        return b

    def _connection_panel(self, root):
        ttk.Label(root, text="SUNUCU BAĞLANTISI", font=("Arial", 12, "bold")).pack(anchor="w", pady=7)
        ttk.Label(root, text="Kayıtlı sunucular").pack(anchor="w", pady=(12, 4))
        self.profiles_box = ttk.Combobox(root, state="readonly", textvariable=self.profile_names)
        self.profiles_box.pack(fill="x")
        self.profiles_box.bind("<<ComboboxSelected>>", self._pick_profile)
        self._field(root, "Profil adı", self.name)
        self._field(root, "IP / alan adı", self.host)
        self._field(root, "SSH kullanıcı adı", self.username)
        self._field(root, "SSH portu", self.port)
        self._field(root, "SSH özel anahtar dosyası (isteğe bağlı)", self.key_path)
        self._button(root, "Anahtar dosyası seç", lambda: self.key_path.set(
            filedialog.askopenfilename(title="SSH özel anahtarını seçin") or self.key_path.get()))
        self._button(root, "Sunucu profilini kaydet", self._save_profile)
        self._button(root, "Sunucu anahtarını doğrula / güven", self._trust)
        self.connect_btn = self._button(root, "SSH ile bağlan", self._connect, True)
        self._button(root, "Bağlantıyı kapat", self._disconnect)
        self._button(root, "Profili sil", self._delete_profile)
        ttk.Separator(root).pack(fill="x", pady=12)
        ttk.Label(root, text="Anahtar parmak izi doğrulamadan bağlantıya güvenilmez.\n"
                           "Sunucunun özel SSH anahtarı veya şifresi saklanmaz.",
                  foreground=MUTED, wraplength=260).pack(anchor="w")

    def _dashboard(self, root):
        header = ttk.Frame(root)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="CANLI SUNUCU GÖRÜNÜMÜ",
                  font=("Arial", 12, "bold")).pack(side="left")
        ttk.Button(header, text="Genel durumu yenile", command=lambda: self._read("overview"),
                   style="Primary.TButton").pack(side="right")
        actions = ttk.Frame(root)
        actions.pack(fill="x", pady=(0, 12))
        for label, key in [("Diskler", "disk"), ("Ağ", "network"), ("Servisler", "services"),
                           ("Docker", "docker"), ("Güvenlik", "security"), ("Hata logları", "journal")]:
            ttk.Button(actions, text=label, command=lambda k=key: self._read(k)).pack(side="left", padx=(0, 5))
        self.metrics = tk.StringVar(value="Henüz sunucuya bağlanılmadı.")
        tk.Label(root, textvariable=self.metrics, bg="#E2F3F0", fg=FG, font=("Arial", 11, "bold"),
                 anchor="w", padx=18, pady=13, wraplength=790, justify="left").pack(fill="x", pady=(0, 10))
        ttk.Label(root, text="DOCKER KONTEYNERLERİ", font=("Arial", 11, "bold")).pack(anchor="w", pady=(0, 5))
        treebox = ttk.Frame(root)
        treebox.pack(fill="both", expand=True)
        self.table = ttk.Treeview(treebox, columns=("name", "image", "state", "status"),
                                  show="headings", height=9, selectmode="browse")
        for key, label, width in [("name", "KONTEYNER", 160), ("image", "IMAGE", 190),
                                   ("state", "DURUM", 75), ("status", "AÇIKLAMA", 240)]:
            self.table.heading(key, text=label)
            self.table.column(key, width=width)
        ys = ttk.Scrollbar(treebox, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=ys.set)
        ys.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        controls = ttk.Frame(root)
        controls.pack(fill="x", pady=8)
        ttk.Label(controls, text="Konteyner:").pack(side="left", padx=(0, 7))
        ttk.Entry(controls, textvariable=self.container, width=29).pack(side="left")
        self.table.bind("<<TreeviewSelect>>", self._choose_container)
        for action, label in [("start", "Başlat"), ("restart", "Yeniden başlat"), ("stop", "Durdur")]:
            ttk.Button(controls, text=label, command=lambda a=action: self._docker_action(a)).pack(side="left", padx=4)
        ttk.Button(controls, text="Son loglar", command=self._logs).pack(side="left", padx=4)
        ttk.Label(root, text="KOMUT ÇIKTISI / LOG", font=("Arial", 11, "bold")).pack(anchor="w", pady=(7, 4))
        self.output = tk.Text(root, height=12, wrap="word", font=("Consolas", 10),
                              bg="#102C31", fg="#DEF9F2", relief="flat", padx=12, pady=9)
        self.output.pack(fill="both", expand=True)
        self.output.insert("1.0", "SSH çıktıları burada görüntülenir. Terminal üzerinden rastgele komut çalıştırılmaz.")
        self.output.configure(state="disabled")

    def _profile(self):
        return core.validate_profile({
            "name": self.name.get(), "host": self.host.get(),
            "port": self.port.get(), "username": self.username.get(), "key_path": self.key_path.get()
        })

    def _load_profiles(self):
        try:
            self._profiles = core.load_profiles()
            self.profiles_box["values"] = [p["name"] for p in self._profiles]
        except Exception as exc:
            self.status.set("Profil yükleme hatası: " + str(exc))

    def _pick_profile(self, _event=None):
        for profile in self._profiles:
            if profile["name"] == self.profile_names.get():
                for k, v in [("name", self.name), ("host", self.host),
                             ("username", self.username), ("port", self.port), ("key_path", self.key_path)]:
                    v.set(str(profile[k]))
                return

    def _save_profile(self):
        try:
            p = self._profile()
            profiles = [x for x in self._profiles if x["name"].casefold() != p["name"].casefold()] + [p]
            core.save_profiles(profiles)
            self._load_profiles()
            self.profile_names.set(p["name"])
            self.status.set("Profil kaydedildi. Şifre kaydedilmedi.")
        except Exception as exc:
            messagebox.showerror("ErvaServer", str(exc))

    def _delete_profile(self):
        try:
            p = self._profile()
            if not messagebox.askyesno("Profili sil", p["name"] + " profilini listeden kaldır? Sunucu değişmez."):
                return
            core.save_profiles([x for x in self._profiles if x["name"] != p["name"]])
            self._load_profiles()
            self.profile_names.set("")
        except Exception as exc:
            messagebox.showerror("ErvaServer", str(exc))

    def _async(self, label, function, success):
        if self.busy:
            self.status.set("Önce mevcut işlem tamamlanmalı.")
            return
        self.busy = True
        self.status.set(label)
        def work():
            try:
                self.queue.put(("result", success, function()))
            except Exception as exc:
                self.queue.put(("error", str(exc)))
            finally:
                self.queue.put(("idle",))
        threading.Thread(target=work, daemon=True).start()

    def _trust(self):
        try:
            p = self._profile()
        except Exception as exc:
            messagebox.showerror("ErvaServer", str(exc))
            return
        def observed(result):
            fp = result["fingerprint"]
            self.status.set("Alınan sunucu anahtarı: " + fp)
            if not messagebox.askyesno("SSH sunucu anahtarını doğrula",
                "Bu anahtarın parmak izini sunucu yöneticisinin güvenilir kanalıyla kontrol edin.\n\n"
                f"Sunucu: {p['host']}:{p['port']}\nAnahtar: {result['algorithm']}\nParmak izi: {fp}\n\n"
                "Eşleştiğini doğruladınız mı?"):
                return
            try:
                core.trust_host(p, result)
                self.status.set("Doğrulanan sunucu anahtarı kaydedildi: " + fp)
            except Exception as exc:
                messagebox.showerror("ErvaServer", str(exc))
        self._async("Sunucu anahtarı okunuyor; bağlantı yetkilendirilmedi.", lambda: core.inspect_fingerprint(p), observed)

    def _connect(self):
        try:
            p = self._profile()
        except Exception as exc:
            messagebox.showerror("ErvaServer", str(exc))
            return
        def connected(client):
            if self.client is not None:
                self.client.close()
            self.client = client
            self.metrics.set("Güvenilir SSH bağlantısı kuruldu: " + p["host"])
            self.status.set("Bağlandı. İşlem yapmadan önce hedef sunucuyu kontrol edin.")
            self._read("overview")
        self._async("SSH anahtarı ve oturum doğrulanıyor...", lambda: core.connect(p), connected)

    def _disconnect(self):
        if self.client:
            self.client.close()
            self.client = None
        self.metrics.set("Bağlantı kapalı.")
        self.status.set("SSH oturumu kapatıldı.")

    def _display(self, text):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text[:core.MAX_OUTPUT])
        self.output.configure(state="disabled")

    def _read(self, kind):
        client = self.client
        if client is None:
            self.status.set("Önce sunucuya bağlanın.")
            return
        def result(data):
            if kind == "overview" and data["exit_code"] == 0:
                try:
                    m = core.parse_overview(data["stdout"])
                    self.metrics.set(f"Yük 1/5/15 dk: {m['load1']} / {m['load5']} / {m['load15']}   ·   "
                                     f"RAM: %{m['ram_used_percent']} ({m['ram_total_gib']} GiB)   ·   "
                                     f"Çalışma: {m['uptime_hours']} saat")
                except Exception as exc:
                    self.status.set("Linux metrikleri çözümlenemedi: " + str(exc))
            if kind == "docker" and data["exit_code"] == 0:
                try:
                    containers = core.parse_docker(data["stdout"])
                    self.table.delete(*self.table.get_children())
                    for i, container in enumerate(containers):
                        self.table.insert("", "end", iid=str(i), values=(
                            container["Names"], container["Image"], container["State"], container["Status"]))
                    self.status.set(f"{len(containers)} Docker konteyneri listelendi.")
                except Exception as exc:
                    self.status.set("Docker listesi çözümlenemedi: " + str(exc))
            else:
                self.status.set(kind + (" tamamlandı." if data["exit_code"] == 0 else " hata verdi; stderr kontrol edin."))
            self._display(data["stdout"] + ("\n\nHATALAR:\n" + data["stderr"] if data["stderr"] else ""))
        self._async("Sunucudan " + kind + " bilgisi alınıyor...", lambda: core.read_status(client, kind), result)

    def _choose_container(self, _event=None):
        selection = self.table.selection()
        if selection:
            self.container.set(str(self.table.item(selection[0])["values"][0]))

    def _docker_action(self, action):
        client = self.client
        if not client:
            self.status.set("Önce SSH bağlan.")
            return
        try:
            target = self.container.get().strip()
            core.docker_command(action, target)
        except Exception as exc:
            messagebox.showerror("ErvaServer", str(exc))
            return
        if not messagebox.askyesno("Docker işlemini onayla",
                                  f"Sunucu: {self.host.get()}\nKonteyner: {target}\nİşlem: {action}\n\n"
                                  "Bu işlem çalışan hizmeti etkileyebilir. Gerçekten uygulansın mı?"):
            return
        def done(data):
            self._display(data["stdout"] + "\n" + data["stderr"])
            self.status.set("Docker işlem dönüş kodu: " + str(data["exit_code"]))
            self._read("docker")
        self._async("Docker " + action + " isteği gönderiliyor...", lambda: core.docker_action(client, action, target), done)

    def _logs(self):
        client = self.client
        if not client:
            return
        target = self.container.get().strip()
        def done(data):
            self._display(data["stdout"] + "\n" + data["stderr"])
            self.status.set("Container logları alındı." if data["exit_code"] == 0 else "Log erişimi başarısız.")
        self._async("Loglar alınıyor...", lambda: core.docker_logs(client, target), done)

    def _poll(self):
        try:
            while True:
                packet = self.queue.get_nowait()
                if packet[0] == "result":
                    _, callback, value = packet
                    self.busy = False
                    callback(value)
                elif packet[0] == "error":
                    self.status.set("SSH / komut hatası: " + packet[1])
                elif packet[0] == "idle":
                    self.busy = False
        except Empty:
            pass
        self.after(100, self._poll)

    def _close(self):
        if self.client:
            self.client.close()
        self.destroy()


def main():
    if "--smoke" in sys.argv:
        with tempfile.TemporaryDirectory(prefix="ervaserver-smoke-") as folder:
            app = App(smoke=True)
            app.update_idletasks()
            app.update()
            if "--screenshot" in sys.argv:
                from PIL import ImageGrab
                p = Path(sys.argv[sys.argv.index("--screenshot") + 1])
                p.parent.mkdir(parents=True, exist_ok=True)
                ImageGrab.grab(bbox=(app.winfo_rootx(), app.winfo_rooty(),
                    app.winfo_rootx() + app.winfo_width(), app.winfo_rooty() + app.winfo_height())).save(p)
            app.destroy()
        return
    run_app(App, "ErvaServer", core.VERSION)


if __name__ == "__main__":
    main()
