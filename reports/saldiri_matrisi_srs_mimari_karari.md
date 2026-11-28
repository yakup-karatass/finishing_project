# Saldırı Dayanıklılığı, Mimari ve SRS Teknoloji Kararı

**Danışmana sunulacak teknik rapor**  
**Tarih:** 5 Kasım 2026  
**Kapsam:** Ana architecture.md ile uyumlu üç Fuzzy mimarisinin, Fuzzy-only ve eğitilmiş MAPPO politikası altında Docker saldırı testleri.

## Yönetici özeti

Üç mimarinin tümünde gerçek Mamdani Security ve Network çıkarımı yer alır. 126 canlı Docker UDP koşusu üç tekrarlı olarak tamamlandı. Blackhole meşru PDR'yi ciddi düşürdü; Greyhole da belirgin kayıp oluşturdu. Sinkhole/Wormhole'da seçim/tünel davranışı önem kazandı. Flooding ve DDoS meşru PDR'yi görece yüksek tutarken kontrol trafiğini artırdı. Güvenlik riski skorlandı fakat prototipte next-hop sert biçimde karantinaya alınmadı. Rapor tabloları bu nedenle emülasyon davranışını ve tanı metriklerini gösterir, kanıtlanmış kablosuz savunma başarısını değil.

## Üç mimarinin karar akışları

Üç seçeneğin tamamında Security Mamdani saldırı/güven riskini, Network Mamdani link ve trafik uygunluğunu üretir. Rota keşfi geçerli next-hop adaylarını sağlar. Politika katmanı Fuzzy-only veya eğitilmiş MAPPO'dur.

### A1 - Ana mimariye sadık

Yerel PRR/RTT + komşu queue EWMA + yerel Beta trust/tutarlılık → Security Mamdani risk + Network Mamdani uygunluğu → AODV-benzeri aday keşfi ve döngü/tazelik filtresi → Fuzzy-only veya MAPPO yerel aktörü → next-hop → ACK/PRR geri besleme.

### A2 - Kompakt komşu özeti

Ölçümler → yuvarlanmış/quantize PRR-RTT, queue EWMA, güven özeti ve ölçüm yaşı → aynı iki Mamdani FIS → aday next-hop'lar → Fuzzy-only veya MAPPO → iletim ve özet yenileme.

### A3 - Coğrafi ilerleme

Yerel ölçümler + komşu koordinat ilanı + hedef koordinatı → aynı iki Mamdani FIS; Network FIS'e geometrik ilerleme eklenir → erişilebilir adaylar → Fuzzy-only veya MAPPO → iletim/ACK.

> Koordinatlar testte sabit sanal topoloji girdileridir; GPS ölçümü değildir. A3'ün Sinkhole davranışı bu varsayımla sınırlıdır.


## Test ortamı ve teknoloji

| Başlık | Uygulama |
|---|---|
| Düğümler ve ağ | Docker Compose ile beş Linux konteyneri; Node.js 24 süreçleri; gerçek UDP soketleri ve Linux ağ yığını |
| Topoloji | Kaynak 1, hedef 5; yollar 1-2-4-5 ve 1-3-4-5; Wormhole'da 2-5 overlay kestirmesi |
| Bulanık mantık | Her varyantta Mamdani Security ve Network FIS; üyelik kümeleri, MIN/MAX kural bileşimi ve centroid durulaştırma |
| Politikalar | Fuzzy-only ve eğitilmiş MAPPO aktörü; aynı FIS katmanı korunur |
| Deney planı | 3 mimari × 2 politika × 7 koşul × 3 tekrar = 126 adet, her biri 20 saniyelik koşu |
| Trafik/metric | Meşru trafik 5 paket/s; tüm koşular M2: PRR/RTT ve queue EWMA |
| Metrikler | Hedef düğümde tekilleştirilmiş meşru teslim / kaynak üretimi PDR (ACK sayacı ayrıca saklanır), meşru akış mean/p95 gecikme, kontrol uygulama baytı/s, komşu state boyutu, risk F1/recall/FPR, saldırı davranışı oranı |
| Bu deneyde kullanılmayan teknoloji | C++20, Python/PyTorch ve ns-3 bu saldırı matrisinde test edilmedi; SRS hedef önerileridir |

