# ErvaDownload 1.0.2 (kaynak)

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaDownload-v1.0.0/ErvaDownload-1.0.0-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaDownload-v1.0.0/ErvaDownload-1.0.0-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaDownload-v1.0.0/ErvaDownload-1.0.0-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaDownload-v1.0.0/ErvaDownload-1.0.0-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.0. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaDownload-v1.0.0).

<!-- ERVA-INSTALL-END -->

**ERVA Software Tools - Faruk KILINÇ**

Windows, macOS ve Linux için açık kaynak HTTP/HTTPS indirme yöneticisi.

![ErvaDownload](../screenshots/ErvaDownload.png)

## Özellikler

- Kalıcı indirme kuyruğu, üç eşzamanlı indirme, hız ve boyut göstergesi.
- Duraklatma ve devam: sunucu güçlü ETag ve Range destekliyorsa kalan baytlardan devam eder; aksi halde güvenli şekilde baştan indirir.
- Aynı adlı dosyalar üzerine yazılmaz; SHA-256 sonucu gösterilir (beklenen dış özetle karşılaştırma değildir).
- Tarayıcı uzantısı (Chromium ailesi ve Firefox), sağ tık menüsü ve URL gönderme.
- Pakete gömülü Chromium/Firefox uzantısı, işletim sistemine göre Native Messaging kaydı, kod gerektirmeyen eşleştirme.
- Tarayıcıdan otomatik devralma (isteğe bağlı), uygulama kapalıysa başlatma, pencere kapanınca arka planda çalışma. Windows sistem tepsisi; macOS/Linux küçültme. İsteğe bağlı oturum açılışında başlatma.
- Otomatik masaüstü güncellemesi ve ortak geliştirici ibaresi.

## İndir

[GitHub Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases) · [Uzantı kurulumu](extension/) · [Derleme](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervadownload-build.yml)

## Kaynaktan

Python 3.12 ve Tk gerekir.

    python -m pip install -r requirements.txt
    python ervadownload.py
    python -m unittest -v

## Sınırlar

İlk sürüm dosya başına tek bağlantı kullanır; farklı dosyalar eşzamanlı çalışır. Çok parçalı hızlandırma, zamanlayıcı, HLS/DASH çözümleme, site oturumlarını aktarma ve DRM dahil değildir. HTTP düz metin olabilir; HTTPS tercih edin. Uzantılar mağazalarda yayımlanmamıştır, tarayıcı güvenlik onayı/ilk geliştirici kurulumu gerekir. Firefox geçici geliştirici kurulumudur. Tarayıcıdan devralmada oturum gerektiren URL'ler başarısız olabilir. Masaüstü paketleri imzasızdır. Tamamlanmamış dosyalar hedefte .part olarak tutulur; kayıt kaldırılırsa silinir. URL ve dahili yerel bağlantı anahtarı yerel ayarlarda saklanır; kullanıcıdan eşleştirme kodu istenmez; gizli URL'leri paylaşmayın. Yalnız indirme hakkınız olan dosyaları indirin.

MIT lisansı. [NOTICE](../NOTICE.md).
