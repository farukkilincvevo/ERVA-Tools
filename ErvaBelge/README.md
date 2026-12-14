<img src="logo.png" width="80" alt="ErvaBelge">

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBelge-v1.0.3/ErvaBelge-1.0.3-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBelge-v1.0.3/ErvaBelge-1.0.3-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBelge-v1.0.3/ErvaBelge-1.0.3-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBelge-v1.0.3/ErvaBelge-1.0.3-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.3. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaBelge-v1.0.3).

<!-- ERVA-INSTALL-END -->

# ErvaBelge 1.0.3

Türkçe, çevrimdışı XML ve PDF belge görüntüleyicisi. Gömülü XSLT bulunan e-Fatura/e-Arşiv XML'lerini HTML ve PDF olarak görüntüler; şablonsuz e-Defter/berat ve diğer XML'ler için okunabilir alan listesi üretir. ZIP içindeki PDF/XML dosyalarını açabilir. PDF önizleme, sayfa/zoom, HTML dışa aktarma ve toplu PDF dönüştürme içerir.


ERVA Tools ortak beyaz-turkuaz arayüzü: sol işlem paneli, bağımsız belge listesi, geniş PDF önizlemesi ve sayfa kontrolleri.

## Ekran görüntüleri

**e-Fatura önizleme**

![ErvaBelge — e-Fatura](../screenshots/ErvaBelge.png)

**e-Defter / berat görünümü**

![ErvaBelge — berat](../screenshots/ErvaBelge-berat.png)

## İndir

[ErvaBelge sürümleri ve hazır paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases) · [Derleme durumu](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervabelge-build.yml)

Hazır paketler tüm platform testleri geçince sürüm sayfasında yayımlanır. Windows paketini tamamen çıkarın. Linux ve macOS'ta Pango sistem bağımlılığı gerekir. Paketler imzasızdır. Kaynaktan kurulum aşağıdadır.

## Kurulum
Python 3.11–3.13 ve Tk gereklidir. WeasyPrint sistem kütüphaneleri (özellikle Pango) platforma kurulmalıdır.

Linux (Ubuntu/Debian): `sudo apt install python3-venv python3-tk libpango-1.0-0 libpangoft2-1.0-0`
macOS: `brew install python-tk pango` (Python sürümüne uygun Tk kullanın).
Windows: Python.org Python + Tcl/Tk ve WeasyPrint'in [Windows Pango kurulum adımları](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation).

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python ervabelge.py
```

## Test ve derleme
`python -m unittest -v` ve `python -m compileall -q ervabelge.py`.

## Sınırlar
WeasyPrint JavaScript çalıştırmaz; XSLT tasarımları tarayıcıdan farklı görünebilir. Harici kaynaklar ve DTD engellenir. PDF/HTML çıktısı resmi e-belge yerine geçmez, mali mühür/imza doğrulaması yapmaz. Berat görünümü, özgün resmi XSLT yoksa genel XML alanlarının okunabilir gösterimidir. Güvenilmeyen HTML çıktısını tarayıcıda açmayın. Örnekler sentetiktir. MIT lisansı.


## Otomatik güncelleme ve geliştirici

**ERVA Software Tools - Faruk KILINÇ**

1.0.3 ve sonraki resmi paketlerde otomatik güncelleme vardır. Eski paketler bir kez yeni sürüme geçmelidir. Uygulama açılışta ve saatlik olarak GitHub Releases üzerinden yeni sürüm arar; aynı uygulama ve işletim sistemi paketini indirir, SHA-256 özetiyle doğrular. Kurulum normal kapanıştan sonra yapılır; sonraki açılış yeni sürümdür. Eski kurulum yedeği aynı dizinin yanında tutulur. Kullanıcı klasörüne çıkarın; sistem tarafından korunan dizinlerde güncelleme uygulanamayabilir. Ağ yoksa normal işlemler çalışır. GitHub HTTPS ve asset özeti kullanılır, ayrı kod imzası yoktur. Kaynak koddan çalıştırmada otomatik güncelleme yapılmaz. MIT lisansı korunur; [NOTICE](../NOTICE.md).
