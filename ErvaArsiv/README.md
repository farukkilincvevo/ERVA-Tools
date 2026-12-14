# ErvaArsiv 1.0.0

![ErvaArsiv masaüstü ekran görüntüsü](../screenshots/ErvaArsiv.png)

**ERVA Software Tools - Faruk KILINÇ** · MIT · ücretsiz, açık kaynak.

İnternet/bulut hesabı gerektirmeyen, Windows, macOS ve Linux için yerel belge arşivi.

## Özellikler

- Belgeleri veya klasörleri içe aktar; dosyaları kullanıcı veri dizinindeki içerik-adresli depoya SHA-256 ile kaydet. Kaynak dosyalar **değiştirilmez**.
- Aynı içeriği farklı dosya adlarıyla tekrar eklersen ikinci kopya oluşturmaz. Mükerrer içerik önceki kayda yönlendirilir. En fazla 4 GiB/dosya ve 20.000 dosya/klasör toplu aktarımı.
- Firma, yıl/ay, tür, sanal klasör, etiketler ve notlarla katalogla. Başlık, etiket, firma, orijinal dosya adı ve çıkarılabilen belge metninde arama.
- PDF ilk sayfa ve görsellerin önizlemesi; PDF, DOCX, XLSX, XML, CSV, TXT, JSON gibi belgelerde desteklenen metin çıkarımı. Taranmış PDF'lerde otomatik OCR yoktur.
- Sisteminizde Tesseract varsa görsellere kullanıcı onayıyla isteğe bağlı yerel OCR. İmaj OCR doğruluğu ve dil paketleri garanti edilmez.
- Belgeyi dışa aktarırken SHA-256 kontrolü; aynı isimli var olan dosyayı ezmeden yeni dosya oluştur.
- Çöp kutusuna alma ve geri getirme (içerik diskte korunur); otomatik kalıcı silme yapılmaz.
- Yedekleme: yeni ErvaArsiv-Yedek klasörü; SHA-256 doğrulanan orijinal dosyalar + JSON metadata. Geri yükleme mevcut belgeleri ezmez, mükerrerleri atlar.

## Kullanım

1. Sol panelde isteğe bağlı firma ve sanal klasörü gir, **Dosya ekle** veya **Klasör ekle**.
2. Listeden belge seçerek bilgilerini düzenle, önizle, metin/etiket ile ara.
3. Arşiv yedeğini **Arşiv yedeği al** ile ayrı bir klasöre oluştur; **Yedek geri yükle** ile yalnız doğrulanmış içerikleri arşive ekle.
4. Sistem görüntüleyicisiyle açarken belge, kullanıcının uygulama veri dizininde **open-cache** adlı ayrı bir kopyaya çıkarılır. Bu, şifreli geçici dosya değil; hassas belgelerde bilgiyi dikkate al.

## Veri koruması ve sınırlar

Arşiv SQLite ve yerel SHA-256 içerik deposu kullanır. Şifreleme, kullanıcı kimlik doğrulaması, bulut senkronizasyonu, otomatik klasör izleme, yedekten tam atomik geri yükleme, dijital imza doğrulama, resmi mali mühür/GİB kontrolü yoktur. İçerik metni varsa katalog veritabanında açık metin olarak saklanır. Bilgisayar hesabı ve dosya sistemi erişim izinlerini koruyun.

Arşiv dosyaları uygulamanın kurulum klasöründe değil, kullanıcı verileri klasöründe tutulur:

- Windows: \`%LOCALAPPDATA%/ERVA Software Tools/ErvaArsiv\`
- macOS: \`~/Library/Application Support/ERVA Software Tools/ErvaArsiv\`
- Linux: \`~/.local/share/ERVA Software Tools/ErvaArsiv\` (XDG_DATA_HOME desteklenir)

Olası tarama hatalarında binary belge yine saklanır ama aranabilir metin üretilemeyebilir. Word eski \`.doc\`, Excel eski \`.xls\` metin çıkarımı desteklenmez. Çıkarılan metin makine tarafından oluşturulur; hukuki veya mali belge doğrulaması değildir. Yedekleme işlemi geri yüklemenin yerini tutmaz; kullanıcı kendi gerçek belgeleriyle deneme yapmalıdır.

## Geliştirme ve test

Python 3.12:

    python -m pip install -r requirements.txt
    python -m unittest -v
    python -m unittest discover -s ../shared -p 'test_*.py'
    python -m compileall -q .
    python ervaarsiv.py

Normal frozen uygulamalar sessiz resmî GitHub sürüm denetimini açılışta ve saatlik yapar. Bir güncelleme kullanıcı kapattıktan sonra güvenli şekilde uygulanır; var olan arşiv verisi kurulum dizininde olmadığı için değişmez.

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaArsiv-v1.0.0/ErvaArsiv-1.0.0-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaArsiv-v1.0.0/ErvaArsiv-1.0.0-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaArsiv-v1.0.0/ErvaArsiv-1.0.0-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaArsiv-v1.0.0/ErvaArsiv-1.0.0-Linux-Setup.run) |

Sürüm: 1.0.0. [Tüm paketler ve kaynak](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaArsiv-v1.0.0).

<!-- ERVA-INSTALL-END -->

[Kaynak kod](https://github.com/farukkilincvevo/ERVA-Tools/tree/main/ErvaArsiv) · [Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases)
