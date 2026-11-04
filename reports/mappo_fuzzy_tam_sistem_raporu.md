# Fuzzy + MAPPO uçtan uca prototip ve test raporu

**Tarih:** 4 Kasım 2026  
**Kapsam:** Üç fuzzy mimari varyantına öğrenilmiş MAPPO next-hop politikası ekleme; stochastic eğitim ortamında eğitim/değerlendirme; eğitilmiş aktörle beş Docker UDP düğümünde canlı uygulama testi.

## 1. Önceki kapsam hatasının düzeltilmesi

Önceki karar raporları bulanık çıkarım ve rota adayı aşamasında bitiyordu; MAPPO eğitimi veya RL kararı içermiyordu. Son kullanıcı sorusuna verilen M2 açıklaması da bu önceki fuzzy-only ölçümlerini özetlemişti. Bu rapor yeni MAPPO uygulamasını ve ayrıca yapılan testleri kaydeder. Eski fuzzy-only raporundaki veriler RL sonucu olarak yorumlanmamalıdır.

## 2. Uygulanan Fuzzy + MAPPO akışı

Her düğümde çalışan akış şöyledir:

1. Beş Linux düğümü UDP beacon/ACK ile doğrudan komşuları ölçer; PRR, RTT ve komşunun kuyruk özetini günceller.
2. Güven/rapor tutarlılığı durumu yerel ACK ve beacon gözlemlerinden hesaplanır.
3. İki Mamdani bloğu aday başına güvenlik riskini ve ağ uygunluğunu üretir.
4. Rota keşfi, döngüsüz ve hedefe ulaşabilir next-hop adaylarını action mask olarak verir.
5. Paylaşılan aktör yerel gözlemle eylem seçer: **(next-hop adayı, kaynak düzeyi)**. Eğitim sırasında merkezi critic global eğitim özetini kullanır; canlı düğümde yalnızca merkezi olmayan aktör gerekir.
6. Gerçek UDP denemesinde kaynak düzeyi uygulama katmanı gönderim kuyruğundaki beklemeyi etkiler. Bu, radyo airtime tahsisi değildir.

Üç ayrı model eğitildi: `fuzzy_main`, `fuzzy_compact`, `fuzzy_geo`. Her biri kendi varyantının fuzzy skorlarını ve komşu özellik temsilini kullanır. MAPPO uygulaması ortak ağırlıklı doğrusal aktör, merkezi doğrusal critic, action masking, PPO clipped objective, GAE, Adam güncellemesi ve entropi terimi içerir. Eğitim kodu [mappo.js](../src/mappo.js); ortam [routing-env.js](../src/routing-env.js); Docker düğümü aktör çıkarımı [mappo-inference.js](../testbed/mappo-inference.js) içindedir.

## 3. Eğitim ve emülatör değerlendirmesi

### Stochastic eğitim ortamı

- Her fuzzy varyantı için 64 PPO güncellemesi, her güncellemede 16 bölüm ve bölüm başına 16 trafik paketi kullanıldı. Her varyant yaklaşık 16.384 simüle paket rotası ve 41 bin civarı düğüm karar geçişi üretti.
- Beş düğümlü aynı mantıksal diamond topoloji kullanıldı. PRR değişimleri, kuyruklar, öncelik/urgency ve vakaların %25'inde seçilen kötü niyetli relay ile dinamik kayıp oluşturuldu.
- **Bu ortam fiziksel ağdan gelen replay değildir.** PRR tabanları ve kayıp modeli yapılandırılmış stochastic model varsayımlarıdır. Gerçek Docker/UDP koşuları ayrı bölümde raporlanır.
- Her politika, 500 değerlendirme bölümü × bölüm başına 20 paket = 10.000 test paketiyle ölçüldü; aynı seed dizisi fuzzy-only ve MAPPO-Fuzzy politikalarına uygulandı.

| Varyant | Politika | PDR | Ort. gecikme | Ort. hop | Ortalama kaynak düzeyi | Düşük / Normal / Yüksek eylem |
|---|---|---:|---:|---:|---:|---:|
| Ana | Fuzzy-only | %60,54 | 208,94 ms | 2,53 | 1,00 | %0 / %100 / %0 |
| Ana | MAPPO + Fuzzy | %60,04 | 209,17 ms | 2,52 | 1,35 | %0 / %0 / %100 |
| Kompakt | Fuzzy-only | %59,31 | 209,33 ms | 2,52 | 1,00 | %0 / %100 / %0 |
| Kompakt | MAPPO + Fuzzy | %59,24 | 195,60 ms | 2,51 | 1,35 | %0 / %0 / %100 |
| Coğrafi | Fuzzy-only | %61,49 | 222,23 ms | 2,56 | 1,00 | %0 / %100 / %0 |
| Coğrafi | MAPPO + Fuzzy | %60,53 | 210,49 ms | 2,54 | 1,35 | %0 / %0 / %100 |

