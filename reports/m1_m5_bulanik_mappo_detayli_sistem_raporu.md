# MANET Güvenli Yönlendirme Sistemi: M1-M5, Fuzzy ve MAPPO Detaylı Raporu

**Tarih:** 4 Kasım 2026  
**Amaç:** Ana mimarideki her katmanı, M1-M5 metrik paketlerini, düğümler arası mesaj akışını, bulanık çıkarım ve MAPPO kararlarını, deney sonuçlarını ve teknoloji tercihlerini tek yerde açıklamak.

## 1. Yönetici özeti

### Önerilen ilk sistem

Başlangıç için önerimiz **ana `architecture.md` akışı + M2 + iki Mamdani bulanık bloğu + MAPPO**’dur. Kod adlarıyla bu `fuzzy_main + M2 + MAPPO` biçimindedir. Ana mimari proje gereksinimlerine en yakın tasarımdır; M2 ise ilk deneylerde kontrol yükünü artıran ek CPU, bellek, link kararlılığı ve sayaç alanlarını gerektirmeden bağlantı ve kuyruk durumuyla karar vermeyi sağlar.

M2’nin önerilmesi her metriğin eksiksiz ölçüldüğü veya MAPPO’nun her koşulda daha iyi olduğu anlamına gelmez. İlk 36 koşuluk Fuzzy matrisi M2, M3, M4 ve M5’i karşılaştırdı; **bu Fuzzy matrisi M1’i içermedi**. M1 bu raporda en yalın mesaj paketi olarak tanımlanır; M1 için Mamdani’li karşılaştırmalı başarı sonucu verilmez. Son MAPPO + Fuzzy Docker testinde ana varyant PDR’de Fuzzy-only tabanına çok yakın kaldı ve ölçülen uygulama gecikmesi düştü; kompakt ve coğrafi varyantların sonuçları farklı yönlerde değişti. Bu sonuçlar MAPPO’nun genel üstünlüğünü ispatlamaz.

### Teknoloji kararı

- **Düğüm ajanı, UDP soketleri, komşu tablosu, rota keşfi ve Mamdani FIS:** C++20 hedef çalışma zamanı. Üç dilin küçük karşılaştırmasında en düşük ortalama RSS ve CPU C++’ta ölçüldü.
- **MAPPO eğitimi ve çevrimdışı analiz:** Python/PyTorch hedef tercihi. Bu çalışma kapsamında PyTorch eğitimi ölçülmedi; RL prototipi JavaScript ile eğitildi. Dolayısıyla Python/PyTorch tercihi eğitim performansı sonucu değil, SRS tasarım kararıdır.
- **Taşıma:** UDP. Düğüm mesajı için sürümlü, kompakt ikili alan/TLV şeması hedeflenmeli; ölçümlerde kullanılan JSON veya ASCII mesajları nihai telsiz protokolü sayılmamalı.
- **Deney günlüğü:** JSON Lines (JSONL), özet tablolar CSV. Bunlar kontrol mesajı biçimi değildir.
- **Sanal ağ:** Docker Compose beş Linux UDP sürecini ve uygulama katmanını test eder. Kablosuz PHY/MAC için ns-3 veya fiziksel Wi-Fi gerekir.

## 2. Sistemin amacı ve uçtan uca akış

Her düğüm sadece doğrudan komşularından aldığı kısa ve taze özetleri kullanarak hedefe giden next-hop kararına katılır. Her düğümün tüm telemetrisini merkezde veya bütün diğer düğümlerde toplamak hedeflenmez. Trust geçmişi, ham kuyruk dizisi ve CPU/bellek günlükleri yerelde ya da deney kayıtçısında kalır. Komşuya yalnızca karar vermeye yarayan sınırlı durum özeti verilir.

### Karar akışı

1. **Yerel ölçüm:** Düğüm beacon/ACK sonuçlarından komşu PRR ve RTT’yi, kendi süreç/kuyruk ölçümünden yerel yükü günceller.
2. **Komşu tablosu:** Her doğrudan komşu için son görülme zamanı/sequence, PRR/RTT özeti, queue EWMA, yerel Beta trust ve gözlem güveni tutulur.
3. **Tahmin:** Kısa bir queue EWMA, tek örneğin gürültüsünü yumuşatır. İleri sürümde λ/μ ile kuyruğun artıp artmadığı tahmin edilebilir.
4. **Security Mamdani:** Trust, rapor tutarlılığı, kanıt güveni ve bağlantı bağlamından aday komşu için risk skoru çıkar.
5. **Network Mamdani:** PRR/ETX kalite, queue EWMA ve hedefe ilerlemeden ağ uygunluğu çıkar.
6. **Rota keşfi:** AODV benzeri RREQ/RREP/route akışı hedefe ulaşabilir aday next-hop listesini oluşturur. Eski, döngü yaratan veya hedefe erişmeyen adaylar elenir.
7. **MAPPO:** Yerel aktör, geçerli adayların gözlem vektörlerini alır; bir next-hop ve kaynak/QoS eylemi seçer. Eğitimde merkezi critic bulunur, fakat canlı düğümlerde yalnızca yerel aktör karar verir.
8. **İletim ve feedback:** Düğüm seçilen next-hop’a paket gönderir. Uçtan uca ACK, gecikme ve kayıp ölçümleri rota/trust güncellemesi ve MAPPO reward/evaluation için geri döner.

Bu deneysel yazılım tüm fikirleri aynı doğruluk seviyesinde uygulamaz: Fuzzy/rota adayı ve Docker UDP çalışması yapılmıştır; radio PHY, gerçek enerji ve gerçek saldırgan testi yapılmamıştır. MAPPO kodu simülatörde eğitilmiş ve Docker UDP düğümünde eylem seçmiştir; bu, fiziksel kablosuz MARL doğrulaması değildir.