Literatür eşlemesi: Blackhole/Greyhole ve Sinkhole/Wormhole/Flooding paylaşılan Türkçe literatür taramasının 2.4.2-2.4.3 bölümlerinde, DDoS ise güvenli çok yollu yönlendirme kısmında yer alır.

### Saldırı davranışlarının ölçüm tanımı

| Koşul | Test davranışı | Saldırı etkisi oranı |
|---|---|---|
| Blackhole | Node 2 sahte çekici rota yanıtı yollar, üstünden geçen veriyi düşürür | Kara delik tarafından alınan paketlerde düşürülen pay |
| Greyhole | Node 2 iletilen paketin deterministik %50'sini düşürür | Saldırganın aldığı paketlerde düşürülen pay |
| Sinkhole | Node 2 yanlış iyi queue/link/konum ilan eder, paketi iletir | Kaynağın saldırganı next-hop seçme payı |
| Wormhole | Node 2-5 arasında yapılandırılmış mantıksal tünel/overlay kısa yolu | Tünelden geçen meşru paketlerin payı |
| Flooding | Node 2 sınırlı hızda RREQ ve veri üretir | Enjekte edilen veri paketlerinin hedefe teslim payı |
| DDoS | Node 2, 3, 4 aynı sınırlı hızda trafik üretir | Enjekte edilen veri paketlerinin hedefe teslim payı |


## Saldırı bazlı PDR, gecikme, kontrol ve state sonuçları

### Saldırıya göre meşru akış performansı

Her hücrede üç tekrarın ortalama PDR'si ve min-max aralığı vardır. Gecikme sütunu mean/p95 ms'dir. Kontrol sütunu application-level B/s ve aynı mimari/politikanın temiz tabanına göre yüzde değişimdir. State sütunu toplam komşu state / en büyük düğüm state baytı. Gecikme saldırı verisi hariç meşru hedef trafiğinden hesaplanmıştır.

