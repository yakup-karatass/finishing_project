# Danışman Briefing’i: Bulanık Mantık Metrikleri, Komşu Özeti ve Mimari Kararı

**Amaç:** Güvenli, trafik farkındalıklı dağıtık yönlendirme için hangi ölçümlerin kullanılacağını, hangi verinin komşuyla paylaşılacağını, telemetri yükünün nasıl sınırlandırılacağını ve testlerden hangi mimari/teknoloji kararının çıktığını açıkça tanımlamak.

## 1. Sunulacak karar

### Önerilen başlangıç mimarisi

**Ana `architecture.md` mimarisi + M2 temel ölçümleri + iki Mamdani FIS + MAPPO karar katmanı.** Kod/prototip adlarıyla bu, `fuzzy_main + M2 + MAPPO` seçeneğidir. Rota keşfi geçerli ve döngüsüz next-hop adaylarını çıkarır. İki bulanık blok aday başına güvenlik riskini ve ağ uygunluğunu hesaplar. MAPPO, yerel gözlem ve aday özetleriyle next-hop; proje kapsamı uygunsa ayrıca kaynak/QoS eylemi seçer.

Bu seçim, testlerde MAPPO’nun her varyantta üstün çıkmasına dayanmıyor. Ana varyant proje mimarinize en yakın olanı; M2 ise düşük boyutlu komşu durumu kullanıp ek CPU/bellek/bayt telemetrisini karar girdisine taşımıyor. Son canlı testte ana mimarinin Fuzzy-only tabanına göre PDR’si neredeyse aynıydı (%96,31’e karşı %96,27), ortalama uygulama gecikmesi 27,91 ms’den 25,66 ms’ye indi. Üç tekrar ve birkaç yüz paket kesin üstünlük kanıtı değildir.

### Tek cümlelik mimari kararı

> Her düğüm kendi kuyruk ve forwarding durumunu yerel ölçer; yalnızca doğrudan komşularına ait güncel PRR/link kalite ve kuyruk özetini sınırlı boyutta beacon/ACK içinde paylaşır. Güven ve rapor tutarlılığı her düğümde kendi kanıtlarından hesaplanır, geçmiş telemetri topluca taşınmaz. İki Mamdani bloğu güvenlik riskini ve ağ uygunluğunu üretir; rota keşfi döngüsüz aday next-hop’ları verir; MAPPO bu aday ve yerel QoS gözlemiyle karar verir.

## 2. Ölçümlerin katmanlara ayrılması

Her metriği her komşudan almayacağız. Üç kategori kullanacağız: **düğümün kendi ölçümü**, **doğrudan komşudan alınan küçük özet**, **uçtan uca/deney değerlendirme değeri**. Aşağıdaki tabloda SRS’ye yönelik öneri ile bugünkü prototipin sınırı birlikte belirtilmiştir.

