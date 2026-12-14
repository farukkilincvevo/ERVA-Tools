# ErvaTransfer 1.0.0

![ErvaTransfer gerçek masaüstü ekran görüntüsü](../screenshots/ErvaTransfer.png)

**ERVA Software Tools - Faruk KILINÇ** — MIT lisansı.

ErvaTransfer, aynı yerel ağdaki **Windows, macOS ve Linux** bilgisayarlar arasında bulut hesabı olmadan, karşılıklı onayla dosya ve klasör aktarımı sağlar.

## Kullanım

1. Alıcı bilgisayarda uygulamayı açın, hedef klasörü belirleyip **Almayı başlat** seçeneğini kullanın.
2. Alıcının IP adresini, bağlantı portunu ve oturuma özel **20 karakterlik eşleştirme kodunu** göndericideki ilgili alanlara girin. Desteklenen ortamlarda **Yerel ağdaki cihazları bul** ile IP/port otomatik doldurulur. QR kodu aynı bilgileri metin biçiminde taşır; telefon için ayrı bir uygulama değildir.
3. Gönderen bilgisayarda bir veya birden çok dosya ya da bir klasör seçip **Gönder** düğmesine basın.
4. Alıcı ekrandaki gönderici/IP/dosya sayısı/boyut özetini inceleyerek **kabul eder veya reddeder**.
5. Transfer, SHA-256 kontrolleri geçtikten sonra hedefte **yeni bir ErvaTransfer-... klasörü** olarak görünür. Mevcut dosyaların üzerine yazılmaz.

Dosyalar kaynak cihazdan hedefe **doğrudan**, AES-256-GCM ile şifreli olarak taşınır. Eşleştirme kodu ağda açık metin gönderilmez. İptal/bağlantı kopması durumunda kısmi dosyalar temizlenir; aktarım otomatik devam etmez. Hedef klasör dışında dosya oluşturulmaması için göreli yollar doğrulanır. Sembolik bağlantı aktarımı reddedilir.

**Sınırlar:** Yalnızca özel/yerel IPv4 ağları (127.0.0.1, 10/8, 172.16/12, 192.168/16, IPv4 link-local); UDP 48771 keşfi ve TCP 48770 (port doluysa alıcı hata verir). Ağ/OS güvenlik duvarı izinleri gerekebilir. İnternet/WAN, iPhone/Android yerel uygulaması, otomatik devam ve bulut senkronizasyonu yoktur. En fazla 20.000 dosya ve 2 TiB; bu değerler tüm fiziksel ortamlarda başarı garantisi değildir. QR içindeki kodu güvenmediğiniz kişilerle paylaşmayın. Şifrenin gücü 96 bit rastgele koddan gelir; bu, kurumsal kimlik doğrulama altyapısı yerine geçmez.

## Güvenli test ve geliştirme

Python 3.12:

    python -m pip install -r requirements.txt
    python -m unittest -v
    python -m unittest discover -s ../shared -p "test_*.py"
    python -m compileall -q .
    python ervatransfer.py

Sürümün tek tanımı: \`transfer_core.VERSION\`. Normal dağıtımlarda ortak güncelleyici resmi GitHub Releases paketlerini açılışta ve saatlik kontrol eder; kullanıcı çalışmasını kesmeden uygulama kapanışında güvenli güncelleme uygular.

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTransfer-v1.0.0/ErvaTransfer-1.0.0-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTransfer-v1.0.0/ErvaTransfer-1.0.0-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTransfer-v1.0.0/ErvaTransfer-1.0.0-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTransfer-v1.0.0/ErvaTransfer-1.0.0-Linux-Setup.run) |

Sürüm: 1.0.0. [Tüm paketler ve kaynak](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaTransfer-v1.0.0).

<!-- ERVA-INSTALL-END -->

Kaynak kod: [ERVA Tools](https://github.com/farukkilincvevo/ERVA-Tools/tree/main/ErvaTransfer) • [Tüm yayınlar](https://github.com/farukkilincvevo/ERVA-Tools/releases)