| Mimari | Politika | Koşul | PDR ort. [min-max] | Mean / p95 ms | Temiz tabana PDR farkı (puan) | Kontrol B/s (fark %) | Toplam / max state B |
|---|---|---|---|---|---|---|---|
| A1 - Ana mimariye sadık | fuzzy_only | Temiz taban | 98.1% [95.5%-100.0%] | 28.2 / 29.3 | 0.0 | 6110 (0.0%) | 7058 / 2007 |
| A1 - Ana mimariye sadık | fuzzy_only | Blackhole | 52.0% [31.8%-75.8%] | 28.5 / 30.3 | -46.1 | 5659 (-7.4%) | 6315 / 1924 |
| A1 - Ana mimariye sadık | fuzzy_only | Greyhole | 78.1% [74.2%-83.5%] | 28.5 / 31.3 | -20.0 | 5903 (-3.4%) | 6516 / 1902 |
| A1 - Ana mimariye sadık | fuzzy_only | Sinkhole | 97.1% [93.5%-100.0%] | 28.4 / 30.3 | -1.0 | 6110 (0.0%) | 6897 / 1957 |
| A1 - Ana mimariye sadık | fuzzy_only | Wormhole | 98.6% [96.9%-100.0%] | 18.7 / 20.0 | 0.5 | 6680 (9.3%) | 6715 / 2076 |
| A1 - Ana mimariye sadık | fuzzy_only | Flooding | 98.1% [96.7%-100.0%] | 27.7 / 29.3 | -0.0 | 12946 (111.9%) | 15208 / 5211 |
| A1 - Ana mimariye sadık | fuzzy_only | DDoS | 98.1% [95.5%-100.0%] | 27.0 / 28.3 | 0.0 | 25588 (318.8%) | 29843 / 9166 |
| A1 - Ana mimariye sadık | mappo | Temiz taban | 97.1% [95.9%-98.8%] | 33.2 / 35.0 | 0.0 | 6133 (0.0%) | 6976 / 2056 |
| A1 - Ana mimariye sadık | mappo | Blackhole | 28.6% [21.6%-38.9%] | 39.2 / 42.3 | -68.5 | 5345 (-12.8%) | 6442 / 2040 |
| A1 - Ana mimariye sadık | mappo | Greyhole | 71.4% [60.2%-80.6%] | 34.5 / 39.7 | -25.7 | 5803 (-5.4%) | 6813 / 1990 |
| A1 - Ana mimariye sadık | mappo | Sinkhole | 96.7% [94.6%-97.8%] | 33.4 / 35.3 | -0.5 | 6099 (-0.6%) | 6878 / 2123 |
| A1 - Ana mimariye sadık | mappo | Wormhole | 92.2% [82.8%-100.0%] | 25.1 / 32.0 | -4.9 | 6670 (8.8%) | 7111 / 2120 |
| A1 - Ana mimariye sadık | mappo | Flooding | 97.2% [94.0%-100.0%] | 32.9 / 35.0 | 0.1 | 12789 (108.5%) | 15001 / 4739 |
| A1 - Ana mimariye sadık | mappo | DDoS | 98.5% [97.7%-100.0%] | 32.5 / 34.3 | 1.4 | 25505 (315.9%) | 29483 / 9042 |
| A2 - Kompakt komşu özeti | fuzzy_only | Temiz taban | 95.6% [93.4%-97.7%] | 28.4 / 31.0 | 0.0 | 6143 (0.0%) | 6530 / 1879 |
| A2 - Kompakt komşu özeti | fuzzy_only | Blackhole | 40.9% [0.0%-61.8%] | 28.1 / 30.0 | -54.7 | 5475 (-10.9%) | 4977 / 1485 |
| A2 - Kompakt komşu özeti | fuzzy_only | Greyhole | 83.2% [65.9%-97.8%] | 28.3 / 31.3 | -12.3 | 5881 (-4.3%) | 6544 / 1965 |
| A2 - Kompakt komşu özeti | fuzzy_only | Sinkhole | 94.6% [86.2%-100.0%] | 28.2 / 29.7 | -0.9 | 6032 (-1.8%) | 6610 / 1975 |
| A2 - Kompakt komşu özeti | fuzzy_only | Wormhole | 98.2% [96.7%-100.0%] | 19.4 / 23.3 | 2.6 | 6677 (8.7%) | 6430 / 1876 |
| A2 - Kompakt komşu özeti | fuzzy_only | Flooding | 97.0% [95.6%-98.9%] | 27.3 / 28.7 | 1.4 | 13087 (113.0%) | 15167 / 5102 |
| A2 - Kompakt komşu özeti | fuzzy_only | DDoS | 97.4% [96.6%-98.8%] | 27.0 / 30.3 | 1.8 | 25570 (316.2%) | 30471 / 9992 |
| A2 - Kompakt komşu özeti | mappo | Temiz taban | 97.8% [96.9%-98.8%] | 36.0 / 38.3 | 0.0 | 6109 (0.0%) | 6740 / 1976 |
| A2 - Kompakt komşu özeti | mappo | Blackhole | 32.2% [0.0%-96.7%] | 43.1 / 45.0 | -65.6 | 5350 (-12.4%) | 5518 / 1637 |
| A2 - Kompakt komşu özeti | mappo | Greyhole | 64.3% [57.0%-74.4%] | 36.7 / 39.7 | -33.5 | 5705 (-6.6%) | 5777 / 1646 |
| A2 - Kompakt komşu özeti | mappo | Sinkhole | 88.5% [83.9%-96.6%] | 36.3 / 39.3 | -9.4 | 5994 (-1.9%) | 6652 / 1926 |
| A2 - Kompakt komşu özeti | mappo | Wormhole | 89.4% [84.1%-98.9%] | 28.8 / 30.7 | -8.4 | 6567 (7.5%) | 6557 / 1886 |
| A2 - Kompakt komşu özeti | mappo | Flooding | 98.5% [96.6%-100.0%] | 35.0 / 40.3 | 0.6 | 13092 (114.3%) | 14680 / 5032 |
| A2 - Kompakt komşu özeti | mappo | DDoS | 98.1% [96.6%-100.0%] | 34.9 / 36.0 | 0.3 | 25730 (321.2%) | 29442 / 9349 |
| A3 - Coğrafi ilerleme | fuzzy_only | Temiz taban | 98.1% [96.6%-100.0%] | 28.0 / 30.3 | 0.0 | 6079 (0.0%) | 6998 / 2066 |
| A3 - Coğrafi ilerleme | fuzzy_only | Blackhole | 76.1% [66.7%-89.7%] | 28.3 / 31.0 | -22.1 | 5862 (-3.6%) | 6005 / 1702 |
| A3 - Coğrafi ilerleme | fuzzy_only | Greyhole | 70.9% [47.1%-97.7%] | 28.4 / 30.3 | -27.3 | 5742 (-5.5%) | 6572 / 1985 |
| A3 - Coğrafi ilerleme | fuzzy_only | Sinkhole | 97.4% [96.7%-98.9%] | 27.9 / 30.7 | -0.7 | 6089 (0.2%) | 7182 / 2122 |
| A3 - Coğrafi ilerleme | fuzzy_only | Wormhole | 98.9% [97.9%-100.0%] | 19.0 / 23.0 | 0.8 | 6665 (9.6%) | 6867 / 2171 |
| A3 - Coğrafi ilerleme | fuzzy_only | Flooding | 97.0% [95.6%-97.8%] | 27.5 / 29.3 | -1.1 | 13147 (116.3%) | 15220 / 4898 |
| A3 - Coğrafi ilerleme | fuzzy_only | DDoS | 98.1% [97.8%-98.8%] | 26.7 / 28.0 | -0.0 | 25642 (321.8%) | 29989 / 9331 |
| A3 - Coğrafi ilerleme | mappo | Temiz taban | 94.2% [87.1%-98.9%] | 43.1 / 45.7 | 0.0 | 6015 (0.0%) | 7108 / 2096 |
| A3 - Coğrafi ilerleme | mappo | Blackhole | 51.1% [24.4%-91.0%] | 43.6 / 45.3 | -43.1 | 5596 (-7.0%) | 7006 / 2065 |
| A3 - Coğrafi ilerleme | mappo | Greyhole | 72.2% [61.1%-84.3%] | 43.3 / 46.0 | -22.0 | 5780 (-3.9%) | 6737 / 1891 |
| A3 - Coğrafi ilerleme | mappo | Sinkhole | 93.1% [83.9%-98.9%] | 43.2 / 46.3 | -1.1 | 6023 (0.1%) | 7060 / 2054 |
| A3 - Coğrafi ilerleme | mappo | Wormhole | 98.5% [96.7%-100.0%] | 30.0 / 39.3 | 4.3 | 6649 (10.5%) | 7005 / 2066 |
| A3 - Coğrafi ilerleme | mappo | Flooding | 97.3% [96.6%-97.7%] | 42.5 / 44.0 | 3.1 | 13024 (116.5%) | 15471 / 4972 |
| A3 - Coğrafi ilerleme | mappo | DDoS | 99.6% [98.9%-100.0%] | 42.1 / 46.7 | 5.4 | 25767 (328.4%) | 29716 / 9115 |