| Metrik | Nerede / kim ölçer? | Kararda ne işe yarar? | Komşuya gönderilir mi? | Prototipteki durumu |
|---|---|---|---|---|
| Beacon sıra numarası ve tazelik | Her düğüm beacon gönderir; komşu alım sırasını izler | Kayıp, eski kayıt ve komşu tablosu zaman aşımı | Evet; küçük başlık alanı | 500 ms beacon ve son görülme kontrolü var; JSON alanları kullanıldı |
| PRR / link teslim oranı | Her düğüm, kendi gönderdiği beacon ve aldığı ACK’lerden komşu yönündeki başarıyı hesaplar; gelen beacon sıra boşluğundan karşı yöndeki tahmin yapılır | Link güvenilirliği ve ETX türetimi | Ham paket geçmişi hayır; gerekiyorsa quantize edilmiş tek PRR özeti | ACK/beacon’lardan iki yönlü yaklaşık PRR hesaplandı; M2’de yerel komşu tablosu kullanıldı |
| RTT | Beacon gidişinden ACK dönüşüne gönderen düğüm yerel zaman damgasıyla ölçer | Gecikme/ETT bağlamı; link kalitesini PRR’den ayırmaya yardım eder | Her pakette gönderilmez; alıcı ölçümü yerel kalır, opsiyonel ortalama özet | Gerçek UDP timestamp farkından ölçüldü |
| Kuyruk uzunluğu / doluluk | Her düğüm kendi forwarding kuyruğunu ölçer | Tıkanıklık ve next-hop uygunluğu | Komşu seçimi için tek kuantalanmış EWMA/doluluk seviyesi paylaşılabilir | M2 bu özeti taşır; fakat mevcut Docker kodundaki `pending` değeri tam forwarding kuyruğu değildir, UDP send callback bekleyen sayıya dayalı bir proxy’dir |
| Geliş hızı λ ve servis hızı μ | Her düğüm yerelde, zaman penceresinde sayar | Kuyruğun artıp artmayacağını tahmin etme: λ > μ ise büyüme riski | Ham sayaç ve zaman serisi hayır; ancak gerekirse tek bir tahmini load class/queue EWMA | Ana mimaride önerilmiş; mevcut M2 deneyinde ayrı λ/μ kestirimi uygulanmadı |
| Kuyruk EWMA / tahmini kuyruk | Düğüm yerel örneklerinden günceller; komşu raporu geldikçe özetler | Kısa süreli tek örnek gürültüsünü azaltıp yükü öngörme | Yalnızca bir EWMA skoru/sınıfı; ham örnek geçmişi değil | Komşu raporundaki queue değeri EWMA ile yumuşatıldı |
| Beta Trust (α, β veya trust skoru) | Kararı veren her düğüm, kendi iletim/ACK zaman aşımı kanıtlarından günceller | Aday komşunun davranışına ait yerel güven değerlendirmesi | **Hayır.** Her düğümün kanıtı ve trust kanaati yereldir | ACK başarısı/zaman aşımı tabanlı Beta güncelleme var; saldırganlı ağda doğrulanmadı |
| Report consistency | Alıcı düğüm, komşunun beyan ettiği link özetini kendi gözlemiyle karşılaştırır | Yanlış/abartılmış link raporuna güveni azaltma | Ham kanıt geçmişi hayır; tercihen alıcı düğümde yerel saklanır | Basit fark puanı prototipte var; aşağıdaki protokol yönü düzeltmesi yapılmalı |
| Evidence confidence | Her düğüm, kendi topladığı gözlem sayısından hesaplar | Az kanıtlı yeni komşuya gereğinden fazla ceza/ödül vermemek | **Hayır.** Gözlem adedi ve güven seviyesi yerelde tutulur | Gözlem sayısından confidence üretildi |
| QoS urgency / sınıf | Paketin kaynağı belirler; her forwarding düğümü paketten okur | Acil pakete gecikme önceliği, normal pakete tasarruf | Paket başlığındaki küçük QoS sınıfı kadar | MAPPO prototipinde urgency girdi olarak kullanıldı; farklı QoS sınıfları geniş ölçekte test edilmedi |
| ETX / ETT | Her düğüm kendi PRR/RTT ölçümünden türetir | Yeniden iletim maliyeti ve tahmini aktarım süresi | Ham geçmiş yerine gerekirse tek quantize link maliyeti | Fuzzy ağ bloğunda PRR’den türetilmiş link kalitesi kullanıldı; PHY rate ölçülmedi |
| Rota ilerlemesi / hop sayısı | Route discovery/yerel rota tablosu; coğrafi varyantta koordinat | Hedefe yaklaştıran next-hop ve döngü kontrolü | RREQ/route mesajındaki sınırlı rota bilgisi; bütün tablo değil | AODV-benzeri discovery, reachable candidate ve loop/action mask var; `fuzzy_geo` koordinatları yapılandırılmış test girdisi |
| CBR, SINR, PHY rate, kanal airtime | Yalnız radyo sürücüsü veya kablosuz simülatör ölçebilir | Gerçek kanal kalitesi ve radyo kaynak maliyeti | Ölçüm/kalibrasyondan sonra küçük özet; her örnek değil | Docker bridge’de ölçülmedi; SRS’de mevcut ölçülmüş değer gibi sunulmamalı |
| PDR, Goodput, uçtan uca gecikme/jitter, kayıp | Kaynak/hedef veya eğitim sırasında merkezi critic/deney toplayıcısı | Politika ödülü, sistem değerlendirmesi ve SLO doğrulaması | Komşu beacon’ına eklenmez; ACK/telemetri ile gereken feedback | UDP ACK, delivered PDR ve gecikme ölçüldü; kablosuz goodput/jitter/airtime doğrulanmadı |
| CPU, bellek, toplam bayt sayaçları | Her düğüm ve deney toplayıcısı | Kaynak profili ve overhead kıyası | Rota kararına doğrudan gerekmiyorsa komşuya gönderilmez | M3–M5 deney metriği; M3/M4’te CPU/bellek, M5’te sayaçlar ek telemetri yükü olarak ölçüldü |