## 3. M1-M5 nedir?

M1-M5, komşu raporuna/beacon ACK içeriğine eklenen metrik gruplarını kademeli olarak artırır. Bir paketin “M5” olması, her verinin Fuzzy kuralında kullanıldığı anlamına gelmez. Bazı alanlar yalnızca kontrol mesajına ve düğüm durumuna maliyet getirir.

| Paket | Metrik içeriği | Aday next-hop kararına etkisi | İletişim / durum maliyeti | Bu çalışmadaki test durumu |
|---|---|---|---|---|
| **M1 - En yalın komşu kaydı** | Temel kimlik (`id`) ve sequence/zaman alanı. Link PRR/RTT yine her düğümde alınan hello/ACK’lerden yerel ölçülebilir; ancak komşunun queue özeti gönderilmez. | Komşuluk, tazelik ve ölçülen bağlantı ile rota kurulabilir. Queue girdisi olmadığından tam trafik-duyarlı Network FIS için eksiktir; bilinmeyen queue’yu 0 varsaymak tıkanıklığı yok sayabilir. | En az ilan edilen alan; receiver tarafında queue ve queue EWMA alanı yok. | Kodda M1 paket seçeneği vardır ve geçmişte non-Fuzzy baseline kayıtları bulunur. **36 koşuluk Mamdani Fuzzy matrisi M1’i test etmedi; M1 Fuzzy başarısı için sonuç tablosu yoktur.** |
| **M2 - Bağlantı + kuyruk** | M1 + tek queue/doluluk özeti. Yerel komşu tablosunda PRR/RTT beacon-ACK akışından ayrıca tutulur. | Önerilen ilk Fuzzy paketi. Network FIS için link quality + queue EWMA + progress; Security FIS için yerel güven girdileri. | M1’den bir queue alanı kadar fazla. Komşunun tam kuyruk geçmişi değil, tek değer/EWMA paylaşılır. | 36 koşuluk Fuzzy matrisi ve C++/Python/Node.js M2 dil karşılaştırması bu grupta yapıldı. MAPPO+Fuzzy değerlendirme ve Docker testleri de M2 tabanında yürütüldü. |
| **M3 - Düğüm kaynak telemetrisi** | M2 + CPU ve bellek doluluk oranı. | Yoğunluk/hesaplama kapasitesi bağlamı verebilir; ancak mevcut iki Mamdani kural bloğu bu alanları karar girdisi yapmadı. | Komşuya CPU ve bellek alanlarını da taşır; ölçüm/serileştirme ve durum boyutu artar. | Fuzzy matrisinde denendi. Ana varyant M2’ye göre PDR artışı göstermedi; bu deney bu alanların FIS katkısını kanıtlamadı. |
| **M4 - Bağlantı kararlılığı** | M3 + beacon sequence gap’lerinden PRR/stability özeti. Koddaki hello ACK `link` alanı `prr` ve `stability` içerir. | Link dalgalanmasını kısa PRR ortalamasına ek bağlam olarak kullanabilir. | M3’e link quality/stability raporu eklenir; daha fazla kontrol ve state yükü. | Fuzzy matrisinde denendi. Ana varyantta M2’ye kıyasla PDR %96,63’ten %96,59’a değişti, kontrol yükü yaklaşık %28,7 arttı; belirgin PDR katkısı görülmedi. |
| **M5 - Kümülatif bayt sayaçları** | M4 + düğümün data `txBytes` ve `rxBytes` sayaçları. | Trafik hacmi sinyali sağlayabilir; mevcut FIS kararında kullanılmadı ve sayaçların artışı tek başına gelecekteki yük tahmini değildir. | Kontrol mesajında kümülatif sayaç alanları ve daha büyük komşu durumu. | Fuzzy matrisinde denendi. Ana M5 PDR’si M2’den düşük çıktı (%92,37); kontrol yükü arttı. Bu örnek daha çok metrik = daha iyi karar olmadığını gösterir. |

### Önemli uygulama ayrıntısı: paket adları gerçek tel mesajının tamamı değildir

Test düğümündeki `bundle()` fonksiyonu M1-M5’in değişen metrik alanlarını tanımlar. Ayrıca kodun mevcut halinde tüm varyantlarda hello/ACK mesajı içinde bazı sabit alanlar da vardır: node ID, sequence, timestamp; ACK raporunda koordinat, consistency ve observed PRR. Dolayısıyla `M1` ifadesi “UDP mesajında yalnızca iki byte var” demek değildir. M1-M5 isimleri, kodun metrik bundle farklarını tarif eder; JSON anahtarları ve ortak route/ACK alanları nedeniyle gerçek mesaj boyutları ayrıca ölçülmelidir.

## 4. Her düğüm kendi neyi ölçer?

### 4.1 Bağlantı kalitesi

- **PRR:** Belirli pencere içinde alınan beacon/ACK sayısının gönderim/sequence beklentisine oranı. Uygulama ham paket geçmişini tutmak yerine pencere/EWMA değerini saklamalıdır.
- **RTT:** Beacon gönderim zamanından ACK gelişine kadar geçen süre; gönderen düğümün kendi monotonic saatiyle hesaplanır.
- **ETX:** PRR’den türetilebilir: başarılı aktarım olasılığı düştükçe beklenen tekrar sayısı artar. ETT için gerçek PHY rate/çerçeve boyutu bilgisi gerekir; Docker’da PHY rate yoktur.
- **Sequence-gap/stability:** Komşu beacon sıra numaraları arasındaki boşluklardan yaklaşık kayıp ve dalgalanma göstergesi. M4+ test alanı.

