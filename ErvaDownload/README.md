# ErvaDownload 1.0.0

**ERVA Software Tools - Faruk KILINÇ**

Windows, macOS ve Linux için açık kaynak HTTP/HTTPS indirme yöneticisi.

![ErvaDownload](../screenshots/ErvaDownload.png)

## Özellikler

- Kalıcı indirme kuyruğu, üç eşzamanlı indirme, hız ve boyut göstergesi.
- Duraklatma ve devam: sunucu güçlü ETag ve Range destekliyorsa kalan baytlardan devam eder; aksi halde güvenli şekilde baştan indirir.
- Aynı adlı dosyalar üzerine yazılmaz; SHA-256 sonucu gösterilir (beklenen dış özetle karşılaştırma değildir).
- Tarayıcı uzantısı (Chromium ailesi ve Firefox), sağ tık menüsü ve URL gönderme.
- Yerel, isteğe bağlı, eşleştirme kodlu 127.0.0.1 köprüsü.
- Otomatik masaüstü güncellemesi ve ortak geliştirici ibaresi.

## İndir

[GitHub Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases) · [Uzantı kurulumu](extension/) · [Derleme](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervadownload-build.yml)

## Kaynaktan

Python 3.12 ve Tk gerekir.

    python -m pip install -r requirements.txt
    python ervadownload.py
    python -m unittest -v

## Sınırlar

İlk sürüm dosya başına tek bağlantı kullanır; farklı dosyalar eşzamanlı çalışır. Çok parçalı hızlandırma, zamanlayıcı, HLS/DASH çözümleme, site oturumlarını aktarma ve DRM dahil değildir. HTTP düz metin olabilir; HTTPS tercih edin. Uzantılar mağazalarda yayımlanmamıştır, elle ilk kurulum gerekir. Firefox geçici geliştirici kurulumudur. Masaüstü paketleri imzasızdır. Tamamlanmamış dosyalar hedefte .part olarak tutulur; kayıt kaldırılırsa silinir. URL ve eşleştirme kodu yerel ayarlarda saklanır; gizli URL'leri paylaşmayın. Yalnız indirme hakkınız olan dosyaları indirin.

MIT lisansı. [NOTICE](../NOTICE.md).
