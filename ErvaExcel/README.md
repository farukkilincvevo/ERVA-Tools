# ErvaExcel 1.0.1

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaExcel-v1.0.1/ErvaExcel-1.0.1-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaExcel-v1.0.1/ErvaExcel-1.0.1-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaExcel-v1.0.1/ErvaExcel-1.0.1-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaExcel-v1.0.1/ErvaExcel-1.0.1-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.1. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaExcel-v1.0.1).

<!-- ERVA-INSTALL-END -->

ERVA Tools serisinin Türkçe, ücretsiz ve çevrimdışı genel amaçlı tablo çalışma alanı. Microsoft Excel kurulumu gerekmez.

![ErvaExcel](../screenshots/ErvaExcel.png)

## Özellikler

- XLSX, XLSM, eski XLS ve CSV okuma; sayfa seçimi ve kaynak/sonuç önizlemesi.
- Birleştirme (ortak sütun adları), iki dosya karşılaştırma (ortak anahtar, farklı değerler, eksik ve mükerrer kayıt raporu).
- Mükerrerleri bulma/kaldırma, boş satır silme, boşluk temizleme, boş hücre doldurma, bul/değiştir, harf dönüşümü.
- Sütun seçme, metin filtreleme, artan/azalan sıralama, grup sayımı, değere göre ayrı sayfalara bölme.
- Biçimlendirilmiş XLSX ve UTF-8 CSV dışa aktarma. Kaynak dosyalar değiştirilmez.

## İndir

[GitHub Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases) • [Derleme ve test](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervaexcel-build.yml).

Hazır paketler ancak otomatik testler tamamlanınca yayımlanır. Arşivin tamamını çıkarın. Paketler imzasızdır.

## Kaynaktan çalıştırma

Python 3.12 ve Tk gereklidir. Linux için python3-tk, macOS ve Windows için Tk içeren Python kurulumu kullanın.

    python -m venv .venv
    # Windows: .venv\Scripts\activate
    # Linux/macOS: source .venv/bin/activate
    python -m pip install -r requirements.txt
    python ervaexcel.py

Test: python -m unittest -v. Derleme: python -m pip install pyinstaller ardından python package.py.

## Sınırlar

İlk satır başlık kabul edilir. Birleştirme ve iki dosya karşılaştırma her dosya için en son seçilen sayfayı (seçilmediyse ilk sayfayı) kullanır; diğer işlemler aktif sayfada çalışır. Formüllerin önceden hesaplanmış değerleri okunur; hesaplanmamış formüller boş olabilir. Makro, biçimlendirme, grafik, bağlantı ve Excel formülleri yeniden oluşturulmaz; yeni veri tablosu üretilir. CSV hücreleri metin olarak okunur; formül benzeri metinler dışa aktarımda güvenlik için ön ek alabilir. Karşılaştırma tür duyarlıdır (metin "1" ile sayı 1 farklı anahtardır). 100 MB giriş, 200.000 satır, 250 sütun ve 2 milyon hücre sınırı vardır. Excel PDF dönüşümü ve tam çalışma kitabı düzenleme henüz yoktur. MIT lisansı.


## Otomatik güncelleme ve geliştirici

**ERVA Software Tools - Faruk KILINÇ**

1.0.1 ve sonraki resmi paketlerde otomatik güncelleme vardır. Eski paketler bir kez yeni sürüme geçmelidir. Uygulama açılışta ve saatlik olarak GitHub Releases üzerinden yeni sürüm arar; aynı uygulama ve işletim sistemi paketini indirir, SHA-256 özetiyle doğrular. Kurulum normal kapanıştan sonra yapılır; sonraki açılış yeni sürümdür. Eski kurulum yedeği aynı dizinin yanında tutulur. Kullanıcı klasörüne çıkarın; sistem tarafından korunan dizinlerde güncelleme uygulanamayabilir. Ağ yoksa normal işlemler çalışır. GitHub HTTPS ve asset özeti kullanılır, ayrı kod imzası yoktur. Kaynak koddan çalıştırmada otomatik güncelleme yapılmaz. MIT lisansı korunur; [NOTICE](../NOTICE.md).