Bu alanlar doğrudan link komşusuna ilişkin yerel ölçümlerdir; bütün düğüm ağı için merkezden toplanmaz.

### 4.2 Kuyruk ve trafik

- Her düğüm kendi forwarding queue doluluğunu bilir; queue raporunda ham paket listesi gönderilmez.
- Queue EWMA, son kısa pencereyi tek skora indirir. M2’de komşuya verilecek minimum trafik özeti budur.
- λ, saniye başına gelen paket; μ, saniye başına servis edilen/gönderilen paket hızıdır. İkisinin ham zaman serisi gönderilmez. Gerekirse düğüm yalnızca normalize edilmiş congestion class veya queue EWMA ilan eder.
- QoS urgency/sınıfı paketle birlikte ilerler; komşunun tüm uygulama trafiği açıklanmaz.

**Prototip kısıtı:** Docker testindeki `queue` alanı `counters.pending` değerinden türetilen sınırlı bir proxy’dir; gerçek radio MAC kuyruğu değildir ve gerçek bounded forwarding queue derinliği olarak yorumlanmamalıdır. SRS implementasyonunda gerçek queue push/pop, drop ve λ/μ sayaçları eklenmelidir.

### 4.3 Güven ve kanıt

- **Beta Trust:** Düğüm, kendi neighbor `n` için ACK başarısı/zaman aşımından α/β sayaçlarını günceller. Trust geçmişi yereldir; komşuya gönderilmez.
- **Report consistency:** Düğüm `n`’nin ilan ettiği link özetini kendi gözlemiyle karşılaştırıp tutarlılık değeri üretir. Ham gözlem geçmişi yerel kalır.
- **Evidence confidence:** Kararın kaç gözleme dayandığını ifade eden sayı; az gözlemli yeni komşu otomatik “saldırgan” sayılmamalıdır.

Prototipte consistency hesabının çıktısını ACK ile geri yollayıp raporlayan komşu altında kullanma yönü/kimliği gözden geçirilmelidir. SRS uygulamasında alıcı düğüm, beyanı kendi neighbor kaydında doğrulamalı ve consistency sonucunu doğru rapor sahibiyle eşlemelidir. Gerçek blackhole/greyhole saldırısı bu Docker denemesinde yoktur; saldırı tespit başarısı iddia edilmemelidir.

## 5. Komşudan hangi bilgileri alacağız?

### Gönderilecek minimum komşu özeti

1. **Node ID:** Kaynağı ve ilgili komşu kaydını eşlemek.
2. **Sequence ve/veya timestamp:** Tazelik ve kayıp hesabı.
3. **Tek link özeti:** quantize edilmiş PRR veya bu değerden türetilen link quality; gerekiyorsa M4’te stability.
4. **Queue EWMA / küçük congestion seviyesi:** Next-hop’ın kısa dönem yükünü göstermek.
5. **Gerekli olduğunda QoS sınıfı:** Paket başlığında taşınır; her komşu beacon’ında bütün akış bilgisi olarak ilan edilmez.

RTT, alanı gönderen düğüm tarafından kendi beacon timestamp/ACK eşleştirmesinden ölçülebilir; karşı komşudan sürekli timestamp geçmişi istemek gerekmez. Rota keşfi mesajları geçerli hedef/hop/path bilgisi taşır; komşunun tüm routing table’ı istenmez.

### Gönderilmeyecek bilgiler

- Trust’in tüm α/β güncelleme geçmişi veya komşu hakkındaki güven kanaati.
- Her paket için queue/ACK örnekleri veya tam trafik zaman serisi.
- CPU/bellek geçmişi ve cgroup ölçüm logları (M3/M4 gözlem alanı dışında karar gerektirmiyorsa yalnız yerel tanılama).
- Tam route table ve tüm ağ topolojisi.
- Her beacon’da kümülatif byte sayaçlarının sınırsız tekrarı.
- Merkezi critic’in global eğitim durumu.

### Overhead nasıl sınırlandırılır?

Sıfır overhead mümkün değildir: neighbor discovery, route request/reply ve ACK kontrol mesajları gereklidir. SRS gereksinimi “overhead yok” değil, **ölçülen ve üst sınırı tanımlanmış düşük overhead** olmalıdır.

- Metrik özetini yeni bir kontrol paketi oluşturmak yerine mevcut HELLO/ACK veya gerekli DATA/route mesajına piggyback edin.
- Yalnızca doğrudan komşularla paylaşın; çok-hop tüm durum yayını yapmayın.
- PRR ve queue’yu quantize edin; ham örnek dizisini taşımayın.
- Değer değişmemişse her beacon’da tüm alanları tekrarlamama veya delta/update eşiği kullanma seçeneğini değerlendirin.
- Her komşu girdisine TTL, freshness ve sabit üst boyut koyun. Prototip hello aralığı 500 ms, stale kayıt sınırı yaklaşık 1.500 ms idi; bunlar SRS’de hedef yük ve hareketlilikle yeniden ayarlanmalıdır.
- `controlBytes / deliveredPacket`, PDR, gecikme ve node başına neighbor-state bytes’i birlikte raporlayın.
- JSONL/CSV yalnız log; kontrol protokolü için sürümlü ikili TLV/sabit alan tasarımı önerilir. İkili mesaj boyutu henüz deneyle ölçülmedi.

## 6. İki Mamdani Fuzzy bloğu

