# ErvaServer 1.0.0

![Gerçek ErvaServer arayüzü](../screenshots/ErvaServer.png)

ERVA Software Tools - Faruk KILINÇ · MIT açık kaynak.

Windows/macOS/Linux masaüstünden yetkili Linux sunucularını SSH üzerinden izleme ve onaylı Docker işlemleri.

## İşlevler
- Birden çok sunucu profili (ad, IPv4/DNS, port, kullanıcı, özel anahtar yolu). Parola/özel anahtar içeriği saklanmaz.
- SSH sunucu anahtarı SHA-256 parmak izi gösterilir; bağımsız bir güvenilir kanaldan kontrol edilerek onaylanmadan bağlanılmaz. Değişen anahtarlara güven otomatik yenilenmez.
- SSH-agent/SSH anahtarı ile bağlantı, Linux CPU yük ortalaması, RAM, çalışma süresi; disk, ağ, systemd, UFW, Fail2ban ve hata logları.
- Docker listesi ve logları. Başlat/durdur/yeniden başlat her seferinde açık onay gerektirir.
- Sabit izinli komutlar; keyfî komut çalıştırma, ayrıcalık yükseltme veya buluta sır göndermeyi içermez.

## Güvenlik ve sınırlar
Uzak kullanıcı SSH erişimine ve uygun Docker yetkilerine sahip olmalı. Docker grubuna erişim yüksek ayrıcalık sağlayabilir. Bu sürüm yalnızca Linux hedef sunucuları destekler. Genel SSH terminali, dosya yöneticisi, sistem güvenlik kuralı değiştirme, otomatik 7/24 alarm/takip bulunmaz. UFW/Fail2ban için uzak kullanıcı yetkisizse sonuçlar eksik olabilir. Şifreler saklanmaz; sunucu adresi ve doğrulanan açık host key yerel kullanıcı yapılandırmasında tutulur.

## Kaynaktan test
Python 3.12, requirements.txt bağımlılıkları.

    python -m pip install -r requirements.txt
    python -m unittest discover -s . -p 'test_*.py' -v
    python ervaserver.py

Paketli uygulama başlangıçta ve saatlik sessiz ERVA güncelleme denetimi kullanır. Üretim sunucularının her yetki/ağ koşulunda doğrulama yapıldığı iddia edilmez.

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaServer-v1.0.0/ErvaServer-1.0.0-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaServer-v1.0.0/ErvaServer-1.0.0-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaServer-v1.0.0/ErvaServer-1.0.0-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaServer-v1.0.0/ErvaServer-1.0.0-Linux-Setup.run) |

Sürüm: 1.0.0. [Tüm paketler ve kaynak](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaServer-v1.0.0).

<!-- ERVA-INSTALL-END -->
