# ErvaOCR 1.0.1

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaOCR-v1.0.1/ErvaOCR-1.0.1-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaOCR-v1.0.1/ErvaOCR-1.0.1-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaOCR-v1.0.1/ErvaOCR-1.0.1-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaOCR-v1.0.1/ErvaOCR-1.0.1-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.1. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaOCR-v1.0.1).

<!-- ERVA-INSTALL-END -->

ERVA Tools serisinin ücretsiz, çevrimdışı OCR çalışma alanı. Belge görüntüleme, metin çıkarma ve toplu OCR. Yerel Tesseract kullanır; belge verisi sunucuya gönderilmez.

![ErvaOCR](../screenshots/ErvaOCR.png)

## Özellikler

- PDF, PNG, JPEG, TIFF, BMP ve WebP; çok sayfalı PDF/TIFF.
- Türkçe, İngilizce, Almanca, Arapça ve birden fazla dil seçimi.
- Kontrast, keskinlik, siyah-beyaz, 90 derece döndürme ve küçük açılı eğiklik düzeltme.
- PDF için 150/200/300 DPI; sayfa önizleme, belge listesi, toplu işleme, iptal (sayfa arası).
- Düzenlenebilir metin; kelime güven değerleri ve konumları.
- TXT, Word DOCX, aranabilir PDF ve Excel XLSX çıktısı. Excel'de kelimeler ve **tahmini** satır/hücre grupları ayrı sayfalarda.
- Panodan görüntü alma (işletim sistemi desteğine bağlı). Kaynak dosyalar değiştirilmez.

## İndir

[GitHub Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases) · [Test ve derleme](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervaocr-build.yml)

Windows paketine Tesseract ve dört dil verisi dahil edilmesi hedeflenir; başarılı paket testi olmadan yayımlanmaz. Linux ve macOS paketleri yerel Tesseract gerektirir. Arşivin tamamını çıkarın. İmzasız paketlerdir.

Ubuntu/Debian: `sudo apt install tesseract-ocr tesseract-ocr-tur tesseract-ocr-eng tesseract-ocr-deu tesseract-ocr-ara`.

macOS: `brew install tesseract tesseract-lang`.

## Kaynaktan

Python 3.12 ve Tk gereklidir. Windows'ta Tesseract kurun, PATH'e ekleyin veya ERVAOCR_TESSERACT ve ERVAOCR_TESSDATA ortam değişkenlerini kullanın.

    python -m venv .venv
    # Windows: .venv\Scripts\activate
    # Linux/macOS: source .venv/bin/activate
    python -m pip install -r requirements.txt
    python ervaocr.py

Test: python -m unittest -v. Paketleme: python -m pip install pyinstaller; python package.py.

## Sınırlar ve gizlilik

OCR sonucu belge kalitesine bağlıdır. El yazısı, karmaşık tablo hücreleri, matematik, damga ve imzalar garanti edilmez. Excel tablo çıktısı kelime konumlarına dayalı tahmindir; birleşik hücre yapısını ve orijinal biçimlendirmeyi korumaz. Aranabilir PDF sayfaları raster olarak yeniden oluşturur; özgün PDF bağlantıları, form, vektör ve dijital imzalar korunmaz. Metin düzenlemeleri sadece TXT/DOCX çıktısına uygulanır; PDF ve Excel motorun özgün tanımasını kullanır. Mali belge ve tutarları doğrulayın. En fazla 200 MB, 300 sayfa ve 24 milyon piksel/görüntü. Geçici görüntü ve sonuçlar yerelde saklanır, normal kapanışta silinir; çökme halinde geçici dosyalar kalabilir.

Tesseract: Apache-2.0, uygulama: MIT. Üçüncü taraf bağımlılıkları kendi lisanslarına tabidir.


## Otomatik güncelleme ve geliştirici

**ERVA Software Tools - Faruk KILINÇ**

1.0.1 ve sonraki resmi paketlerde otomatik güncelleme vardır. Eski paketler bir kez yeni sürüme geçmelidir. Uygulama açılışta ve saatlik olarak GitHub Releases üzerinden yeni sürüm arar; aynı uygulama ve işletim sistemi paketini indirir, SHA-256 özetiyle doğrular. Kurulum normal kapanıştan sonra yapılır; sonraki açılış yeni sürümdür. Eski kurulum yedeği aynı dizinin yanında tutulur. Kullanıcı klasörüne çıkarın; sistem tarafından korunan dizinlerde güncelleme uygulanamayabilir. Ağ yoksa normal işlemler çalışır. GitHub HTTPS ve asset özeti kullanılır, ayrı kod imzası yoktur. Kaynak koddan çalıştırmada otomatik güncelleme yapılmaz. MIT lisansı korunur; [NOTICE](../NOTICE.md).
