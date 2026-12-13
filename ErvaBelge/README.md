<img src="logo.png" width="80" alt="ErvaBelge">

# ErvaBelge 1.0.2

Türkçe, çevrimdışı XML ve PDF belge görüntüleyicisi. Gömülü XSLT bulunan e-Fatura/e-Arşiv XML'lerini HTML ve PDF olarak görüntüler; şablonsuz e-Defter/berat ve diğer XML'ler için okunabilir alan listesi üretir. ZIP içindeki PDF/XML dosyalarını açabilir. PDF önizleme, sayfa/zoom, HTML dışa aktarma ve toplu PDF dönüştürme içerir.


ERVA Tools ortak beyaz-turkuaz arayüzü: sol işlem paneli, bağımsız belge listesi, geniş PDF önizlemesi ve sayfa kontrolleri.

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