## 3. İki gerçek Mamdani bulanık bloğunun girdileri

### A. Security Fuzzy → Security Risk Score

Bu blok aday komşu `n` için aşağıdaki yerel değerlendirmeleri kullanır:

1. **Trust(n):** Bu düğümün `n` için gördüğü iletim/ACK başarı ve zaman aşımı geçmişinden türetilen Beta güven ortalaması.
2. **Consistency(n):** `n`’nin link kalite beyanının bu düğümün bağımsız beacon/ACK ölçümleriyle tutarlılığı.
3. **Confidence(n):** Trust ve consistency kararlarının kaç gözleme dayandığı; yeni komşuda belirsizliği ifade eder.
4. **Link context(n):** Yerel PRR ve RTT’den türetilen, bağlantı bağlamı. Prototipte `0,7 × PRR + 0,3 × RTT kalite` biçiminde birleşik girdi kullanıldı.

Çıktı **Security Risk Score [0,1]** olur. Sonraki kontrollü Docker saldırı matrisi risk skorunu F1/recall/FPR ile inceledi; risk tek başına saldırı kanıtı değildir ve çalışan seçim yolunda sert next-hop bloklama yoktur. Sonuçlar [saldırı karar raporundadır](saldiri_matrisi_srs_mimari_karari.md).

### B. Network Fuzzy → Network Suitability Score

1. **Link quality:** PRR’den türetilen bağlantı kalitesi/ETX kalite karşılığı.
2. **Queue:** aday komşunun kısa ve taze queue EWMA/doluluk özeti.
3. **Progress:** aday next-hop’ın hedefe yönlü ilerlemesi; rota tablosu/hop sayısından. Coğrafi varyantta koordinattan türetildi, ancak o koordinatlar simülasyonda yapılandırılmıştı.

Çıktı **Network Suitability Score [0,1]** olur. Sonraki-hop adayları önce route discovery, erişilebilirlik, freshness, döngü ve hop sınırından geçirilir. Bulanık skor sadece geçerli adayları sıralar; geçersiz/ölü komşu fuzzy skoruyla seçilemez.

### MAPPO’ya giden gözlem ve eylem

Test edilen MAPPO aktörü, her aday için PRR, RTT, kuyruk, Fuzzy risk, Fuzzy suitability ve progress özetini; ayrıca yerel kuyruk, QoS urgency, düğüm/hedef ilerlemesi ve aday sayısını görür. Eylem `(aday next-hop, kaynak seviyesi)` çiftidir. Eğitimde parametreleri paylaşılmış yerel aktör ve merkezi critic kullanıldı; canlı düğümde merkezi critic yoktur. PDR ve gecikme reward/evaluation ölçüleridir, komşu beacon’ında bütün halinde yayınlanacak veri değildir.

## 4. Overhead olmaması yerine overhead’ı sınırlama

Kablosuz iletişimde **sıfır overhead** gerçekçi değildir: komşuluk, route discovery, ACK ve güven güncellemesi için kontrol datagramları gerekir. Danışmana “overhead yok” değil, “komşu başına sınırlı, taze ve yalnızca karar için gereken özet; geçmiş/ham veri paylaşılmıyor ve kontrol maliyeti ölçülüyor” denmelidir.

### Önerilen tek-hop bilgi alışverişi