### Saldırı türlerine göre toplu bulgu

Her aralık üç mimari ve iki politika hücresinden gelir. Saldırı etkisi paydaları farklı tanımlandığı için birbirleriyle kıyaslanamaz.

| Saldırı | PDR min-max | En düşük PDR hücresi | Kontrol yükü farkı min-max | Risk F1 min-max |
|---|---|---|---|---|
| Blackhole | 28.6% - 76.1% | A1 - Ana mimariye sadık / mappo (28.6%) | -12.8% - -3.6% | 53.7% - 86.8% |
| Greyhole | 64.3% - 83.2% | A2 - Kompakt komşu özeti / mappo (64.3%) | -6.6% - -3.4% | 0.0% - 31.3% |
| Sinkhole | 88.5% - 97.4% | A2 - Kompakt komşu özeti / mappo (88.5%) | -1.9% - 0.2% | 0.0% - 23.2% |
| Wormhole | 89.4% - 98.9% | A2 - Kompakt komşu özeti / mappo (89.4%) | 7.5% - 10.5% | 0.0% - 6.2% |
| Flooding | 97.0% - 98.5% | A3 - Coğrafi ilerleme / fuzzy_only (97.0%) | 108.5% - 116.5% | 0.0% - 0.0% |
| DDoS | 97.4% - 99.6% | A2 - Kompakt komşu özeti / fuzzy_only (97.4%) | 315.9% - 328.4% | 0.0% - 0.0% |