Her iki blok da gerçek Fuzzy Inference System (FIS) olarak implement edilmiştir; yalnızca eşik tabanlı puan değildir. Girdiler üyelik kümelerine dönüştürülür; kurallar MIN ile etkinleştirilip sonuçlar MAX ile birleştirilir; centroid ile keskin skor elde edilir.

### 6.1 Security Fuzzy

**Girdiler:**

- Trust (yerel Beta güven ortalaması)
- Report consistency (komşu beyanı ile yerel gözlem uyumu)
- Evidence confidence (gözlem sayısına bağlı güven)
- Link context (PRR ve RTT kalite özeti)

**Çıktı:** Security Risk Score, normalde [0,1] aralığında. Yüksek skor adayın güvenlik riskini ifade eder. Az kanıt, tek başına saldırı kanıtı sayılmaz; orta/belirsiz değerlendirme ile temsil edilmelidir.

### 6.2 Network Fuzzy

**Girdiler:**

- Link quality (testte PRR’den türetilen ETX kalite karşılığı)
- Candidate queue EWMA/doluluğu
- Route progress (hedefe kalan rota/hop ilerlemesi; coğrafi varyant koordinat kullanır)

**Çıktı:** Network Suitability Score. İyi link, düşük queue ve hedefe ilerleme uygunluğu artırır; kötü link, yüksek queue veya ilerleme yokluğu azaltır.

**CBR/SINR/PHY sınırı:** `architecture.md` bu radyo ölçümlerini aday girdi olarak sayar. Docker bridge bunları ölçmedi. İlk M2 prototipte PRR/RTT ve queue kullanıldı; gerçek radyo ölçümü gelmeden CBR/SINR/PHY değerleri uydurulup Mamdani girdisi yapılmamalıdır.

## 7. MAPPO hangi bilgiyi kullanıyor?

Test edilen öğrenme prototipi parametreleri paylaşılmış yerel doğrusal aktör ve eğitimde merkezi critic kullanır. Yerel aktörün görebildiği gözlemler:

- kendi queue/yük durumu ve paketin urgency’si,
- geçerli next-hop adaylarının PRR, RTT, queue, Security Risk, Network Suitability ve progress özetleri,
- düğüm/hedef ilerlemesi ve geçerli aday sayısı.

Action mask, ulaşılabilir ve döngüsüz next-hop adaylarını korur. Eylem `(next-hop, kaynak seviyesi)` çiftidir. Eğitim simülatöründe reward teslim, gecikme, risk ve urgency’ye göre kaynak maliyeti bileşenleri kullanır. Kaynak maliyeti katsayısı ölçülmüş joule değildir. Canlı Docker’da resource share yalnızca uygulama gönderim scheduler gecikmesini etkiler; radyo airtime/power kontrolü değildir.

Canlı düğümlerde centralized critic yoktur; MAPPO eğitiminde kullanılan global state, her düğüme yayınlanan gerçek zamanlı bilgi olarak yorumlanmamalıdır. Actor modeli düğümde yerel kararı verir.

## 8. M1-M5 deney matrisi ve metrik sonuçları

### 8.1 Mamdani M2-M5 matrisi

Üç varyant × dört metrik paketi (M2-M5) × üç tekrar = 36 adet 20 saniyelik Docker koşusu. Her koşuda beş Linux UDP düğümü ve iki Mamdani FIS çalıştı. M1, bu fuzzy matrisine dahil değildir.

| Mimari | Paket | Pooled PDR | Ort. gecikme | Kontrol baytı/koşu | State baytı/toplam |
|---|---|---:|---:|---:|---:|
| Ana | M2 | %96,63 | 3,217 ms | 121.755 | 6.005 |
| Ana | M3 | %96,25 | 5,000 ms | 143.893 | 6.178 |
| Ana | M4 | %96,59 | 3,503 ms | 156.728 | 7.303 |
| Ana | M5 | %92,37 | 3,152 ms | 167.045 | 7.820 |
| Kompakt | M2 | %96,65 | 3,386 ms | 122.394 | 6.423 |
| Kompakt | M3 | %93,58 | 3,316 ms | 143.413 | 6.559 |
| Kompakt | M4 | %96,65 | 3,249 ms | 156.658 | 6.687 |
| Kompakt | M5 | %91,85 | 3,349 ms | 166.386 | 6.605 |
| Coğrafi | M2 | %93,87 | 3,518 ms | 120.485 | 6.579 |
| Coğrafi | M3 | %94,57 | 3,413 ms | 143.102 | 7.304 |
| Coğrafi | M4 | %98,85 | 3,396 ms | 155.569 | 7.400 |
| Coğrafi | M5 | %87,83 | 3,308 ms | 166.218 | 7.807 |

Bu değerler beş düğümlü UDP bridge’in uygulama ölçümleridir; PDR ACK/üretilen paket olarak, kontrol baytları IP/UDP başlıkları hariç sayılmıştır. Üç tekrar istatistiksel üstünlük için yeterli değildir.

### 8.2 M2-M5’ten çıkarılabilecek karar