| Mesaj / alan | Gönderen | Karar için işlevi | SRS kuralı |
|---|---|---|---|
| HELLO: sürüm/tür, node ID, sequence, gönderim zamanı | Her düğüm → doğrudan komşuları | Komşu varlığı, tazelik, RTT eşleştirme, kayıp hesabı | Mevcut beacon’a ekle; ayrı telemetry paketi üretme |
| HELLO: quantize edilmiş link quality/PRR beyanı | Her düğüm → doğrudan komşuları | Alıcının beyanı kendi link gözlemiyle tutarlı mı? | Sadece tek pencere/EWMA özeti; packet-level geçmiş gönderme |
| HELLO_ACK: ACK sequence, ACK zamanı, gerekiyorsa alıcının ölçtüğü tek PRR özeti | Komşu → beacon göndereni | RTT ve iki yönlü link kalitesi tahmini | RTT’yi gönderen kendi saatinden hesaplar; tam timestamp geçmişi yollanmaz |
| HELLO_ACK veya mevcut veri/control mesajına piggyback edilmiş queue EWMA sınıfı | Komşu → doğrudan komşu | Next-hop tıkanıklık tahmini | Değer değişmedikçe tekrar yollamama; eski değeri TTL sonunda geçersiz sayma |
| RREQ/RREP veya route bilgisi | Rota keşfi katılımcıları | Hedefe ulaşan adayları ve hop/loop bilgisini kurma | Sadece geçerli rota/sequence/path özeti; komşunun tüm tablosunu istememe |
| Uçtan uca ACK / veri ACK | Hedeften kaynak yönüne rota boyunca | Delivery kanıtı, PDR/trust güncellemesi | Mevcut ACK’ye piggyback; yeni trust-history mesajı üretmeme |

**Komşuya gönderilmemesi gerekenler:** trust α/β ve tüm trust geçmişi; packet-level ACK kayıtları; tüm queue time-series’i; CPU/bellek ölçüm geçmişi; kümülatif sayaçların her beacon’da tekrarı; bütün komşuluk/rota tablosu. Bunlar yerel karar veya deney analizi için saklanır.

**Tazelik ve sınır:** prototip HELLO’yu her 500 ms’de yollar ve 1.500 ms’den eski komşu raporunu geçersiz sayar. Bu, başlangıç test ayarıdır; yoğunluk/hareket altında 500 ms ile 1 s gibi aralıklar karşılaştırılmalı. Her komşu girdisi için sabit bir üst boyut, TTL ve maksimum komşu sayısı SRS gereksinimi yapılmalı. Kuantalanmış TLV/ikili alan önerisi henüz ölçülmedi; ölçülen kod JSON UDP kontrol yükü kullandı.

## 5. Testlerden çıkan metrik paketi kararı

İlk fuzzy-only Docker matrisi üç mimari × M2–M5 × üç tekrar, toplam 36 koşuydu. Ana `fuzzy_main + M2` için:

| Ölçüm | Gözlenen sonuç | Yorum |
|---|---:|---|
| Pooled ACK/PDR | %96,63 | Küçük, sabit beş düğüm topolojisinde gözlenen teslimat |
| Ortalama uçtan uca gecikme | 3,217 ms | Uygulama UDP gecikmesi; radyo gecikmesi değil |
| Kontrol UDP yükü | 121.755 B/koşu | IP/UDP başlığı hariç; 20 sn canlı matris koşusu |
| Serileştirilmiş yerel durum | 6.005 B toplam | Beş sanal düğümün state snapshot toplamı; canlı cihaz RAM’i ile aynı şey değil |

Ana mimaride M2’den M4’e geçiş PDR’yi artırmadı (%96,63 → %96,59); kontrol yükü 121.755 B’den 156.728 B’ye (yaklaşık **%28,7**), ölçülen toplam state 6.005 B’den 7.303 B’ye (yaklaşık **%21,6**) çıktı. M5’te kontrol yükü 167.045 B oldu ve PDR %92,37’ye geriledi. Bu kontrollü testte M3–M5 ek alanlarının FIS kararını iyileştirdiği gösterilmedi. Dolayısıyla ilk karar girdisi için **M2**, ek telemetri alanlarını yalnızca yerel deney kaydı olarak tutma yaklaşımı seçildi.

Son 1.024 güncellemeli MAPPO Docker testinde (3 tekrar/mimari) ana mimari PDR %96,27 ve ortalama gecikme 25,66 ms; fuzzy-only eşleniği %96,31 ve 27,91 ms idi. Kompakt varyant MAPPO ile %92,42’ye gerilerken coğrafi varyant %94,23’e çıktı. Bu değişken sonuçlar ana mimariye sadık kalma kararını destekliyor; tek bir mimarinin her metrikte üstün olduğunu göstermiyor. Üç tekrar istatistiksel kesinlik için yetersiz.

## 6. Hangi metrik nerede duracak? — SRS karar tablosu