Bu eğitim modelinde MAPPO hiçbir varyantta PDR’yi artırmadı; kaynak eylemi ise bütün kararlarında yüksek düzeyde kaldı. MAPPO’nun öğrenme döngüsü çalıştı, ancak bu ödül ve model altında kaynak düzeyini uyarlamayı öğrenmedi. Eğitim ortamı bu nedenle hedef kablosuz ağın kanıtı sayılamaz.

## 4. Beş düğümlü Docker UDP uçtan uca testi

Eğitilmiş JSON aktörleri salt okunur model dosyaları olarak beş konteynere bağlandı. Her düğüm Mamdani çıkarımı yapıp geçerli next-hop adayları içinden yerel aktörle seçim yaptı; trafik gerçek UDP soketlerinden geçti. Kontrol olarak aynı kod yolunda fuzzy-only politika çalıştırıldı.

Her politika/varyantta **3 tekrar × 20 saniye**, saniyede 5 kaynak paketi hedeflendi; toplam 18 koşu ve 90 düğüm özeti tamamlandı. PDR = kaynakta alınan ACK / üretilen paket. Gecikme hedef düğümün teslim kayıtlarından; kontrol ve veri baytları tüm düğümlerin UDP uygulama gönderim sayaçlarından alınmıştır. Kontrol baytları IP/UDP başlıklarını içermez.

| Varyant | Politika | Üretilen / ACK | Pooled PDR | Ort. teslim gecikmesi | p95 (koşu ort.) | Kontrol B/koşu | Veri B/koşu | Durum B/toplam | Seçilen kaynak düzeyi |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Ana | Fuzzy-only | 271 / 261 | %96,31 | 27,91 ms | 30,33 ms | 122.451 | 79.161 | 7.149 | Normal, %100 |
| Ana | MAPPO + Fuzzy | 267 / 256 | %95,88 | 21,94 ms | 24,33 ms | 122.171 | 78.720 | 6.897 | Yüksek, %100 |
| Kompakt | Fuzzy-only | 264 / 257 | %97,35 | 28,02 ms | 30,33 ms | 121.982 | 77.698 | 6.808 | Normal, %100 |
| Kompakt | MAPPO + Fuzzy | 264 / 246 | %93,18 | 22,07 ms | 25,67 ms | 121.853 | 76.400 | 6.761 | Yüksek, %100 |
| Coğrafi | Fuzzy-only | 276 / 252 | %91,30 | 28,05 ms | 30,67 ms | 121.640 | 77.901 | 6.970 | Normal, %100 |
| Coğrafi | MAPPO + Fuzzy | 259 / 243 | %93,82 | 22,17 ms | 25,00 ms | 120.660 | 74.570 | 6.835 | Yüksek, %100 |

### Canlı test sonucu

- MAPPO + Fuzzy üç varyantta da ölçülen ortalama gecikmeyi yaklaşık **5,9–6,1 ms** düşürdü. Uygulama scheduler’ı kaynak düzeyini 1,35 seçtiği için bu düşüş next-hop seçiminden bağımsız olarak kaynak eyleminden de etkilenmiştir.
- PDR farkı mimariye göre değişti: Ana varyantta −0,43 yüzde puanı, Kompakt’ta −4,17 puan, Coğrafi’de +2,52 puan. Üç tekrar, genellenebilir üstünlük iddiası için yeterli değildir.
- Kontrol baytı değişimi küçük kaldı (yaklaşık −0,1% ile −0,8%). MAPPO kontrol protokolüne yeni komşu telemetrisi eklemedi; yalnızca mevcut aday gözlemlerinden eylem çıkardı.
- MAPPO politikası 9 canlı koşunun tamamında eylemlerinin **%100’ünde yüksek kaynak düzeyini** seçti. Bu nedenle kaynak tahsisi adaptif değildir ve mevcut testte başarılı bir kaynak paylaşım öğrenmesi gösterilmemiştir.
- PDR’deki mimari farklar açıkça değişken: kompakt sonuçta MAPPO geriledi, coğrafi varyantta yükseldi. Bu sonuçlar mimariyi tek başına seçmek için yeterli değildir.