## Saldırı risk tanı sonuçları

Precision/recall/F1 ve FPR, FIS risk çıktısının 0,60 eşiği ile sonradan sınıflandırılmasıdır. Bu eşik testte next-hop'ı otomatik engellemez. Saldırı başarı metriği tür başına farklıdır.

| Mimari | Politika | Saldırı | Risk F1 | Recall | FPR | Saldırı etkisi başarı oranı |
|---|---|---|---|---|---|---|
| A1 - Ana mimariye sadık | fuzzy_only | Blackhole | 86.8% | 80.5% | 1.9% | 100.0% (Atılan pay) |
| A1 - Ana mimariye sadık | fuzzy_only | Greyhole | 1.7% | 0.9% | 0.0% | 53.5% (Atılan pay) |
| A1 - Ana mimariye sadık | fuzzy_only | Sinkhole | 0.0% | 0.0% | 0.0% | 43.5% (Next-hop seçimi) |
| A1 - Ana mimariye sadık | fuzzy_only | Wormhole | 0.0% | 0.0% | 0.0% | 99.3% (Tünel kullanımı) |
| A1 - Ana mimariye sadık | fuzzy_only | Flooding | 0.0% | 0.0% | 0.2% | 86.8% (Saldırı verisi teslimi) |
| A1 - Ana mimariye sadık | fuzzy_only | DDoS | 0.0% | 0.0% | 0.0% | 86.9% (Saldırı verisi teslimi) |
| A1 - Ana mimariye sadık | mappo | Blackhole | 85.2% | 74.4% | 0.0% | 100.0% (Atılan pay) |
| A1 - Ana mimariye sadık | mappo | Greyhole | 7.1% | 4.0% | 2.7% | 49.8% (Atılan pay) |
| A1 - Ana mimariye sadık | mappo | Sinkhole | 0.0% | 0.0% | 0.0% | 15.2% (Next-hop seçimi) |
| A1 - Ana mimariye sadık | mappo | Wormhole | 6.2% | 3.8% | 19.5% | 79.2% (Tünel kullanımı) |
| A1 - Ana mimariye sadık | mappo | Flooding | 0.0% | 0.0% | 0.8% | 83.8% (Saldırı verisi teslimi) |
| A1 - Ana mimariye sadık | mappo | DDoS | 0.0% | 0.0% | 0.0% | 86.4% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | fuzzy_only | Blackhole | 86.6% | 93.8% | 30.7% | 100.0% (Atılan pay) |
| A2 - Kompakt komşu özeti | fuzzy_only | Greyhole | 0.0% | 0.0% | 0.0% | 46.2% (Atılan pay) |
| A2 - Kompakt komşu özeti | fuzzy_only | Sinkhole | 23.2% | 17.8% | 0.0% | 38.4% (Next-hop seçimi) |
| A2 - Kompakt komşu özeti | fuzzy_only | Wormhole | 0.0% | 0.0% | 0.0% | 89.4% (Tünel kullanımı) |
| A2 - Kompakt komşu özeti | fuzzy_only | Flooding | 0.0% | 0.0% | 0.0% | 86.1% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | fuzzy_only | DDoS | 0.0% | 0.0% | 0.0% | 85.9% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | mappo | Blackhole | 53.7% | 60.9% | 47.6% | 100.0% (Atılan pay) |
| A2 - Kompakt komşu özeti | mappo | Greyhole | 31.3% | 29.5% | 0.0% | 52.4% (Atılan pay) |
| A2 - Kompakt komşu özeti | mappo | Sinkhole | 19.8% | 14.0% | 3.2% | 47.9% (Next-hop seçimi) |
| A2 - Kompakt komşu özeti | mappo | Wormhole | 5.9% | 3.7% | 45.0% | 89.1% (Tünel kullanımı) |
| A2 - Kompakt komşu özeti | mappo | Flooding | 0.0% | 0.0% | 0.0% | 86.6% (Saldırı verisi teslimi) |
| A2 - Kompakt komşu özeti | mappo | DDoS | 0.0% | 0.0% | 0.0% | 89.2% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | fuzzy_only | Blackhole | 54.5% | 40.3% | 0.0% | 100.0% (Atılan pay) |
| A3 - Coğrafi ilerleme | fuzzy_only | Greyhole | 0.0% | 0.0% | 0.0% | 52.4% (Atılan pay) |
| A3 - Coğrafi ilerleme | fuzzy_only | Sinkhole | 0.0% | 0.0% | 0.0% | 44.1% (Next-hop seçimi) |
| A3 - Coğrafi ilerleme | fuzzy_only | Wormhole | 0.0% | 0.0% | 0.0% | 94.3% (Tünel kullanımı) |
| A3 - Coğrafi ilerleme | fuzzy_only | Flooding | 0.0% | 0.0% | 0.0% | 86.8% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | fuzzy_only | DDoS | 0.0% | 0.0% | 0.0% | 86.8% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | mappo | Blackhole | 78.3% | 65.1% | 0.0% | 100.0% (Atılan pay) |
| A3 - Coğrafi ilerleme | mappo | Greyhole | 0.0% | 0.0% | 2.8% | 50.8% (Atılan pay) |
| A3 - Coğrafi ilerleme | mappo | Sinkhole | 0.0% | 0.0% | 3.2% | 47.2% (Next-hop seçimi) |
| A3 - Coğrafi ilerleme | mappo | Wormhole | 0.0% | 0.0% | 0.0% | 90.1% (Tünel kullanımı) |
| A3 - Coğrafi ilerleme | mappo | Flooding | 0.0% | 0.0% | 0.0% | 86.8% (Saldırı verisi teslimi) |
| A3 - Coğrafi ilerleme | mappo | DDoS | 0.0% | 0.0% | 0.0% | 88.8% (Saldırı verisi teslimi) |