| SRS katmanı | İlk sürümde seçilecek alanlar | Yayımlanma / saklanma yeri |
|---|---|---|
| Yerel ölçüm | Kendi queue occupancy, λ/μ penceresi, urgency/QoS sınıfı, CPU/RAM (tanılama) | Düğüm içinde; ham seri dışarı taşınmaz |
| Komşu tablosu | ID, son görülme/seq, PRR EWMA, RTT EWMA, queue EWMA sınıfı, yerel Beta trust, consistency sonucu, evidence confidence | Bir-hop komşu kaydı; taze kayıt tutulur, TTL ile silinir |
| HELLO/ACK payload | ID/sequence/timestamp + tek link özeti + küçük queue sınıfı | Doğrudan komşuya; sabit maksimum boy; değişmedikçe sık tekrar yok |
| Security FIS | Trust, consistency, confidence, PRR/RTT link context | Aday başına yerel hesap; komşuya fuzzy ara değer/kanıt geçmişi yollanmaz |
| Network FIS | PRR/ETX kalite, komşu queue EWMA, route progress | Aday başına yerel hesap; CBR ancak radyo ölçümü sağlanınca |
| Rota keşfi | Geçerli next-hop listesi, hop/sequence/path, loop/freshness | Yalnız RREQ/RREP/route control mesajında gereken bölüm |
| MAPPO yerel actor | Yerel yük/QoS + geçerli adayların PRR/RTT/queue/Fuzzy risk/suitability/progress girdileri | Her düğümde decentralized inference |
| RL reward/evaluation | Teslimat/PDR, gecikme/jitter, kayıp, güvenlik hedefi, airtime/enerji ve kontrol yükü bedeli | Eğitim/simülasyon toplayıcısında; gerçek enerji/airtime ölçülene kadar reward proxy olarak etiketlenir |
| Deney kayıtları | Tam event, CPU/RAM snapshot, byte sayaçları ve ayrıntılı debug | JSONL/CSV dosyası; bunlar telsiz mesajı değildir |

## 7. Teknoloji kararı ve neyin gerçekten test edildiği

| İş | Hocaya sunulacak teknoloji kararı | Kanıt / sınır |
|---|---|---|
| Dağıtık düğüm, UDP ve bulanık FIS | **C++20 hedef çalışma zamanı** | Aynı beş düğümlü Mamdani akışında ort. RSS 11,31 MiB, CPU 0,929 s/20 s koşu; üç tekrar. C++ MAPPO entegre edilmedi. |
| MAPPO/RL eğitim ve deney analizi | **Python/PyTorch hedef adayı** | Bu projedeki MAPPO eğitimi saf JavaScript ile yapıldı; PyTorch sonucu yok. Python seçimi araç ekosistemine dayalı SRS kararıdır, bu çalışmada ölçülmüş üstünlük değildir. |
| FIS/algoritma prototipi ve mevcut RL PoC | Node.js 24 / JavaScript | Üç Fuzzy varyantı ve 1.024 PPO güncellemeli model eğitimi/actor prototipi burada geliştirildi; bu, C++/Python entegrasyon testi değildir. |
| Sanal düğüm ve ağ testi | Docker Compose, beş Linux UDP süreci, PowerShell deney betiği | Gerçek UDP socket ve Linux ağ yığını; kablosuz PHY/MAC/CBR/SINR değil. |
| Telsiz kontrol mesajı | UDP üzerinde sürümlü, kompakt ikili TLV/alan şeması **tasarım hedefi** | Deneyde JSON UDP kullanıldı. JSON kontrol paketi olarak önerilmiyor; ikili şema henüz ölçülmedi. |
| Deney verisi | JSON Lines + CSV | Ham log ve analiz için kullanıldı; ağ paket biçimi değildir. |

Bu nedenle SRS teknoloji kararı “C++20 düğüm/FIS + Python/PyTorch eğitim ve analiz + UDP kompakt ikili mesaj şeması + Docker/sonraki ns-3” olabilir. C++20–Python MAPPO dağıtımı ayrıca prototiplenmelidir; şimdiki ölçümler bu birlikteliğin performansını doğrulamıyor.

## 8. Hocaya özellikle açıklanması gereken prototip sınırları