- Ana M2’den M4’e PDR artmadı (%96,63 → %96,59); kontrol yükü yaklaşık %28,7, toplam serileştirilmiş state yaklaşık %21,6 yükseldi.
- Ana M3’te CPU/memory bilgisi eklenmesine rağmen PDR %96,25 oldu ve gecikme 5,0 ms ölçüldü. Bu testte bu alanların fuzzy kararına katkısı gösterilmedi.
- Ana M5’te kümülatif byte sayaçları eklenirken PDR %92,37’ye düştü ve kontrol yükü M2’den daha yüksek oldu. Bu, ek sayaçların faydasını kanıtlamadı.
- En yüksek ilk fuzzy PDR Coğrafi+M4’te %98,85 idi; fakat coordinates yapılandırılmış girdiydi, ana mimari için zorunlu değildi ve kontrol yükü 155.569 B/koşuydu.
- **İlk geliştirme metriği: M2.** M3-M5 alanları gerektiğinde yerel debug/deney kaydında tutulabilir; gerçek fuzzy kararına katkıları ayrıca gösterilmeden komşu paketine eklenmemeli.
- **M1:** Baseline/ablation olarak ayrıca fuzzy açık/kapalı varyantla test edilmelidir; M1 Fuzzy sonucu yokken M2’ye göre PDR farkı hakkında iddia yapılmamalı.

## 9. Teknoloji karşılaştırma deneyleri

### 9.1 C++, Python ve Node.js

Ana Fuzzy+M2 akışı her dilde Docker Compose içinde beş Linux UDP düğümünde 20 saniye × üç tekrar olarak çalıştırıldı; toplam dokuz koşu.

| Dil | ACK / PDR | Ort. gecikme | Ortalama RSS | CPU zamanı/20 sn koşu |
|---|---:|---:|---:|---:|
| C++20 | 264 / %96,35 | 3,543 ms | 11,31 MiB | 0,929 s |
| Node.js 24 | 259 / %90,56 | 2,112 ms | 61,59 MiB | 0,970 s |
| Python 3.12 | 255 / %98,46 | 7,310 ms | 15,78 MiB | 3,008 s |

Bu diller arası test şunu gösterir: C++’ın bellek ve CPU maliyeti bu küçük prototipte düşüktü; Node.js en düşük ortalama gecikmeyi verdi; Python’ın ham PDR’si en yüksekti fakat daha az paket üretti (259; C++ 274; Node.js 286), dolayısıyla offered-load eşit olmadığından PDR farkı dil üstünlüğü kanıtı değildir. Her dilde üç tekrar olduğu için hedef donanımda ve sabit trafik hızında daha fazla tekrar gerekir.

### 9.2 MAPPO eğitim ve model değerlendirme

İlk 64-update model kaynak seviyesini yüksek eyleme yığdı. Sorun yalnız eğitim miktarı değildi: simülatörde kaynak reward dengesi yüksek kaynağı gereğinden fazla ödüllendiriyordu. Reward değiştirildi (kaynak başına başarı bonusu azaltıldı, urgency’ye göre resource cost eklendi) ve üç ayrı 256-update seed doğrulandı. Son model mimari başına 1.024 PPO update, update başına 16 episode ve episode başına 16 paket kullandı: 262.144 simüle rota ve yaklaşık 660 bin karar geçişi/mimari.

Eğitimden ayrı simülasyon değerlendirmesi politika/mimari başına 2.000 episode ×20 paket = 40.000 paket kullandı:

| Mimari | Politika | PDR | Ort. teslim gecikmesi | Düşük / normal / yüksek kaynak eylemi |
|---|---|---:|---:|---:|
| Ana | Fuzzy-only | %59,95 | 209,62 ms | %0 / %100 / %0 |
| Ana | MAPPO+Fuzzy | %60,96 | 225,37 ms | %54,1 / %7,2 / %38,6 |
| Kompakt | Fuzzy-only | %59,78 | 208,75 ms | %0 / %100 / %0 |
| Kompakt | MAPPO+Fuzzy | %60,62 | 224,62 ms | %42,5 / %3,0 / %54,5 |
| Coğrafi | Fuzzy-only | %61,12 | 222,01 ms | %0 / %100 / %0 |
| Coğrafi | MAPPO+Fuzzy | %61,85 | 233,39 ms | %58,5 / %1,6 / %39,9 |

Stokastik simülatörde MAPPO üç varyantta da küçük PDR artışı verdi, ancak ortalama gecikmeyi yükseltti. Bu ortam fiziksel ağ trace replay’i değildir; PRR/loss saldırı olasılıkları konfigüre edilmiştir. Enerji maliyeti joule ölçümü değildir.

### 9.3 Beş düğümlü MAPPO Docker UDP testi

1.024-update actor her düğümde yerel olarak çalıştırıldı. Her mimari/politika için üç tekrar ×20 saniye, 5 pps hedefi; toplam MAPPO ve fuzzy-only koşuları. Sonuçlar:

| Mimari | Politika | Üretilen / ACK | PDR | Ort. gecikme | Seçilen kaynak eylemi |
|---|---|---:|---:|---:|---|
| Ana | Fuzzy-only | 271 / 261 | %96,31 | 27,91 ms | Normal %100 |
| Ana | MAPPO+Fuzzy | 268 / 258 | %96,27 | 25,66 ms | Düşük %11,0; normal %22,3; yüksek %66,7 |
| Kompakt | Fuzzy-only | 264 / 257 | %97,35 | 28,02 ms | Normal %100 |
| Kompakt | MAPPO+Fuzzy | 264 / 244 | %92,42 | 26,70 ms | Düşük %22,0; yüksek %78,0 |
| Coğrafi | Fuzzy-only | 276 / 252 | %91,30 | 28,05 ms | Normal %100 |
| Coğrafi | MAPPO+Fuzzy | 260 / 245 | %94,23 | 29,08 ms | Düşük %33,3; yüksek %66,7 |

Ana mimaride PDR aynı düzeyde, uygulama gecikmesi 2,25 ms düşük; kompakt mimaride PDR 4,93 yüzde puanı düşük; coğrafi mimaride PDR 2,93 puan yüksek ve gecikme 1,03 ms yüksek ölçüldü. 3 tekrar / birkaç yüz paket genellenebilir sonuç için azdır. Docker resource action gerçek airtime veya RF power kontrolü değil, uygulama scheduler gecikmesi proxy’sidir.

