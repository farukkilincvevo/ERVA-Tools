# ErvaBackup 1.0.0

![ErvaBackup gerçek masaüstü arayüzü](../screenshots/ErvaBackup.png)

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBackup-v1.0.0/ErvaBackup-1.0.0-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBackup-v1.0.0/ErvaBackup-1.0.0-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBackup-v1.0.0/ErvaBackup-1.0.0-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaBackup-v1.0.0/ErvaBackup-1.0.0-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.0. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaBackup-v1.0.0).

<!-- ERVA-INSTALL-END -->

**ERVA Software Tools - Faruk KILINÇ**

Yerel ve harici disklere sürümlü, doğrulanmış klasör yedekleme.

- Kaynak ve hedef klasör seçimi; her başarılı işlem yeni tam kopya oluşturur.
- SHA-256 dosya bütünlüğü, manifest, yedek geçmişi, boş klasörlerin korunması.
- Bozuk veya eksik dosyada işlem başarısız olur; tamamlanmamış kopya görünür yedek olarak yayımlanmaz.
- Geri yükleme ayrı yeni klasöre, mevcut dosyaların üzerine yazmadan.
- 1, 6, 12, 24 ve 168 saatlik otomatik plan; uygulama açıkken çalışır. Geciken yedek uygulama tekrar açılınca alınır.
- İptal ve ilerleme, kullanıcı onayı olmadan eski yedek silinmez.
- Ortak otomatik güncelleme ve geliştirici ibaresi.

## İndir

[GitHub Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases) · [Derleme](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervabackup-build.yml)

Arşivin tamamını yazılabilir klasöre çıkarın. Paketler imzasızdır.

## Kaynaktan

Python 3.12 ve Tk.

    python -m pip install -r requirements.txt
    python ervabackup.py
    python -m unittest -v

## Sınırlar

Tam dosya kopyaları kullanılır, artımlı yedekleme veya otomatik silme yoktur; yeterli disk alanı gereklidir. Uygulama kapalıyken sistem servisi çalışmaz. Şifreleme, bulut, sistem imajı, açık veritabanlarının tutarlı anlık görüntüsü, ACL/izin/özel metadata koruması yoktur. Kaynak değişiyorsa işlem başarısız olabilir; tutarlı yedek için dosyaları kullanan uygulamaları kapatın. Sembolik bağlantı, özel dosya veya farklı bağlama noktası görülürse sessizce atlamak yerine yedek durur. Maksimum 200.000 dosya ve 50.000 klasör. Harici disk hedefinin doğru olduğundan emin olun. Manifest özeti yanlışlıkla bozulmayı tespit eder; saldırgana karşı imzalı veya şifreli depolama değildir. Yedekleri başka bir fiziksel diskte saklamak ve düzenli geri yükleme testi yapmak önerilir.

MIT lisansı. [NOTICE](../NOTICE.md).