1. “Overhead yok” denmemeli; her beacon, route request/reply ve ACK overhead üretir. Hedef, bunu **küçük, sınırlı, yerel ve piggyback edilen özetle** kontrol altında tutmak ve byte/komşu/ikincil performans başına ölçmektir.
2. Mevcut test UDP uygulama yükü JSON’dur; rapordaki control byte değerleri IP/UDP başlıklarını içermez. Hedef ikili şema SRS’de belirtilebilir ama “test edildi ve daha düşük overhead verdi” denemez.
3. Mevcut Docker `queue` alanı gerçek radyo MAC kuyruğu veya tam bounded forwarding queue değildir. İlk simülasyonla aynı varsayım değildir; hedef düğüm kodunda gerçek kuyruk derinliği, düşen paket ve λ/μ ölçülmelidir.
4. Prototipte beacon alanındaki `linkReport` üzerinden tutarlılık hesaplanıyor ve sonuç ACK raporuna konuyor. Bu sonucu karşı tarafa geri gönderip raporlayan komşu anahtarı altında kullanma akışı yön/kimlik bakımından gözden geçirilmeli. SRS uygulamasında her alıcı, komşunun beyanını kendi komşu kaydında doğrulamalı; consistency sonucu doğru komşu kimliğine bağlanmalı ve saldırgan düğüm testleri eklenmelidir.
5. Docker’da fiziksel kablosuz kanal, hareket, gerçek saldırgan, Watchdog overhearing, CBR/SINR/PHY, enerji tüketimi ölçülmedi. Coğrafi koordinatlar yapılandırılmıştır.
6. MAPPO uzun eğitiminden sonra aksiyon seviyeleri çeşitlendi, ancak canlı sonuç mimariye göre karışık. Eğitim reward’ındaki enerji maliyeti joule değil. Daha çok tekrar, offered-load/QoS senaryoları, ns-3 veya fiziksel Wi-Fi ve uygun ödül kalibrasyonu gerekir.

## 9. Danışmana 1 dakikalık sözlü özet

“Ana `architecture.md` yapısını seçiyoruz: her düğüm önce doğrudan ölçüm yapıyor, yalnızca komşu kararında gerekli küçük PRR/link ve queue EWMA özetini beacon/ACK içinde paylaşıyor; tüm telemetri geçmişini ve trust kanıtlarını istemiyor. Security Mamdani trust, report consistency, confidence ve link context’ten riski; Network Mamdani PRR/ETX, kuyruk özeti ve hedef ilerlemesinden uygunluğu çıkarıyor. Route discovery geçerli ve döngüsüz adayları veriyor; MAPPO yerel aday gözlemiyle seçim yapıyor. M2 başlangıç metriğini seçtik: PRR/RTT ve kuyruk özeti. 36 koşulu fuzzy-only karşılaştırmada ana M2 PDR’si %96,63 ve kontrol yükü 121.755 bayt/20 saniyeydi; daha fazla M3–M5 telemetrisi PDR’yi artırmadan kontrol yükünü yükseltti. C++20’yi düğüm/FIS, Python/PyTorch’u ileride RL eğitimi için öneriyoruz; MAPPO prototipinin kendisi şimdilik JavaScript’te eğitildi. Docker UDP sonuçları uygulama düzeyi prototiptir, radyo/enerji/saldırı doğrulaması değildir.”

## 10. Kaynak raporlar ve veri

- Ana mimari: `architecture.md`.
- M2–M5 ve üç Fuzzy varyantının ilk matrisi: `reports/turkce_karar_raporu.md`, `data/fuzzy_architecture_summary.csv`.
- Dil/teknoloji ölçümü: `reports/dil_teknoloji_karsilastirma_raporu.md`, `data/language_summary.csv`.
- MAPPO eğitim ve üç varyant Docker sonuçları: `reports/mappo_fuzzy_tam_sistem_raporu.md`, `results/mappo_evaluation.json`, `data/mappo_live_summary.csv`.

## 11. Saldırı dayanıklılığı testleri

Üç çift-Mamdani mimari ve iki politika, altı saldırı ile temiz taban koşulunda karşılaştırılmıştır. 126 koşunun PDR/gecikme/overhead ve FIS risk tanı sonuçları, teknoloji kararı ve sınırlamalar [danışman raporunda](saldiri_matrisi_srs_mimari_karari.md) verilir. Bu saldırı testi Node.js 24 ve Docker UDP ile uygulama düzeyinde yapılmıştır; gerçek kablosuz saldırı başarısı değildir.
