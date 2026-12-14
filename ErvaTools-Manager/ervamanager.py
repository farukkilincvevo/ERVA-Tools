"""ErvaTools-Manager: native installer catalog and explicitly approved operations."""
import sys
import tempfile
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from queue import Queue, Empty
from tkinter import ttk, messagebox

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
from erva_update import attach_footer, run_app
import manager_core as core

BG = "#F3F9F8"
DARK = "#08737A"
PRIMARY = "#078C92"
INK = "#153D40"
MUTED = "#58777B"
LABELS = {
    "ErvaPDF":"PDF Düzenleme",
    "ErvaBelge":"XML / e-Fatura Görüntüleme",
    "ErvaExcel":"Excel Araçları",
    "ErvaOCR":"Metin Tanıma",
    "ErvaFatura":"Toplu Fatura Analizi",
    "ErvaPC":"Bilgisayar Kontrolü",
    "ErvaBackup":"Yedekleme",
    "ErvaDownload":"İndirme Yöneticisi",
    "ErvaTransfer":"Cihazlar Arası Aktarım",
    "ErvaArsiv":"Belge Arşivi",
    "ErvaServer":"Sunucu Yönetimi",
    "ErvaTools-Manager":"Uygulama Merkezi",
}


class App(tk.Tk):
    def __init__(self, smoke=False):
        super().__init__()
        self.title("ErvaTools-Manager | Uygulama Merkezi")
        self.geometry("1260x800")
        self.minsize(960, 650)
        self.configure(bg=BG)
        self.smoke = smoke
        self.releases = []
        self.installed = {}
        self.selected = None
        self.queue = Queue()
        self.busy = False
        self.status = tk.StringVar(value="Kurulum yapmadan önce GitHub sürümü ve SHA-256 bütünlüğü doğrulanır.")
        self.counter = tk.StringVar(value="12 ERVA UYGULAMASI")
        self.app_label = tk.StringVar(value="Bir program seçin")
        self.info = tk.StringVar(value="Resmî sürümler ve mevcut kurulumlar burada görüntülenir.")
        self.progress = tk.DoubleVar(value=0)
        self._styles()
        attach_footer(self, core.VERSION)
        header = tk.Frame(self, bg=DARK, height=84)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="ERVA", bg=DARK, fg="#FFFFFF", font=("Arial", 28, "bold")).pack(side="left", padx=(23, 7))
        tk.Label(header, text="Tools", bg=DARK, fg="#C4F3EB", font=("Arial", 27)).pack(side="left")
        tk.Label(header, text="MANAGER", bg=DARK, fg="#FFFFFF", font=("Arial", 17, "bold")).pack(side="left", padx=10)
        tk.Label(header, text="UYGULAMA MERKEZİ  •  v" + core.VERSION,
                 bg=DARK, fg="#E2FFFF", font=("Arial", 10, "bold")).pack(side="right", padx=22)

        upper = ttk.Frame(self, padding=(22, 17, 22, 10))
        upper.pack(fill="x")
        ttk.Label(upper, text="Tüm ERVA uygulamaları tek yerde", font=("Arial", 18, "bold")).pack(anchor="w")
        ttk.Label(upper, text="Resmî GitHub yayınları • Güvenilir SHA-256 indirme • Kurulum ve güncelleme",
                  foreground=MUTED).pack(anchor="w", pady=4)
        row = ttk.Frame(self, padding=(22, 7, 22, 12))
        row.pack(fill="x")
        ttk.Button(row, text="Sürümleri kontrol et", command=self.refresh, style="Primary.TButton").pack(side="left", padx=(0, 8))
        ttk.Button(row, text="Kurulu uygulamaları yenile", command=self.local_refresh).pack(side="left")
        ttk.Label(row, textvariable=self.counter, foreground=PRIMARY,
                  font=("Arial", 10, "bold")).pack(side="right")

        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=21, pady=(3, 5))
        left = ttk.Frame(body, padding=8)
        right = ttk.Frame(body, padding=15)
        body.add(left, weight=4)
        body.add(right, weight=2)
        ttk.Label(left, text="UYGULAMA LİSTESİ", font=("Arial", 11, "bold")).pack(anchor="w", pady=7)
        table_frame = ttk.Frame(left)
        table_frame.pack(fill="both", expand=True)
        self.table = ttk.Treeview(table_frame, columns=("app", "category", "local", "latest", "status"),
                                  show="headings", height=13, selectmode="browse")
        for key, title, width in [("app", "UYGULAMA", 156), ("category", "NE İŞE YARAR?", 230),
                                   ("local", "KURULU", 94), ("latest", "YAYIN", 95),
                                   ("status", "DURUM", 145)]:
            self.table.heading(key, text=title)
            self.table.column(key, width=width)
        ys = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=ys.set)
        ys.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self._select)
        self.table.bind("<Double-1>", lambda _: self.install_selected())

        ttk.Label(right, text="SEÇİLİ UYGULAMA", font=("Arial", 11, "bold")).pack(anchor="w", pady=7)
        frame = tk.Frame(right, bg="#E3F3F0", padx=19, pady=20)
        frame.pack(fill="x", pady=(5, 13))
        tk.Label(frame, textvariable=self.app_label, bg="#E3F3F0", fg=INK,
                 font=("Arial", 16, "bold"), wraplength=300).pack(anchor="w")
        tk.Label(frame, textvariable=self.info, bg="#E3F3F0", fg=MUTED,
                 font=("Arial", 10), wraplength=320, justify="left").pack(anchor="w", pady=10)
        self.install_button = ttk.Button(right, text="Kur / Güncelle", command=self.install_selected, style="Primary.TButton")
        self.install_button.pack(fill="x", pady=5)
        self.uninstall_button = ttk.Button(right, text="Programı kaldır", command=self.uninstall_selected)
        self.uninstall_button.pack(fill="x", pady=5)
        ttk.Button(right, text="GitHub proje sayfası", command=self.open_project).pack(fill="x", pady=5)
        ttk.Separator(right).pack(fill="x", pady=15)
        ttk.Label(right, text="GÜVENLİ KURULUM", font=("Arial", 11, "bold")).pack(anchor="w")
        tk.Label(right, bg=BG, fg=MUTED, justify="left", wraplength=310,
                 text="• Resmî GitHub yayını kullanılır.\\n"
                      "• SHA-256 ve dosya boyutu doğrulanır.\\n"
                      "• Onayınızla normal yükleyici açılır.\\n"
                      "• Kişisel veriler silinmez.\\n\\n"
                      "Linux DEB kaldırma: paket yöneticisi.\\n"
                      "macOS kaldırma: Finder."
                 ).pack(anchor="w", pady=10)
        foot = ttk.Frame(self, padding=(22, 8))
        foot.pack(fill="x")
        ttk.Progressbar(foot, maximum=100, variable=self.progress).pack(fill="x", pady=(2, 5))
        ttk.Label(foot, textvariable=self.status, foreground=MUTED, wraplength=1140).pack(anchor="w")
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.local_refresh()
        if not smoke:
            self.after(200, self.refresh)
        self.after(100, self._poll)

    def _close(self):
        if self.busy:
            messagebox.showinfo("ErvaTools-Manager",
                                "İşlem sürüyor. İndirme bitmeden pencereyi kapatmayın.")
            return
        self.destroy()

    def _styles(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=INK, font=("Arial", 10))
        st.configure("TButton", padding=(11, 9))
        st.configure("Primary.TButton", background=PRIMARY, foreground="#FFFFFF", font=("Arial", 10, "bold"))
        st.map("Primary.TButton", background=[("active", DARK)])
        st.configure("Treeview", background="white", fieldbackground="white", rowheight=34)
        st.configure("Treeview.Heading", background="#DFEFED", foreground=INK, font=("Arial", 10, "bold"))
        st.configure("Horizontal.TProgressbar", background=PRIMARY, troughcolor="#DFEFED")

    def _job(self, label, fn, callback):
        if self.busy:
            self.status.set("Önce mevcut işlem bitmeli.")
            return
        self.busy = True
        self.status.set(label)
        def work():
            try:
                self.queue.put(("result", callback, fn()))
            except Exception as exc:
                self.queue.put(("error", str(exc)))
            finally:
                self.queue.put(("idle",))
        threading.Thread(target=work, daemon=True).start()

    def local_refresh(self):
        try:
            self.installed = core.list_installed()
            self._render()
            self.status.set("Kurulu programlar kontrol edildi.")
        except Exception as exc:
            self.status.set("Yerel kurulumlar okunamadı: " + str(exc))

    def refresh(self):
        self._job("Resmî GitHub yayınları sorgulanıyor...", core.fetch_releases, self._catalog_loaded)

    def _catalog_loaded(self, releases):
        self.releases = releases
        self.installed = core.list_installed()
        self._render()
        self.status.set("Yayın sürümleri ve yerel kurulumlar karşılaştırıldı.")

    def _render(self):
        previous = self.selected
        self.table.delete(*self.table.get_children())
        published = 0
        installed = 0
        for app in core.APPS:
            info = self.installed.get(app)
            rel = core.app_release(self.releases, app)
            version = rel["tag_name"][len(app)+2:] if rel else None
            local = info["version"] if info else None
            installed += bool(info)
            published += bool(rel)
            status = core.compare_versions(local, version)
            self.table.insert("", "end", iid=app, values=(app, LABELS[app], local or "—",
                                 version or "—", status))
        self.counter.set(f"{installed} KURULU · {published} YAYIN · {len(core.APPS)} UYGULAMA")
        if previous and self.table.exists(previous):
            self.table.selection_set(previous)
            self._select()

    def _select(self, _event=None):
        chosen = self.table.selection()
        if not chosen:
            return
        self.selected = chosen[0]
        info = self.installed.get(self.selected)
        release = core.app_release(self.releases, self.selected)
        version = release["tag_name"][len(self.selected)+2:] if release else "Henüz sorgulanmadı"
        self.app_label.set(self.selected)
        self.info.set(LABELS[self.selected] + "\n\nKurulu: " +
                      (info["version"] if info else "Kurulu değil") + "\nGüncel yayın: " + version)

    def _asset(self):
        if not self.selected:
            raise core.ManagerError("Önce program seçin.")
        release = core.app_release(self.releases, self.selected)
        if release is None:
            raise core.ManagerError("Yayın bilgisi yok. Önce 'Sürümleri kontrol et' butonunu kullanın.")
        return core.choose_asset(release, self.selected)

    def install_selected(self):
        if self.busy:
            return
        try:
            asset = self._asset()
            info = self.installed.get(self.selected)
            title = "güncellemek" if info else "kurmak"
            if info and core.compare_versions(info["version"], asset["version"])=="Ön sürüm":
                raise core.ManagerError("Daha yeni yerel sürüm eski sürümle değiştirilmez.")
            if not messagebox.askyesno("Kurulumu başlat",
                f"{asset['app']} {asset['version']} uygulamasını {title} istiyor musunuz?\n\n"
                f"Dosya: {asset['name']}\nBoyut: {asset['size']/1024/1024:.1f} MiB\n\n"
                "Dosya SHA-256 ile doğrulanacak ve normal kurulum aracı açılacak. "
                "Kurulum sırasında sistemin gösterdiği onayları ayrıca vermeniz gerekir."):
                return
        except Exception as exc:
            messagebox.showerror("ErvaTools-Manager", str(exc))
            return

        def progress(current, total):
            self.queue.put(("progress", 100 * current / total if total else 0))
        def complete(file):
            try:
                core.open_installer(asset, file)
                self.status.set("Doğrulanmış kurulum dosyası açıldı: " + file.name +
                                ". Kurulumun gerçekten tamamlandığını ayrıca kontrol edin.")
                self.progress.set(100)
            except Exception as exc:
                messagebox.showerror("Kurulum başlatılamadı", str(exc))
        self.progress.set(0)
        self._job("Dosya indiriliyor ve SHA-256 ile doğrulanıyor...",
                  lambda: core.download_installer(asset, progress=progress), complete)

    def uninstall_selected(self):
        if self.busy or not self.selected:
            return
        app = self.selected
        if not self.installed.get(app):
            messagebox.showinfo("Kaldırma", "Doğrulanmış bir kurulum bulunamadı.")
            return
        if not messagebox.askyesno("Kaldırmayı onayla",
            f"{app} uygulaması için sistem kaldırma aracını başlatmak istiyor musunuz?\n"
            "Kişisel belge ve yedekleri bu işlemle silmek amaçlanmaz."):
            return
        try:
            core.uninstall(app)
            self.status.set("İşletim sistemi kaldırma aracı başlatıldı.")
        except Exception as exc:
            messagebox.showerror("Kaldırma", str(exc))

    def open_project(self):
        if self.selected:
            webbrowser.open(f"https://github.com/{core.REPO}/tree/main/{self.selected}")

    def _poll(self):
        try:
            while True:
                item = self.queue.get_nowait()
                if item[0] == "result":
                    _, callback, value = item
                    self.busy = False
                    callback(value)
                elif item[0] == "progress":
                    self.progress.set(item[1])
                elif item[0] == "error":
                    self.status.set("İşlem başarısız: " + item[1])
                elif item[0] == "idle":
                    self.busy = False
        except Empty:
            pass
        self.after(100, self._poll)


def main():
    if "--smoke" in sys.argv:
        with tempfile.TemporaryDirectory(prefix="erva-manager-smoke-"):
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
    run_app(App, "ErvaTools-Manager", core.VERSION)


if __name__ == "__main__":
    main()
