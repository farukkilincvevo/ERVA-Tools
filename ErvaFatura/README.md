# ErvaFatura 1.0.0

<!-- ERVA-INSTALL-START -->
## Kurulum dosyaları

| Windows | macOS | Linux |
| --- | --- | --- |
| [Kurulum EXE](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaFatura-v1.0.0/ErvaFatura-1.0.0-Windows-Setup.exe) | [DMG](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaFatura-v1.0.0/ErvaFatura-1.0.0-macOS.dmg) | [DEB](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaFatura-v1.0.0/ErvaFatura-1.0.0-Linux-amd64.deb) · [RUN](https://github.com/farukkilincvevo/ERVA-Tools/releases/download/ErvaFatura-v1.0.0/ErvaFatura-1.0.0-Linux-Setup.run) |

Yayımlanan sürüm: 1.0.0. [Tüm paketler](https://github.com/farukkilincvevo/ERVA-Tools/releases/tag/ErvaFatura-v1.0.0).

<!-- ERVA-INSTALL-END -->

**ERVA Software Tools - Faruk KILINÇ**

Çevrimdışı UBL-TR e-Fatura/e-Arşiv XML analiz aracı. XML ve ZIP dosyalarından beyan edilen değerleri okur; faturaları değiştirmez.

![ErvaFatura](../screenshots/ErvaFatura.png)

## Özellikler

- Toplu XML/ZIP ve klasör aktarımı, ETTN veya satıcı/fatura numarası ile mükerrer kontrolü.
- Kendi VKN/TCKN bilgisine göre alış/satış ayrımı. Tarih ve firma arama filtreleri.
- Fatura başlıkları, satıcı/alıcı, profil/tür, kalemler, miktar, fiyat, iskonto, vergi kodu, KDV dahil beyan edilen vergiler ve tevkifat.
- Para birimi, belge türü ve aya göre ayrı özetler. Eksik tutarlar işaretlenir, uydurulmaz.
- Excel'de faturalar, kalemler, vergiler, aylık özet, kontroller, aktarım sorunları ve bilgi sayfaları.
- Otomatik güncelleme: resmi paketlerde açılış ve saatlik kontrol, SHA-256 doğrulaması, kapanışta kurulum, eski sürüm yedeği.

## İndir

[GitHub Releases](https://github.com/farukkilincvevo/ERVA-Tools/releases) • [Derleme ve test](https://github.com/farukkilincvevo/ERVA-Tools/actions/workflows/ervafatura-build.yml)

Arşivin tamamını kullanıcı tarafından yazılabilir klasöre çıkarın. Paketler imzasızdır. Kaynak çalıştırmada otomatik güncelleme yoktur.

## Kaynaktan

Python 3.12 ve Tk gerekir.

    python -m pip install -r requirements.txt
    python ervafatura.py
    python -m unittest -v

## Sınırlar

UBL XML (Invoice ve CreditNote) desteklenir; PDF veya fotoğraftan fatura çıkarımı bu sürümde yoktur. Mali mühür, e-imza, GİB durum, XSD ve resmi muhasebe kayıt doğrulaması yapılmaz. XML içindeki beyan edilen veriler esas alınır. İade ve alacak belgeleri türlerine göre ayrı gruplandırılır; otomatik işaret dönüşümü yapılmaz. Para birimleri çevrilmez, belge ve kalem seviyesindeki vergiler birlikte toplanmamalıdır. Kontrol notları kesin mevzuat uygunluğu anlamına gelmez. 2000 belge, 200.000 kalem, 32 MB/XML, 256 MB açılmış ZIP XML sınırı. Veriler yerelde bellekte tutulur; kaydetmeden kapanırsa çalışma alanı saklanmaz. Excel çıktısı kullanıcı tarafından doğrulanmalıdır.

MIT lisansı. [NOTICE](../NOTICE.md).
