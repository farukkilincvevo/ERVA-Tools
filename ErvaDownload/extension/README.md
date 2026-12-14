# ErvaDownload tarayıcı entegrasyonu 1.0.2

**ERVA Software Tools - Faruk KILINÇ**

Uzantılar artık uygulama paketi içinde gelir. Masaüstü uygulamasını bir kez başlatın; yerel Native Messaging kaydı işletim sisteminize göre hazırlanır. Eşleştirme kodu gerekmez. Uygulama kapalıysa uzantı açabilir.

Chrome / Edge / Brave / Chromium / Vivaldi / Opera: uygulamada Uzantı klasörünü aç, tarayıcı uzantılar sayfasında geliştirici modunu etkinleştir, Paketlenmemiş öğe yükle ile chromium klasörünü seç. Firefox: about:debugging#/runtime/this-firefox > Geçici eklenti yükle > firefox/manifest.json. Firefox kalıcı kurulum için Mozilla imzası gerekir. Chrome ve Edge mağaza yayını ve kullanıcı onayı tamamlanmadan otomatik sessiz kurulum yapılamaz. Tarayıcı politikaları veya güvenlik ayarları değiştirilmez. Safari ve sandbox'lı tarayıcı paketleri doğrulanmamıştır.

Uzantı simgesinde otomatik devralmayı açabilirsiniz. HTTP(S) tarayıcı indirmeleri duraklatılır, ErvaDownload kuyruğuna kabul edilince tarayıcı indirmesi iptal edilir. Kabul edilmezse tarayıcı indirmesi sürdürülür. Giriş gerektiren, tek kullanımlık veya özel oturumlu URL'ler masaüstünde başarısız olabilir; tekrar tarayıcıdan indirin. Gizli sekmeler devralınmaz. Çerezler/parolalar aktarılmaz. Sağ tık ve manuel bağlantı gönderimi de desteklenir. Masaüstü güncellemesi uzantı dosyalarını yeniler; mağaza dışı uzantıyı tarayıcıda yeniden yüklemek gerekebilir.

MIT lisansı.