## 10. Nihai mimari ve teknoloji önerisi

### Mimari

1. **Referans:** Ana `architecture.md` + `fuzzy_main` + M2 + iki Mamdani FIS + MAPPO next-hop aktörü.
2. **Karşılaştırma:** `fuzzy_geo`, ancak gerçek/uygun koordinat kaynağı mevcutsa; coğrafi test konumları yapılandırılmıştı.
3. **Kompakt varyant:** ileride byte/state sınırı doğrulanacak ablation; mevcut ölçüm kompakt tasarımın daha az RAM/state kullandığını kesin göstermedi.
4. **Metrik genişletme:** önce M2; M3/M4/M5’i ancak karar kalitesine ölçülebilir katkı ve ek control byte maliyeti gösterilirse ekleyin.
5. **Fuzzy + RL bağı:** FIS risk/uygunluk çıktıları MAPPO yerel gözlemine girsin; MAPPO’nun karar alanı sadece güvenli route discovery action mask içindeki adaylarla sınırlı olsun.

### Teknoloji

| Katman | Öneri | Ölçülmüş/test edilmiş durum |
|---|---|---|
| Düğüm çalışma zamanı/FIS | C++20 | Fuzzy+M2 dil testinde RSS/CPU en düşük; C++/MAPPO entegrasyonu henüz yapılmadı |
| MAPPO eğitimi | Python + PyTorch | Önerilen hedef; bu çalışmada JavaScript MAPPO eğitildi, PyTorch karşılaştırması yok |
| Taşıma | UDP | Linux Docker düğümlerinde gerçek UDP socket kullanıldı |
| Mesaj şeması | Sürümlü, sınırlı ikili TLV/fixed fields | SRS önerisi; testte JSON/ASCII kullanıldı, TLV henüz ölçülmedi |
| Log/analiz | JSONL + CSV | Deney ham ölçümleri ve rapor tablolarında kullanıldı |
| Geliştirme testi | Docker Compose + PowerShell | Beş Linux UDP prosesiyle test edildi |
| Radyo değerlendirmesi | ns-3 ve/veya gerçek Wi-Fi donanımı | Sonraki doğrulama; Docker RF katmanı sağlamıyor |

## 11. Ölçülmesi gereken başarı ve overhead kriterleri

SRS’de bu sistem başarı kriterlerini tek PDR sayısına indirmeyin. Her varyantı aynı offered-load, topoloji, tekrar ve random seed planında ölçün:

- PDR = ACK alan paket / kaynakta üretilen paket.
- Goodput ve paket kaybı; gerçek PHY/Wi-Fi testinde airtime ve channel busy ile birlikte.
- Uçtan uca ortalama, p95 gecikme ve jitter; QoS urgency sınıfına göre ayrı.
- Kontrol yükü: control bytes/second, control packets/second, delivered packet başına control bytes.
- Node state memory: düğüm başına komşu girdisi ve gerçek process RSS; log snapshot boyutuyla karıştırılmamalı.
- Overhead doğrulaması: control byte artışı ile PDR/delay kazanımını birlikte kıyaslamak.
- Security: kontrollü blackhole/greyhole, benign lossy link ve yanlış rapor senaryosunda precision/recall/false-positive.
- RL: fuzzy-only ablation, sabit reward/shaping, eğitim/doğrulama/test seed ayrımı, kaynak eylem dağılımı, reward eğrisi ve policy stability.
- Resource/energy: gerçek güç/airtime ölçümü veya kalibre edilmiş simülatör; reward katsayısını fiziksel enerji gibi sunmamak.

Önceki deneylerde her hücrede üç tekrar vardı. Tez sonuçlarında en az 10-20 bağımsız tekrar, confidence interval ve aynı traffic offered-load kullanılmasını öneriyoruz. Bu, önceki küçük matrisleri geçersiz kılmaz; istatistiksel iddianın sınırını belirtir.

## 12. Yeniden üretim komutları

Depo kökünde Node.js 24, npm ve Linux Docker Engine çalışır olmalıdır:

```powershell
npm run train:mappo
npm run evaluate:mappo
npm run test:mappo:live -- -Architecture all -RunSeconds 20 -Repeats 3
npm run summarize:mappo:live
npm run summarize:fuzzy
npm run validate:fuzzy
```

Fuzzy M2-M5 tam matrisi:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-fuzzy-matrix.ps1 -RunSeconds 20 -Repeats 3 -MetricSets M2,M3,M4,M5
```

Üç dil karşılaştırması:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-language-matrix.ps1 -Language all -RunSeconds 20 -Repeats 3
npm run summarize:language
```

## 13. Bilinmesi gereken sınırlar ve önce yapılacak düzeltmeler

