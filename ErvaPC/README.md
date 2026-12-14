# ErvaPC 1.0.1

![ErvaPC gerçek masaüstü arayüzü](../screenshots/ErvaPC.png)

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPC-v1.0.1/ErvaPC-1.0.1-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPC-v1.0.1/ErvaPC-1.0.1-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPC-v1.0.1/ErvaPC-1.0.1-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaPC-v1.0.1/ErvaPC-1.0.1-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.1. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaPC-v1.0.1).

<!-- ERVA-INSTALL-END -->

**ERVA Software Tools - Faruk KILINÇ**

Ücretsiz, yerel bilgisayar inceleme ve kontrollü disk temizleme aracı. Yönetici yetkisi istemez.

## Araçlar

- Canlı CPU ve RAM göstergeleri, sistem mimarisi, çekirdek, frekans, swap, çalışma süresi ve varsa batarya/sıcaklık sensörleri.
- Bağlı diskler, dosya sistemi, kapasite ve doluluk.
- Çalışan işlemler (PID, RAM, durum, iş parçacığı), arama.
- Ağ arayüzleri, bağlantı durumu, nominal hız, gönderilen/alınan toplam veri.
- Klasör alan analizi, alt klasör grupları ve en büyük 100 dosya, geçici klasör incelemesi.
- Eşik tabanlı bakım önerileri ve kullanıcı tarafından seçilen yerel JSON tanılama raporu.
- Hızlı temizlik (eski geçici dosya ve küçük resimler), tam temizlik (ek olarak tarayıcı, shader, paket önbelleği ve eski çökme raporları). Kategori seçimi, boyut/ilk 1000 dosya önizlemesi, açık onay ve iptal.
- Ortak otomatik güncelleme sistemi: açılış ve saatlik kontrol, SHA-256 doğrulaması, kapanışta kurulum ve önceki sürüm yedeği.

## İndir

[GitHub Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases) • [Derleme](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervapc-build.yml)

Arşivin tamamını yazılabilir bir kullanıcı klasörüne çıkarın. İmzasız paketler.

## Kaynaktan

Python 3.12 ve Tk gerekir.

    python -m pip install -r requirements.txt
    python ervapc.py
    python -m unittest -v

## Sınırlar

Bu araç antivirüs, SMART disk testi, donanım stres testi veya sürücü güncelleyici değildir. Disk ve RAM göstergeleri sağlık garantisi vermez. Sensörler işletim sistemi ve donanıma göre değişir. Ağ sayaçları anlık internet hız testi değildir. Disk analizinde sembolik bağlantılar, junction ve diğer dosya sistemleri atlanır; 200.000 dosya / 30.000 klasör sınırı vardır, iptal veya sınırda kısmi sonuç gösterilir. Mantıksal dosya boyutu ölçülür; sıkıştırma ve hardlink nedeniyle fiziksel disk kullanımı farklı olabilir. Temizlik yalnız önceden belirlenmiş kullanıcı önbellekleri ve belirli eski geçici dosya türlerinde çalışır; yaş sınırları 7–30 gündür. Sistem dosyaları, belgeler, indirilenler, çerezler, parolalar ve geri dönüşüm kutusu kapsam dışıdır. Kullanımda olan tanınmış tarayıcıların önbelleği atlanır. Seçilen adaylar kalıcı silinir; işlem geri alınamaz. Değişen dosyalar, bağlantılar ve hardlinkler atlanır. Gerçek kazanılan alan mantıksal boyuttan farklı olabilir. Kayıt defteri değiştirme, servis kapatma, disk biçimlendirme ve otomatik hızlandırma yoktur. JSON raporu dosya yolları ve işlem adları içerebilir; paylaşmadan önce kontrol edin. Belge ve sistem verileri ağa gönderilmez; güncelleyici GitHub'a bağlanır.

MIT lisansı. [NOTICE](../NOTICE.md).