## 5. Mimari başına değerlendirme

### Ana Fuzzy + MAPPO

Ana `architecture.md` yapısına en yakın uygulamadır: trust, rapor tutarlılığı, kanıt güveni, PRR/RTT bağlamı, ağ uygunluğu, rota keşfi ve MAPPO eylemi aynı veri yolunda çalışır. Canlı PDR fuzzy-only tabana çok yakındır; gecikme düşüktür. SRS prototipi için ana aday olarak tutulabilir, ancak öğrenilmiş politikanın üstünlüğü kanıtlanmış değildir.

### Kompakt Fuzzy + MAPPO

M2 özetini quantize/sınırlı saklama yaklaşımını korur. Bu testte gecikme azalsa da PDR %97,35’ten %93,18’e geriledi. Kaynak düzeyinin hep yüksek olması, daha az durum saklamanın/eylem seçiminin faydasını ayırmayı güçleştirir. Mevcut sonuçla tercih edilen varyant değildir.

### Coğrafi Fuzzy + MAPPO

Konumdan hedefe ilerlemeyi fuzzy uygunluk ve aktör gözleminde kullanır. Canlı testte üç varyant içindeki en yüksek MAPPO PDR’sini verdi (%93,82); fuzzy-only coğrafi tabana göre yükseldi. Ancak konumlar Docker’da ölçülen GPS verisi değil, yapılandırılmış test koordinatlarıdır; bu sonuç ana mimariye otomatik olarak aktarılmaz.

## 6. Karar ve SRS önerisi

Bu çalışma, **Mamdani Fuzzy + MAPPO next-hop prototipinin üç varyantta da eğitilip çalıştırılabildiğini** gösterir. Tam sistemin üretim/akademik doğrulaması tamamlandı denemez: kaynak eylemi tek düzeye yığıldı, Docker ağında saldırgan düğüm yok, fiziksel kablosuz kanal yok ve MAPPO eğitim ortamının PRR/kayıp değerleri gerçek ölçümden öğrenilmedi.

SRS’de şu an için şu ayrım önerilir:

- **Referans mimari:** `fuzzy_main + M2 + MAPPO`, çünkü ana `architecture.md` ile uyumludur ve canlı PDR’si fuzzy-only kontrole yakındır. RL’nin üstünlüğü iddia edilmemelidir.
- **Kıyas varyantı:** `fuzzy_geo + M2 + MAPPO`, ancak gerçek konum ölçümü bulunması koşuluyla.
- **Kaynak tahsisi:** SRS gereksinimi olarak korunmalı, fakat bu sürümde tamamlanmış kabul edilmemelidir. Reward içinde PDR, delay, airtime/enerji ve QoS maliyeti yeniden tartılmalı; farklı urgency ve yüksek yüklerde kaynak düzeyi dağılımı en az iki/üç sınıfa yayılmalıdır.
- **Deneyde kullanılan yığın:** Node.js 24 fuzzy/UDP düğüm uygulaması ve yerel aktör çıkarımı; saf JavaScript doğrusal MAPPO eğitim kodu; Docker Compose, beş Linux konteyneri ve PowerShell çalıştırıcıları. Bu MAPPO deneyi C++ veya Python/PyTorch kullanmadı.
- **SRS hedef teknoloji adayı:** Python/PyTorch ile daha kapsamlı MAPPO eğitimi ve C++20 düğüm çalışma zamanı önceki dil ölçümlerine dayanarak değerlendirilebilir; fakat bu iki parçanın MAPPO entegrasyonu bu raporda ölçülmemiştir. Node.js prototip sonuçları C++/Python MAPPO performansına aktarılmamalıdır.

## 7. Testin sınırları

Docker köprüsü gerçek UDP soket ve Linux süreç davranışını sağlar, kablosuz PHY/MAC emülasyonu değildir. CBR, SINR, kanal çakışması, PHY hızı, fiziksel hareket ve pasif Watchdog ölçülmedi. Canlı Docker koşularında blackhole/greyhole saldırısı yoktur. Kötü niyetli kayıp yalnızca stochastic eğitim ortamında modellendi. Bu nedenle güvenlik saldırısı tespiti sonucu veya saha kablosuz performansı olarak yorumlanamaz.

Yalnız üç tekrar vardır; farkların güven aralıkları ve istatistiksel anlamlılığı hesaplanmadı. Mevcut kontrol/aktör karşılaştırması, sabit beş düğüm topolojisinde uygulama düzeyi PoC’dir.

