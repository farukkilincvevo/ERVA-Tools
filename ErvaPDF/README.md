<img src="logo.png" width="80" alt="ErvaPDF">

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPDF-v1.0.4/ErvaPDF-1.0.4-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPDF-v1.0.4/ErvaPDF-1.0.4-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPDF-v1.0.4/ErvaPDF-1.0.4-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPDF-v1.0.4/ErvaPDF-1.0.4-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.4. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaPDF-v1.0.4).

<!-- ERVA-INSTALL-END -->

# ErvaPDF 1.0.4

ERVA Tools serisinin çevrimdışı PDF çalışma alanı. Türkçe masaüstü arayüzü, dosya sıralama, sayfalı PDF/görsel önizlemesi ve yakınlaştırma. Dosya yükleme, üyelik, reklam ve telemetri yok.

## Hazır indir

| Windows | macOS | Linux |
| --- | --- | --- |
| [ZIP indir](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPDF-v1.0.4/ErvaPDF-1.0.4-Windows.zip) | [TAR.GZ indir](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPDF-v1.0.4/ErvaPDF-1.0.4-macOS.tar.gz) | [TAR.GZ indir](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPDF-v1.0.4/ErvaPDF-1.0.4-Linux.tar.gz) |

Arşivin tamamını çıkarıp ErvaPDF'yi çalıştırın. Paketler imzasızdır; macOS paket mimarisi derleme ortamına bağlıdır.

## Ekran görüntüleri

**PDF çalışma alanı**

![ErvaPDF — çalışma alanı](../screenshots/ErvaPDF.png)

**PDF dönüştürme araçları**

![ErvaPDF — dönüştürme](../screenshots/ErvaPDF-convert.png)

## Araçlar

- PDF birleştirme, tek sayfalara bölme, sayfa seçme/sıralama, silme ve döndürme
- Kayıpsız sıkıştırma, AES-256 şifreleme ve bilinen şifreyi kaldırma
- Filigran, sayfa numarası, belge düzeyindeki üst verileri temizleme
- Görsellerden PDF, PDF'den PNG/JPEG, metin katmanından TXT çıkarma

Birleştirme ve görsellerden PDF listedeki sırayı kullanır. Diğer araçlar seçilen dosyada çalışır. Sayfa aralığı 1,3-5 veya 5-1 biçiminde girilebilir. Orijinal dosyaların üzerine yazılmaz. Çıktı konumu kullanıcı tarafından seçilir.

## Kaynaktan çalıştırma

Python 3.12 önerilir. Ubuntu/Debian için python3-tk ve python3-venv; macOS için Python.org Python veya uygun python-tk; Windows için Python.org Python (Tcl/Tk dahil).

    python -m venv .venv
    # Windows: .venv\Scripts\activate
    # Linux/macOS: source .venv/bin/activate
    python -m pip install -r requirements.txt
    python ervapdf.py

Test: python -m unittest -v

Paket: python -m pip install pyinstaller && python -m PyInstaller --noconfirm --windowed --name ErvaPDF --collect-all pypdfium2 --collect-all pypdfium2_raw ervapdf.py

GitHub Actions her platform için ayrı derleme çıktısı üretir. Sürüm sayfasındaki Windows ZIP paketinin tamamını açıp ErvaPDF.exe dosyasını çalıştırın; macOS ve Linux TAR.GZ paketlerini arşiv açıcıyla çıkarın. Windows ve macOS paketleri imzasızdır; platforma özgü kurulum ve imza doğrulaması ayrıca gereklidir.

## Sınırlar

Kayıpsız sıkıştırma her PDF'yi küçültmez. OCR, gerçek redaksiyon, Office dönüşümü ve dijital imza doğrulaması bu sürümde yoktur. PDF düzenleme mevcut dijital imzaları geçersiz kılabilir; form, bağlantı, yer imi, PDF/A ve özel PDF yapıları her sayfa işleminde tam korunmayabilir. Üst veri temizleme tam anonimleştirme değildir. Şifreli belge için geçerli şifre gerekir. Çok büyük dosyalar RAM gerektirebilir. MIT lisansı.


## Otomatik güncelleme ve geliştirici

**ERVA Software Tools - Faruk KILINÇ**

1.0.4 ve sonraki resmi paketlerde otomatik güncelleme vardır. Eski paketler bir kez yeni sürüme geçmelidir. Uygulama açılışta ve saatlik olarak GitHub Releases üzerinden yeni sürüm arar; aynı uygulama ve işletim sistemi paketini indirir, SHA-256 özetiyle doğrular. Kurulum normal kapanıştan sonra yapılır; sonraki açılış yeni sürümdür. Eski kurulum yedeği aynı dizinin yanında tutulur. Kullanıcı klasörüne çıkarın; sistem tarafından korunan dizinlerde güncelleme uygulanamayabilir. Ağ yoksa normal işlemler çalışır. GitHub HTTPS ve asset özeti kullanılır, ayrı kod imzası yoktur. Kaynak koddan çalıştırmada otomatik güncelleme yapılmaz. MIT lisansı korunur; [NOTICE](../NOTICE.md).
