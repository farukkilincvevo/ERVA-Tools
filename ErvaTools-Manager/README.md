# ErvaTools-Manager 1.0.0

![Gerçek ErvaTools-Manager arayüzü](../screenshots/ErvaTools-Manager.png)

ERVA Software Tools - Faruk KILINÇ · MIT açık kaynak.

12 ERVA uygulamasını tek merkezden gör, sürümünü karşılaştır, doğrulanmış normal kurulumunu başlat.

## İşlevler
- Kurulu uygulamalar resmî marker ve çalıştırılabilir dosya ile doğrulanır; kullanıcı verileri kurulum dizininden ayrı tutulur.
- GitHub Releases üzerinden her uygulamanın en yeni kararlı sürümü okunur.
- Windows x64 Setup EXE, macOS Apple Silicon DMG, Linux x86_64 RUN indirilir, dosya boyutu ve GitHub SHA-256 doğrulanır. Linux DEB de altyapıda desteklenir.
- Kullanıcının açık onayından sonra sistemin gerçek kurulum aracı açılır; kurulum tamamlandı diye otomatik işaretlenmez.
- Doğrulanmış Windows kurulumunu resmî Uninstall.exe üzerinden kaldırma başlatılabilir.
- macOS kaldırma Finder, Linux DEB kaldırma sistem paket yöneticisi üzerinden yapılır (tek tık kaldırma bu sistemlerde yok).
- Kendi uygulaması için resmî ERVA sessiz otomatik güncelleyici mevcuttur.

## Güvenlik ve sınırlar
Kurulum paketleri yalnızca farukkilincvevo/ERVA-Tools resmî kararlı yayınlarından alınır. GitHub hesabına karşı bağımsız imza, Windows Authenticode veya macOS Developer ID notarizasyonu henüz yoktur. Windows/macOS/Linux ARM ve macOS Intel paketleri doğrulanmamıştır. Kullanıcıdan onaysız ayrıcalıklı kurulum/kaldırma yapılmaz. Yerel sürüm listesi kurulumdan sonra ayrıca yenilenmelidir; uygulamalar zorla kapatılmaz.

## Kaynaktan test
Python 3.12, requirements.txt bağımlılıkları.

    python -m pip install -r requirements.txt
    python -m unittest discover -s . -p 'test_*.py' -v
    python ervamanager.py

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTools-Manager-v1.0.0/ErvaTools-Manager-1.0.0-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTools-Manager-v1.0.0/ErvaTools-Manager-1.0.0-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTools-Manager-v1.0.0/ErvaTools-Manager-1.0.0-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaTools-Manager-v1.0.0/ErvaTools-Manager-1.0.0-Linux-Setup.run) |

Sürüm: 1.0.0. [Tüm paketler ve kaynak](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaTools-Manager-v1.0.0).

<!-- ERVA-INSTALL-END -->