## 8. Yeniden üretim

Node.js 24 yeterlidir; pip bağımlılığı gerekmez.

```powershell
npm run train:mappo
npm run evaluate:mappo
npm run test:mappo:live -- -Architecture all -RunSeconds 20 -Repeats 3
npm run summarize:mappo:live
```

Eğitim süresini küçük deneme için `MAPPO_UPDATES`, `MAPPO_EPISODES_PER_UPDATE`, `MAPPO_PACKETS_PER_EPISODE` ortam değişkenleriyle azaltabilirsiniz. Canlı test için Docker Desktop Linux engine çalışıyor olmalıdır.

- Eğitilmiş aktörler: `models/mappo-fuzzy_main.json`, `models/mappo-fuzzy_compact.json`, `models/mappo-fuzzy_geo.json`.
- Emülatör değerlendirmesi: `results/mappo_evaluation.json`.
- Canlı koşular ve özet: `data/mappo_live_runs.csv`, `data/mappo_live_summary.csv`; ham kayıtlar `data/mappo-*` ve `data/baseline-*` JSONL dosyalarıdır.
- Çalıştırıcı ve düğüm entegrasyonu: `testbed/run-mappo-matrix.ps1`, `testbed/node.js`, `testbed/mappo-inference.js`.


## 9. Yeniden eğitim ve daha geniş değerlendirme (4 Kasım 2026)

Bu bölüm, bu raporun 1–8. bölümlerindeki ilk 64 güncellemeli deneyi izleyen yeni eğitimi ve testleri kaydeder; 1–8. bölümlerdeki sayılar ilk modelin tarihsel sonuçlarıdır. Bu tarihten sonra `models/mappo-fuzzy_*.json` dosyaları da 1.024 güncellemeli modellerle güncellenmiştir.

Önceki bölümde kaydedilen 64 güncellemeli ilk MAPPO modeli, kaynak eylemini sürekli yüksek seviyede seçiyordu. Bu davranışın nedeni yalnızca eğitim süresi değildi: eğitim ortamındaki önceki ödül, yüksek güç seviyesine fazladan teslim olasılığı ve gecikme avantajı veriyor, buna karşılık enerji/kaynak maliyetini yeterince güçlü biçimde cezalandırmıyordu. Bu nedenle ödül dengesi değiştirildi. Yeni simülasyonda kaynak seviyesi başına teslim olasılığı bonusu 0,08'den 0,025'e indirildi; kaynak maliyeti düşük urgency'de artacak ve yüksek urgency'de azalacak biçimde ayarlandı. Bu katsayılar simülatör ödül birimleridir, joule ölçümü değildir.

### Eğitim bütçesi ve tohum seçimi

- Üç ayrı eğitim tohumu (4952026, 4952037, 4952049) ile, her mimari için 256 güncelleme denendi. Her eğitim yaklaşık 165 bin karar geçişi içerdi. Modeller, eğitimden ayrı doğrulama tohumlarında kontrol edildi.
- Daha geniş nihai modelde her mimari için **1.024 PPO güncellemesi**, güncelleme başına 16 bölüm ve bölüm başına 16 paket kullanıldı: mimari başına 262.144 simüle rota ve yaklaşık 660 bin ajan kararı. Bu, ilk 64 güncellemeli çalışmanın yaklaşık 16 katı geçiş bütçesidir.
- Model çıktıları `models/mappo-1024/` altında saklandı ve Docker testinde kullanılan varsayılan modeller de bu eğitilmiş aktörlerle güncellendi.
- Nihai simülasyon değerlendirmesinde eğitimden ayrı 5.900.000 tabanlı tohum aralığı, mimari/politika başına 2.000 bölüm ve toplam 40.000 paket kullanıldı. Fuzzy-only ve MAPPO aynı bölüm tohumlarını kullandı.

| Mimari | Politika | PDR | Ort. teslim gecikmesi | Ortalama kaynak | Düşük / normal / yüksek kaynak eylemi |
|---|---|---:|---:|---:|---:|
| Ana | Fuzzy-only | %59,95 | 209,62 ms | 1,00 | %0 / %100 / %0 |
| Ana | MAPPO + Fuzzy | %60,96 | 225,37 ms | 0,93 | %54,1 / %7,2 / %38,6 |
| Kompakt | Fuzzy-only | %59,78 | 208,75 ms | 1,00 | %0 / %100 / %0 |
| Kompakt | MAPPO + Fuzzy | %60,62 | 224,62 ms | 1,03 | %42,5 / %3,0 / %54,5 |
| Coğrafi | Fuzzy-only | %61,12 | 222,01 ms | 1,00 | %0 / %100 / %0 |
| Coğrafi | MAPPO + Fuzzy | %61,85 | 233,39 ms | 0,92 | %58,5 / %1,6 / %39,9 |