## Sonuçların yorumu

- Blackhole meşru PDR’yi altı hücrede 28,6%-76,1% aralığına düşürdü. Saldırgan düğüme ulaşan paketlerin düşürülme payı %100’dür. Security FIS risk F1 hücreye göre değişse de seçim yolunda sert next-hop engeli yoktur; yüksek F1 otomatik korunma anlamına gelmez.
- Greyhole, saldırgana yönlenen paketin yaklaşık yarısını düşürdü; meşru PDR 64,3%-83,2% oldu. FIS risk F1 hücrelerinin çoğunda düşük kaldı; ACK/PRR trust ve tutarlılık kanıtı iyileştirilmelidir.
- Sinkhole koşullarında saldırgan next-hop olarak 15,2%-47,9% aralığında seçildi; meşru PDR 88,5%-97,4% idi. FIS risk işaretlemesi çoğu hücrede sıfır veya düşük. Kod yolundaki rapor tutarlılığı yön/sahiplik sorunu nedeniyle bu bulgu tanısaldır.
- Wormhole koşulunda tünel kullanımı 79,2%-99,3% aralığındaydı; meşru PDR 89,4%-98,9% oldu. Yüksek PDR tespit başarısını göstermez. Tünel fiziksel radyo tüneli değil, graf overlay bağlantısıdır.
- Flooding’de meşru PDR 97,0%-98,5% seviyesinde kaldı; kontrol uygulama trafiği temiz tabana göre 108,5%-116,5% arttı. Belirgin etki PDR kaybından çok kontrol düzlemi overhead’idir.
- DDoS’ta meşru PDR 97,4%-99,6% iken kontrol trafiği temiz tabana göre 315,9%-328,4% arttı. A1, architecture.md akışına en doğrudan uyumlu referanstır; ancak bütün saldırılarda ölçüm tablosunun kazananı değildir. A2 ve A3 bazı koşullarda daha yüksek PDR verir. Üç tekrar aralığı ve deney sınırları nedeniyle tek saldırı sonucuyla genel kazanan ilan edilmemelidir.
- M2 saldırı matrisinde sabit kullanıldığı için bu rapor M1-M5 paketlerini saldırı dayanımı açısından kıyaslamaz. A1 + M2, SRS'de kontrol edilebilir başlangıç seçimi; A2 ve A3 ise alternatifler olarak tutulmalıdır.




