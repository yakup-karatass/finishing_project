# Bulanık Mantık Aşamasına Kadar Uyumlu Mimari Varyantları

Bu üç varyantın **tamamında** iki gerçek Mamdani bulanık çıkarım bloğu bulunur: Güvenlik Risk Puanı ve Ağ Uygunluk Puanı. Varyantlar bulanık mantığın bulunup bulunmamasına göre değil; düğümün hangi yerel/komşu bilgisini tuttuğu ve hedef ilerlemesini nasıl hesapladığına göre ayrılır. Bu belge ilk fuzzy-only karşılaştırmanın tanımını korur. Üç varyanta MAPPO eklenen sonraki uçtan uca deney ve sınırları [tam sistem raporunda](../reports/mappo_fuzzy_tam_sistem_raporu.md) yer alır.

## Ortak ana mimari akışı

1. Yerel ölçüm ve doğrudan komşu tablosu.
2. Güven kanıtı (Beta güncellemesi, ölçüm güveni ve rapor tutarlılığı) ve trafik/kuyruk EWMA'sı.
3. Gerçek bulanık çıkarım: güven girdilerinden risk; bağlantı, tahmini kuyruk ve ilerleme girdilerinden ağ uygunluğu.
4. AODV benzeri keşifle geçerli aday next-hop'ları belirleme; döngü ve hop sınırı denetimi.
5. İlk karşılaştırmada test burada durmuştur. Sonraki MAPPO prototipi bu sınırın üstüne eklenip ayrı test edilmiştir.

## Varyant A — Ana mimariye sadık çift bulanık katman

Komşu başına PRR/RTT, kuyruk EWMA'sı, Beta güven durumu, rapor tutarlılığı ve kanıt güveni tutar. Güvenlik bulanığı komşu risk puanını, ağ bulanığı next-hop uygunluğunu hesaplar. Keşif ve döngü kontrolünden gelen adaylarla bulanık çıktılar ilişkilendirilir. Bu, `architecture.md` için ana prototip varyantıdır.

## Varyant B — Kompakt komşu özeti + çift bulanık katman

Aynı iki bulanık çıkarım sistemini kullanır; ancak doğrudan komşu başına yuvarlanmış PRR/RTT, kuyruk EWMA'sı, güven/kanıt özeti ve son-görülme bilgisi dışında geçmiş tutmaz. Komşu raporları düşük çözünürlüklü ve zaman aşımına bağlıdır. Amaç, bulanık karar başarısı ile mesaj/durum maliyetini karşılaştırmaktır.

## Varyant C — Konum ilerlemeli + çift bulanık katman

Aynı güvenlik ve ağ bulanığına ek olarak, komşu koordinatlarından hedefe doğru coğrafi ilerlemeyi girdi olarak kullanır. İlerleme, ağ bulanığının suitability girdisidir; erişilemeyen komşular rota keşfiyle elenir. Koordinatlar bu sanal deneyde yapılandırılmış topoloji verisidir; fiziksel konum ölçümü değildir.

## Metrik karşılaştırması

- **M2:** Gerçek beacon/ACK PRR ve RTT + yerel uygulama gönderim kuyruğu. Bulanık test için asgari paket.
- **M3:** M2 + gerçek süreç CPU ve cgroup bellek telemetrisi.
- **M4:** M3 + beacon sıra boşluklarından ölçülen bağlantı kararlılığı.
- **M5:** M4 + kümülatif uygulama veri bayt sayaçları.

Tüm varyantlarda güven girdileri PRR/ACK kanıtlarından hesaplanan Beta güveni, gerçek ölçümlerden rapor tutarlılığı ve gözlem sayısından kanıt güvenidir. Ağ bulanığı gerçek PRR/ETX türevi bağlantı kalitesi, komşunun raporladığı kuyruk EWMA'sı ve rota/konum ilerlemesini kullanır.

## Radyo ölçümlerinin sınırı

Docker UDP köprüsü gerçek Linux süreç ve soket ölçümü sağlar ancak **CBR, SINR, PHY hızı veya havadan pasif Watchdog gözlemi sağlamaz**. Bu nedenle bu girdiler Docker deneyinde uydurulmaz. Fuzzy network bloğunun test edilen sürümü ETX/PRR, kuyruk ve ilerlemeyi kullanır; CBR olmaması raporda açıkça belirtilmelidir. Tam radyo girdileri için ns-3 veya fiziksel Wi-Fi deneyine ihtiyaç vardır.

## Test kodundaki gerçek bulanık çıkarım

`testbed/fuzzy-inference.js`, üçgen/yamuk üyelik kümeleri, MIN bağlaç, MAX birleştirme ve ağırlık merkezi (centroid) durulaştırma kullanan Mamdani motorudur. Aynı üyelik fonksiyonu ve açık kural tabanı üç varyantta da çağrılır. Girdi değerleri düğümlerdeki gerçek UDP/beacon/ACK ve süreç ölçümlerinden türetilir. Birim kontrollerinde iyi ve kötü örnekler farklı risk/uygunluk çıktısı üretmiştir; performans sonuçları tam Docker matrisi bitmeden raporlanmamalıdır.