1. **Docker bridge RF simülatörü değildir.** CBR, SINR, PHY rate, radyo çakışması, gerçek mobility, passive watchdog, radio airtime veya enerji tüketimi yoktur.
2. **Saldırgan düğüm Docker testinde yoktur.** Eğitim simülatöründe konfigüre edilmiş kayıp kullanılması saha saldırı tespiti kanıtı değildir.
3. **M1 Fuzzy karşılaştırması yoktur.** M1 için sadece alan tanımı verilir; M2-M5 ile başarı farkı çıkarmak için yeni kontrollü ablation gerekir.
4. **Queue proxy’si gerçek bounded forwarding queue değildir.** Önce gerçek queue depth, drops, λ, μ ölçülmeli.
5. **Report consistency’nin node identity eşlemesi gözden geçirilmeli.** Alıcı, komşunun beyanını kendi neighbor kaydında doğrulamalı; consistency sonucu doğru node’a bağlanmalı.
6. **JSON UDP yükü optimize edilmiş RF protokolü değildir.** Sürüm, maksimum mesaj boyu, encoding, auth/replay protection TLV şemasıyla tasarlanıp hedefte karşılaştırılmalı.
7. **C++/Python MAPPO entegrasyonu gösterilmedi.** JavaScript aktörü C++ düğüme/Python eğitime aktarılmadan teknoloji kararı tüm zincir için tamamlanmış sayılmaz.
8. **Son MAPPO sonucu karışık ve tekrarı azdır.** Ana mimari referans olarak korunabilir, fakat RL genel üstünlüğü iddia edilmemeli.

## 14. Kaynak raporlar ve ölçüm dosyaları

- `architecture.md` - proje ana mimarisi.
- `reports/turkce_karar_raporu.md` - Mamdani Fuzzy M2-M5, üç varyant ve ilk 36 koşu.
- `reports/dil_teknoloji_karsilastirma_raporu.md` - C++/Python/Node.js ve SRS teknoloji önerisi.
- `reports/mappo_fuzzy_tam_sistem_raporu.md` - ilk MAPPO ve 1.024-update eğitim, simülasyon ve Docker sonuçları.
- `reports/danisman_briefing_metrikler_mimari.md` - hangi metriği kim ölçer/paylaşır.
- `data/fuzzy_architecture_summary.csv` - M2-M5 12 hücre özeti.
- `data/language_summary.csv` - diller arası özet.
- `results/mappo_evaluation.json` - 1.024-update simülasyon değerlendirmesi.
- `data/mappo_live_summary.csv` - son Docker MAPPO matrisi özeti.


## 15. Docker saldırı matrisi ve SRS kararı

Üç Mamdani varyantı Fuzzy-only ve eğitilmiş MAPPO politikasıyla Blackhole, Greyhole, Sinkhole, Wormhole, Flooding ve DDoS koşullarında test edildi. Aşağıdaki PDR, gecikme ve FIS risk özeti saldırı karar raporundaki 42 hücrelik tam tablolarla birlikte okunmalıdır. Bu 126 Docker UDP koşusu M2 metrik paketini sabit tuttu; fiziksel Wi-Fi/PHY güvenlik doğrulaması değildir. Risk eşiği 0,60 yalnızca tanı sınıflamasıdır, prototipte sert next-hop engeli yoktur.