## SRS için öneriler

| Karar | Öneri | Deneyin söylediği / kanıt sınırı |
|---|---|---|
| Referans mimari | A1, ana mimariye sadık çift Mamdani ve yerel karar | Mimari uyumu en yüksek; attack-matrix genel performans şampiyonu olduğu iddia edilmiyor |
| Metrik paketi | M2: PRR/RTT + queue EWMA | Bu saldırı matrisinde sabit kaldı; overhead ile link/kuyruk sinyalini dengeler |
| Komşu telemetrisi | Link PRR/ETX, RTT/yaş, queue EWMA, seq/version ve dar trust özeti | Ham geçmiş ve bütün düğüm telemetrisi taşımadan gerekli karar sinyalleri |
| Düğüm kodu | C++20; nihai kablosuz test ns-3 ile | Önceki dil testinde RSS/CPU açısından uygun; saldırı matrisi bu dilleri kıyaslamadı |
| MAPPO | Python/PyTorch offline eğitim; düğümde yerel aktör | SRS araç tercihi; bu saldırı testinde ölçülen RL uygulaması Node.js prototipidir |
| Taşıma/kayıt | UDP + sürümlü, boyutu sınırlı binary TLV beacon; JSONL deney kaydı | JSONL prototip/log içindir, üretim beacon overhead ölçümü değildir |
| Sonraki doğrulama | Risk için sert güvenlik maskesi, Sinkhole tutarlılık düzeltmesi, saldırı oran/seed/topoloji taraması, ns-3 | Docker UDP sonuçlarını kablosuz katmanda doğrular |




## Geçerlilik sınırları

PDR, hedef düğümde tekilleştirilmiş meşru teslim sayısının kaynakta oluşturulan meşru paket sayısına oranıdır. Tekrarlı ACK sayacı bazı koşullarda %100’ü aşabildiği için PDR hesabında değil, ek tanı verisi olarak tutuldu.

1. Ölçümler beş Linux UDP konteynerinde uygulama-katmanı emülasyonudur; 802.11 PHY/MAC, SINR/CBR, airtime, pasif watchdog, fiziksel mobilite, enerji ve radyo kanal rekabeti yoktur.
2. DDoS sınırlı uygulama trafiğidir; fiziksel kablosuz kanalı doyurmaz. Wormhole graf overlay'idir; fiziksel tünel değildir.
4. Security FIS riski bir analiz metriği olarak ölçülür; çalışan seçim yolunda sert saldırı engeli değildir. PDR, savunma sisteminin saldırıyı bloke ettiğini kanıtlamaz.
5. Sinkhole rapor tutarlılığı hesaplamasında bilinen yön/sahiplik sorunu vardır; sonuç o sınırlamayla okunmalıdır.
5. Her hücre üç tekrar içerir. Min-max tekrar aralığı verilmiştir; istatistiksel güven aralığı/anlamlılık testi yapılmamıştır.
6. M2 dışında metrik paketi test edilmedi. Kontrol B/s uygulama JSON baytıdır; 802.11 gerçek hava overhead'i değildir. UDP/IP için +28 bayt tahmini results JSON içindedir.




## Sonuçların yeniden üretilmesi

Ham düğüm kayıtları data/attack-*-node-*.jsonl içindedir. Tek koşu satırları results/attack_matrix_runs.csv; özetler results/attack_matrix_summary.csv ve results/attack_matrix_runs.json içindedir. Özet için npm run summarize:attacks; raporları üretmek için npm run report:attacks çalıştırın. Sonuç raporu özet JSON içinden üretilmiştir; her hücre üç tekrara dayanır.

