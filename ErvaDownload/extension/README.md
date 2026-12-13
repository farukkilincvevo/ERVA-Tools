# ErvaDownload tarayıcı uzantısı

**ERVA Software Tools - Faruk KILINÇ**

Chrome, Edge, Brave, Opera ve diğer Chromium tarayıcıları için chromium klasörü; Firefox için firefox klasörü.

1. Masaüstü ErvaDownload uygulamasını açın. Tarayıcı bağlantısını etkinleştirip eşleştirme kodunu kopyalayın.
2. Chrome: chrome://extensions, Edge: edge://extensions, Brave: brave://extensions. Geliştirici modu > Paketlenmemiş öğe yükle > chromium klasörünü seçin. Opera'da uzantılar sayfasından geliştirici modunu açın.
3. Firefox: about:debugging#/runtime/this-firefox > Geçici eklenti yükle > firefox/manifest.json. Bu geçici kurulum tarayıcı kapanınca kaldırılır; kalıcı kurulum için Mozilla imzalı dağıtım gerekir.
4. Uzantı simgesinden kodu kaydedin. Bir bağlantıya sağ tıklayıp ErvaDownload ile indir seçin veya açılır pencereden bağlantıyı gönderin.

Uzantı tarama geçmişi, çerez, parola, oturum veya tüm sitelerin içeriğini okumaz. Yalnız kullanıcının seçtiği URL'yi 127.0.0.1:48763 adresine gönderir. Masaüstü uygulaması açık olmalıdır. URL bir web sayfasıysa HTML indirilir; medya çözümleme, DRM, giriş gerektiren kaynaklar ve otomatik tarayıcı indirme yakalama dahil değildir. Mağaza yayımlaması veya Safari paketi mevcut değildir. Geliştirici modunda kurulan uzantılar otomatik mağaza güncellemesi almaz.

MIT lisansı.