Uzun eğitim, kaynak eylemlerini tek düzeyden çıkardı. 2.000 bölümlük simülatör testinde MAPPO PDR'si üç varyantta da yaklaşık 0,7–1,0 yüzde puanı yüksek çıktı; ortalama teslim gecikmesi ise 11–16 ms arttı. Böylece politika, simülatörde güvenilirlik ve gecikme/kaynak bedeli arasında değiş tokuş yaptı; fakat gecikme açısından Fuzzy-only'yi geçmedi. Sonuç yalnızca bu konfigüre edilmiş stokastik model için geçerlidir.

### 1.024 güncellemeli aktörlerle canlı Docker/UDP karşılaştırması

Her mimari ve politika için üç tekrar, tekrar başına 20 saniye, saniyede hedef 5 paket ve beş sanal düğüm kullanıldı. Fuzzy-only kontrol, aynı Docker düğüm kodunda çalıştırılan mevcut karşılaştırma koşularıdır. MAPPO satırları yeni 1.024 güncellemeli modellerden gelir.

| Mimari | Politika | Üretilen / ACK | PDR | Ort. gecikme | Kaynak eylemi düşük / normal / yüksek |
|---|---|---:|---:|---:|---:|
| Ana | Fuzzy-only | 271 / 261 | %96,31 | 27,91 ms | %0 / %100 / %0 |
| Ana | MAPPO + Fuzzy | 268 / 258 | %96,27 | 25,66 ms | %11,0 / %22,3 / %66,7 |
| Kompakt | Fuzzy-only | 264 / 257 | %97,35 | 28,02 ms | %0 / %100 / %0 |
| Kompakt | MAPPO + Fuzzy | 264 / 244 | %92,42 | 26,70 ms | %22,0 / %0 / %78,0 |
| Coğrafi | Fuzzy-only | 276 / 252 | %91,30 | 28,05 ms | %0 / %100 / %0 |
| Coğrafi | MAPPO + Fuzzy | 260 / 245 | %94,23 | 29,08 ms | %33,3 / %0 / %66,7 |

Canlı Docker sonucu mimariye bağlı: ana mimaride PDR aynı düzeyde, gecikme 2,25 ms düşük; kompakt mimaride PDR 4,93 yüzde puanı düşük ve gecikme 1,33 ms düşük; coğrafi mimaride PDR 2,93 puan yüksek, fakat gecikme 1,03 ms yüksek. Üç tekrar ve birkaç yüz paket, istatistiksel/akademik kesinlik için yetersizdir. Kaynak eylemleri artık üç mimaride de yalnızca tek seviyede toplanmıyor.

### Güncellenmiş değerlendirme

Daha fazla eğitim ve daha dengeli kaynak cezası, tek düzeyli eylem çökmesini giderdi; fakat tüm mimarileri iyileştirmedi. Stokastik simülatörde küçük PDR artışı gecikme artışıyla geldi. UDP testinde ana mimari gecikme açısından olumlu, kompakt mimari PDR açısından olumsuz, coğrafi mimari PDR açısından olumlu sonuç verdi. Bu nedenle “daha uzun eğitim her zaman daha iyi” sonucu çıkarılamaz ve üç varyant için tek bir kazanan ilan edilemez.

SRS prototipi için ana `architecture.md` varyantını referans tutup MAPPO'yu devam ettirmek uygundur; ancak enerji maliyeti gerçek radyo ölçümleriyle kalibre edilmeli, trafik urgency/yük seviyeleri çeşitlendirilmeli ve en az 10–20 bağımsız tekrar veya ns-3/Mininet-WiFi gibi radyo/ağ emülasyonu ile yeniden ölçülmelidir. Mevcut Docker testi gerçek UDP süreçleri kullanır, fiziksel kablosuz kanal, airtime, enerji tüketimi veya saldırgan düğüm kullanmaz.

Yeni değerlendirme verisi: `results/mappo_1024_evaluation.json`. Üç tohumlu 256 güncelleme doğrulamaları: `results/validation-seed-4952037.json` ve `results/validation-seed-4952049.json`. Canlı matris özeti: `data/mappo_live_summary.csv`; ham kayıtlar `data/mappo-fuzzy_*` JSONL dosyalarıdır.