| Mimari | Politika | Saldırı | PDR ort. | Mean delay ms | Kontrol B/s | Risk F1 / recall / FPR | Saldırı etkisi |
|---|---|---|---|---|---|---|---|
| A1 - Ana mimariye sadık | fuzzy_only | Blackhole | 52.0% | 28.5 | 5659 | 86.8% / 80.5% / 1.9% | 100.0% (Atılan pay) |
| A1 - Ana mimariye sadık | fuzzy_only | Greyhole | 78.1% | 28.5 | 5903 | 1.7% / 0.9% / 0.0% | 53.5% (Atılan pay) |
| A1 - Ana mimariye sadık | fuzzy_only | Sinkhole | 97.1% | 28.4 | 6110 | 0.0% / 0.0% / 0.0% | 43.5% (Next-hop seçimi) |
| A1 - Ana mimariye sadık | fuzzy_only | Wormhole | 98.6% | 18.7 | 6680 | 0.0% / 0.0% / 0.0% | 99.3% (Tünel kullanımı) |
| A1 - Ana mimariye sadık | fuzzy_only | Flooding | 98.1% | 27.7 | 12946 | 0.0% / 0.0% / 0.2% | 86.8% (Saldırı verisi teslimi) |
| A1 - Ana mimariye sadık | fuzzy_only | DDoS | 98.1% | 27.0 | 25588 | 0.0% / 0.0% / 0.0% | 86.9% (Saldırı verisi teslimi) |
| A1 - Ana mimariye sadık | mappo | Blackhole | 28.6% | 39.2 | 5345 | 85.2% / 74.4% / 0.0% | 100.0% (Atılan pay) |
| A1 - Ana mimariye sadık | mappo | Greyhole | 71.4% | 34.5 | 5803 | 7.1% / 4.0% / 2.7% | 49.8% (Atılan pay) |
| A1 - Ana mimariye sadık | mappo | Sinkhole | 96.7% | 33.4 | 6099 | 0.0% / 0.0% / 0.0% | 15.2% (Next-hop seçimi) |
| A1 - Ana mimariye sadık | mappo | Wormhole | 92.2% | 25.1 | 6670 | 6.2% / 3.8% / 19.5% | 79.2% (Tünel kullanımı) |
| A1 - Ana mimariye sadık | mappo | Flooding | 97.2% | 32.9 | 12789 | 0.0% / 0.0% / 0.8% | 83.8% (Saldırı verisi teslimi) |
| A1 - Ana mimariye sadık | mappo | DDoS | 98.5% | 32.5 | 25505 | 0.0% / 0.0% / 0.0% | 86.4% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | fuzzy_only | Blackhole | 40.9% | 28.1 | 5475 | 86.6% / 93.8% / 30.7% | 100.0% (Atılan pay) |
| A2 - Kompakt komşu özeti | fuzzy_only | Greyhole | 83.2% | 28.3 | 5881 | 0.0% / 0.0% / 0.0% | 46.2% (Atılan pay) |
| A2 - Kompakt komşu özeti | fuzzy_only | Sinkhole | 94.6% | 28.2 | 6032 | 23.2% / 17.8% / 0.0% | 38.4% (Next-hop seçimi) |
| A2 - Kompakt komşu özeti | fuzzy_only | Wormhole | 98.2% | 19.4 | 6677 | 0.0% / 0.0% / 0.0% | 89.4% (Tünel kullanımı) |
| A2 - Kompakt komşu özeti | fuzzy_only | Flooding | 97.0% | 27.3 | 13087 | 0.0% / 0.0% / 0.0% | 86.1% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | fuzzy_only | DDoS | 97.4% | 27.0 | 25570 | 0.0% / 0.0% / 0.0% | 85.9% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | mappo | Blackhole | 32.2% | 43.1 | 5350 | 53.7% / 60.9% / 47.6% | 100.0% (Atılan pay) |
| A2 - Kompakt komşu özeti | mappo | Greyhole | 64.3% | 36.7 | 5705 | 31.3% / 29.5% / 0.0% | 52.4% (Atılan pay) |
| A2 - Kompakt komşu özeti | mappo | Sinkhole | 88.5% | 36.3 | 5994 | 19.8% / 14.0% / 3.2% | 47.9% (Next-hop seçimi) |
| A2 - Kompakt komşu özeti | mappo | Wormhole | 89.4% | 28.8 | 6567 | 5.9% / 3.7% / 45.0% | 89.1% (Tünel kullanımı) |
| A2 - Kompakt komşu özeti | mappo | Flooding | 98.5% | 35.0 | 13092 | 0.0% / 0.0% / 0.0% | 86.6% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | mappo | DDoS | 98.1% | 34.9 | 25730 | 0.0% / 0.0% / 0.0% | 89.2% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | fuzzy_only | Blackhole | 76.1% | 28.3 | 5862 | 54.5% / 40.3% / 0.0% | 100.0% (Atılan pay) |
| A3 - Coğrafi ilerleme | fuzzy_only | Greyhole | 70.9% | 28.4 | 5742 | 0.0% / 0.0% / 0.0% | 52.4% (Atılan pay) |
| A3 - Coğrafi ilerleme | fuzzy_only | Sinkhole | 97.4% | 27.9 | 6089 | 0.0% / 0.0% / 0.0% | 44.1% (Next-hop seçimi) |
| A3 - Coğrafi ilerleme | fuzzy_only | Wormhole | 98.9% | 19.0 | 6665 | 0.0% / 0.0% / 0.0% | 94.3% (Tünel kullanımı) |
| A3 - Coğrafi ilerleme | fuzzy_only | Flooding | 97.0% | 27.5 | 13147 | 0.0% / 0.0% / 0.0% | 86.8% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | fuzzy_only | DDoS | 98.1% | 26.7 | 25642 | 0.0% / 0.0% / 0.0% | 86.8% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | mappo | Blackhole | 51.1% | 43.6 | 5596 | 78.3% / 65.1% / 0.0% | 100.0% (Atılan pay) |
| A3 - Coğrafi ilerleme | mappo | Greyhole | 72.2% | 43.3 | 5780 | 0.0% / 0.0% / 2.8% | 50.8% (Atılan pay) |
| A3 - Coğrafi ilerleme | mappo | Sinkhole | 93.1% | 43.2 | 6023 | 0.0% / 0.0% / 3.2% | 47.2% (Next-hop seçimi) |
| A3 - Coğrafi ilerleme | mappo | Wormhole | 98.5% | 30.0 | 6649 | 0.0% / 0.0% / 0.0% | 90.1% (Tünel kullanımı) |
| A3 - Coğrafi ilerleme | mappo | Flooding | 97.3% | 42.5 | 13024 | 0.0% / 0.0% / 0.0% | 86.8% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | mappo | DDoS | 99.6% | 42.1 | 25767 | 0.0% / 0.0% / 0.0% | 88.8% (Saldırı verisi teslimi) |




## Geçerlilik sınırları

PDR, hedef düğümde tekilleştirilmiş meşru teslim sayısının kaynakta oluşturulan meşru paket sayısına oranıdır. Tekrarlı ACK sayacı bazı koşullarda %100’ü aşabildiği için PDR hesabında değil, ek tanı verisi olarak tutuldu.

1. Ölçümler beş Linux UDP konteynerinde uygulama-katmanı emülasyonudur; 802.11 PHY/MAC, SINR/CBR, airtime, pasif watchdog, fiziksel mobilite, enerji ve radyo kanal rekabeti yoktur.
2. DDoS sınırlı uygulama trafiğidir; fiziksel kablosuz kanalı doyurmaz. Wormhole graf overlay'idir; fiziksel tünel değildir.
4. Security FIS riski bir analiz metriği olarak ölçülür; çalışan seçim yolunda sert saldırı engeli değildir. PDR, savunma sisteminin saldırıyı bloke ettiğini kanıtlamaz.
5. Sinkhole rapor tutarlılığı hesaplamasında bilinen yön/sahiplik sorunu vardır; sonuç o sınırlamayla okunmalıdır.
5. Her hücre üç tekrar içerir. Min-max tekrar aralığı verilmiştir; istatistiksel güven aralığı/anlamlılık testi yapılmamıştır.
6. M2 dışında metrik paketi test edilmedi. Kontrol B/s uygulama JSON baytıdır; 802.11 gerçek hava overhead'i değildir. UDP/IP için +28 bayt tahmini results JSON içindedir.


Tam akış görselleri, deney teknolojisi, temiz taban farkları ve SRS önerisi [danışman karar raporunda](saldiri_matrisi_srs_mimari_karari.md) yer alır.
