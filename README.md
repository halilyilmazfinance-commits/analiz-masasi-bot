# Analiz Masası

@Analizmasasi1 için GitHub Actions üzerinde çalışan Türkçe ekonomi haber botu. GitHub Secrets servis anahtarlarını, state.json ise kuyruk, API tüketimi ve teslim kayıtlarını tutar. Herkese açık duruma anahtar veya açık özel sohbet kimliği eklemeyin.

[İlk gerçek haber](https://x.com/Analizmasasi1/status/2130292817712882117) · [Yayın ve teslim çalışması](https://github.com/halilyilmazfinance-commits/analiz-masasi-bot/actions/runs/48070016395) · [Otomatik çalışmalar](https://github.com/halilyilmazfinance-commits/analiz-masasi-bot/actions/workflows/bot.yml)

## 36 maddelik denetim — 8 Aralık 2026

| No | Talimat | Önce | Güncel uygulama ve doğrulama sınırı |
|---:|---|---|---|
| 1 | Sistem kimliği | GitHub zamanlayıcısı vardı | @Analizmasasi1 için ilk gerçek yayın ve Buffer teslim kaydı doğrulandı. |
| 2 | Ücretsiz çalışma | Sayaçlar eksikti | Herkese açık depoda standart runner. Kullanıcı Gemini ve Cloudinary ücretsiz planlarını teyit etti. |
| 3 | Marka | Temel kart vardı | Lacivert-altın kartta haber, yıldız, ürün, gerekçe, güncel soru, kaynak ve TSİ saati. |
| 4 | Paylaşım sayısı | Günlük üst sınır vardı | Normal hedef 8–12, yüksek önemde en çok 15; kayan 30 günde en çok 360. Hedefe ulaşma haber akışına bağlı. |
| 5 | Aralık ve kuyruk | Tarama geçiciydi | Kalıcı kuyruk, 15/30/45 dakika, en fazla bir bekleyen teslimat. |
| 6 | Kaynaklar | 17 kaynak tanımlıydı | 23 uç nokta yapılandırıldı. Son ölçümde 15’i okunabildi; erişim hatalarında geri çekilme uygulanıyor. |
| 7 | Haber kategorileri | Editör metninde tanımlıydı | Kategori ve kaynak kanıtına bağlı ürün sözlüğü uygulanıyor; her kategoride canlı yayın henüz ölçülmedi. |
| 8 | Türkiye ve siyaset | Tarafsızlık talimatı vardı | Ekonomik etki, kaynak ve ürün bağı şart. Siyasi açıklama örneğinin canlı testi bekleniyor. |
| 9 | Önem yıldızı | Yıldız puandan türetiliyordu | İki veya üç editoryal yıldız zorunlu, hem metinde hem görselde gösteriliyor. |
| 10 | Kalite puanı | Modelin toplam puanı kullanılıyordu | Beş puan bileşeninin tavanı kodla doğrulanıyor. Yayında muhafazakâr alt eşik 80. |
| 11 | Ürün etkileri | Metin talimatına bağlıydı | Bir ila üç ilgili ürün, kaynak alıntısı, koşullu yön ve ekonomik gerekçe zorunlu. |
| 12 | Veri açıklamaları | Sayı denetimi sınırlıydı | Ürün gerekçesi ve sorudaki rakamlar da kaynakla sınanıyor. Beklenti/gerçekleşen ayrımı editoryal; bağımsız canlı fiyat tepkisi ölçümü yok. |
| 13 | Eski haber | Altı saatlik filtre vardı | Gelecek zaman ve altı saati geçen kayıtlar engelleniyor; gönderim öncesinde tekrar kontrol ediliyor. |
| 14 | Tekrarlar | Başlık ve URL denetimi vardı | Anlamlı URL parametreleri korunuyor; olay geçmişi ve belirsiz teslimat kilidi kullanılıyor. |
| 15 | X metni | Serbest metin üretiliyordu | Haber, yıldız, ürün/yön, güncel soru ve hashtag koddan oluşturuluyor. Kaynak URL için 23 karakter ayrılıyor. |
| 16 | Hashtag | Rastlantısal adet kullanılıyordu | Ürün ve olay etiketlerine öncelik veriliyor. Önce sekiz deneniyor; gerekçeli metin ve görselli sürüm ayrı ölçülüyor. |
| 17 | İnfografik | Başlık ve ikon kartı vardı | Yeni kartta en fazla üç ürünün yönü ve gerekçesi var. Taşan kart reddediliyor. Medya erişilemezse tüm gerekçeleri taşıyan metin aranıyor. |
| 18 | İçerik dağılımı | Kota dağılımı yoktu | Hedefler %55 haber, %15 analiz, %10 soru, %10 eğitim, %10 topluluk. Düşük örneklemde dağılım korunuyor. |
| 19 | Markalı seriler | Sınırlı kategori vardı | Sekiz seri editör tanımına ve yayın geçmişine eklendi. Tüm seriler için canlı örnek henüz yok. |
| 20 | Takipçi kazanımı | İsteğe bağlı çağrı vardı | Dönüşümlü doğal takip çağrısı ve marka kartı; net takipçi artışı henüz ölçülmedi. |
| 21 | Yorum | Genel soru önerisi vardı | Her gönderide kaynak olayı veya ürünle bağlantılı güncel soru zorunlu. Genel soruyu reddeden test var. |
| 22 | DM kazanımı | Çağrı için sayaç yoktu | Günlük en fazla iki gönüllü DM daveti. Gelen DM dönüşümü için doğrulanmış veri yok. |
| 23 | Sadakat | Açık takip mekanizması yoktu | Seri ve güncelleme geçmişi tutuluyor. Yorum metinlerinden sık sorulan konu çıkarımı doğrulanmadı. |
| 24 | Profil | Şablon eksikti | 400×400 avatar ve 1500×500 kapak şablonları profile/ altında. Bio ve sabit gönderi önerisi README’de. |
| 25 | Ölçüme dayalı iyileştirme | Analitik alınmıyordu | Buffer metrikleri alınarak gönderi kimliğine bağlandı. Beş örnek ve bin gösterim eşiğiyle tercih üretimi test edildi. |
| 26 | Buffer ve X | Kabul gerçek X bağlantısından ayrılmıyordu | Bağlı hesap ve gerçek X bağlantısı doğrulandı. İlk yayının kaynak kontrolü editoryal olarak yapıldı. |
| 27 | Buffer kotası | 850/1000 kısmi sınırı vardı | Kayan 15 dakika, gün ve 30 gün; başarısız istekler dahil sayaç, normal bütçe, rezerv ve bekleme. |
| 28 | Diğer kotalar | Cloudinary sayacı yoktu | Cloudinary 40 girişim/30 gün, Gemini yerel 24/gün ve 600/30 gün. Gerçek plan tüketimi panolarla ayrıca ölçülür. |
| 29 | Akıllı tarama | Tüm kaynaklar sırayla taranıyordu | Paralel tarama, kaynak sağlık kaydı ve geri çekilme. BLS takvimine canlı erişim doğrulanmadı. |
| 30 | Yönetici bildirimi | Teslim sonucu denetlenmiyordu | @KazananKl özel sohbeti ve gerçek gönderi bağlantısının teslimi doğrulandı. |
| 31 | Günlük rapor | Yalnız gönderim sayısı vardı | 23.55 TSİ tetikleyicisi, gecikme telafisi, kaynak/kota/performans özeti ve teslim onayı. İlk özel rapor ulaştı. |
| 32 | Haftalık strateji | Haftalık yalnız gönderi sayılıyordu | Son 7 gün, önceki 7 gün, son 30 gün ve ölçülebilen gruplar karşılaştırılıyor. İlk tam haftalık sonuç henüz yok. |
| 33 | Düzeltme | Aynı URL engelleniyordu | Açık düzeltme ve değişen içerik önceki yayına bağlanıyor. Testte tekrar düzeltme reddedildi. |
| 34 | Dayanıklılık | Belirsiz gönderim kilidi vardı | İstek öncesi kalıcı kayıt, gönderim evresi ve git yazma denemeleri. Kişisel rapor kimliği şifreli. |
| 35 | Çalışma mimarisi | GitHub Actions vardı | Kullanıcının güncel tercihiyle GitHub Actions ve Python. İş bilgisayarın kapalıyken GitHub’da yürür; zamanlayıcı gecikebilir. |
| 36 | Öncelik sırası | Talimat düzeyindeydi | Kaynak, güncellik, kalite ve ürün ilişkisi yayın öncesinde denetlenir. Eksik taslak ücretsiz kota içinde yeniden oluşturulur. |

## Profil metinleri

**Bio** · Türkiye ve dünyadan ekonomi haberleri. Altın, döviz, enerji, borsa ve kriptoda gelişmeler, olası etkiler ve kaynaklar. Genel sorular için DM.

**Sabit gönderi önerisi** · Bir ekonomik veri açıklandığında hangi ürünü, neden etkileyebilir? Analiz Masası'nda haberin kaynağını, olası piyasa etkisini ve izlenecek soruyu birlikte paylaşıyoruz. En çok hangi veriyi takip ediyorsunuz?

## Doğrulama

`python -m unittest discover -v` ile ağsız regresyon testleri çalışır. Push çalışmasında geçmişte yayımlanmış gerçek haberle oluşturulan yeni kart **impact-preview** çıktısındadır. Canlı X yayınını post kimliği, sentAt ve externalLink alanları doğrular. İlk X gönderisi önceki biçimdedir.
