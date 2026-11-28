# Bulanık Mantık Aşamasına Kadar Mimari ve Teknoloji Karar Raporu

**Kapsam notu:** Bu rapor ilk fuzzy-only deneyleri belgelemektedir. MAPPO’nun sonradan eklendiği uçtan uca eğitim ve Docker UDP sonuçları için [MAPPO + Fuzzy tam sistem raporuna](mappo_fuzzy_tam_sistem_raporu.md) bakın. Aşağıdaki MAPPO “test dışı” ifadeleri bu raporun ilk deney kapsamını anlatır.

## 1. Karar özeti

Dillerin karşılaştırması ve güncel SRS teknoloji kararı için [Dil ve teknoloji karşılaştırma raporuna](dil_teknoloji_karsilastirma_raporu.md) bakın. Önceki Node.js odaklı karar, bu yeni C++/Python/Node.js deneyinden sonra güncellenmiştir.

`architecture.md` içindeki zorunlu bulanık mantık yapısını korumak için üç yeni yönlendirme varyantının **tamamına iki gerçek Mamdani bulanık çıkarım bloğu** eklendi: Güvenlik Risk Puanı ve Ağ Uygunluk Puanı. Bu kez karşılaştırılan seçeneklerden hiçbiri bulanık mantığın yerine geçmiyor. Varyantlar komşu verisinin saklanması ve hedefe ilerleme bilgisini kullanma biçimi bakımından ayrılıyor.

36 adet 20 saniyelik sanal düğüm koşusu tamamlandı: 3 mimari × M2–M5 metrik paketleri × 3 tekrar. Deney sonuçlarına göre ilk geliştirme için **Ana mimariye sadık Fuzzy+M2** önerilir. M2, canlı beacon/ACK verisinden ölçülen PRR/RTT ve her düğümün kendi uygulama kuyruğunu kullanır. Ana mimaride M2 ile pooled ACK teslim oranı **%96,63**, ortalama gecikme **3,217 ms**, kontrol verisi **121.755 bayt/koşu** oldu. M4, aynı mimaride teslimatı anlamlı ölçüde yükseltmedi (%96,59) ve kontrol ile durum yükünü artırdı.

Deneyde en yüksek teslimat **Coğrafi+M4** ile %98,85 oldu. Bununla birlikte konum verisi ana mimarinin zorunlu girdisi değil; bu seçenek koordinat yapılandırmasına dayanıyor ve ortalama 155.569 kontrol baytı/koşu kullandı. Dolayısıyla bu sonucu ana mimarinin yerine seçmek yerine, konum bilgisi varsa karşılaştırma seçeneği olarak tutmak daha uygun.

**Sınır:** Bu deney bulanık aşamayı ve rota adayı yolunu gerçek UDP düğümlerinde çalıştırdı; MAPPO/RL katmanı eklenmedi. Docker sanal köprüsü CBR, SINR, PHY hızı veya kablosuz pasif dinleme verisi sağlamıyor. Bunlar uydurulmadı; bu girdiler için ns-3 veya fiziksel Wi-Fi doğrulaması gerekir.

## 2. Ana mimariyle eşleşme

| `architecture.md` katmanı | Uygulama ve testteki karşılığı | Durum |
|---|---|---|
| 1. Yerel ölçüm/komşu tablosu | Gerçek UDP beacon/ACK, komşu PRR ve RTT, yerel kuyruk; M3–M5'te CPU/bellek, sıra boşluğu kararlılığı ve bayt sayaçları | Kısmen uygulandı; radyo PHY metrikleri yok |
| 2A. Güven/doğrulama | ACK başarısı/zaman aşımından Beta güveni; komşunun bildirdiği link kalitesi ile yerel sıra boşluğu ölçümünden rapor tutarlılığı; gözlem sayısından kanıt güveni | Bu kanıtlar uygulandı; saldırı ve Watchdog doğrulaması yapılmadı |
| 2B. Trafik kestirimi | Komşu kuyruğu için EWMA | Uygulandı; ARIMA/LSTM yok |
| 3A. Güvenlik bulanığı | Güven, tutarlılık, kanıt güveni ve PRR/RTT link bağlamı → risk | Gerçek Mamdani çıkarımı çalıştı |
| 3B. Ağ bulanığı | ETX/PRR türevi link kalitesi, kuyruk EWMA'sı ve ilerleme → uygunluk | Gerçek Mamdani çıkarımı çalıştı; CBR girdisi Docker'da ölçülemedi |
| 4. Rota keşfi/adayı | Gerçek UDP AODV benzeri keşif, erişilebilir rota adayları, döngü kontrolü ve fuzzy puanıyla seçim | Test edildi |
| 5. MAPPO/MARL | Gözlem/eylem/reward ile politika seçimi ve öğrenme | Bu testin dışında; uygulanmadı |

Bu nedenle üç varyant bulanık mantık aşamasına kadar aynı ana fikri kullanır; ancak orijinal mimarinin tüm radyo ölçümlerini veya sonraki MAPPO katmanını doğrulamaz. Güven katmanında kullanılan ACK/Beta göstergeleri benign sanal ağda ölçüldü; Blackhole/Greyhole saldırısı oluşturulmadı.

## 3. Üç bulanık mimari varyantı

1. **Ana mimariye sadık çift bulanık (fuzzy_main):** Güvenlik bulanığı ve ağ uygunluğu bulanığı; doğrudan komşu tablosu, EWMA kuyruk, Beta güven, tutarlılık ve rota ilerlemesiyle çalışır. Proje mimarinize en yakın seçenektir.
2. **Kompakt komşu özeti + çift bulanık (fuzzy_compact):** Aynı bulanık motor ve girdiler; komşu PRR/RTT/kuyruk değerleri yuvarlanmış ve sınırlı özet olarak tutulur. Tam telemetri geçmişi saklanmaz.
3. **Konum ilerlemeli çift bulanık (fuzzy_geo):** İki bulanık motoru korur; ağ uygunluk girdisine yapılandırılmış koordinatlardan hedefe doğru ilerlemeyi ekler. Konumlar gerçek GPS ölçümü değil, deney topolojisi yapılandırmasıdır.

Üçünde de aynı üyelik fonksiyonları, kural tabanı ve durulaştırma kullanıldı. Böylece mimari fark, bulanık mantığın bulunup bulunmaması değil; yerel durum temsili ve ilerleme bilgisidir.

## 4. Kullanılan gerçek bulanık çıkarım

`testbed/fuzzy-inference.js` Mamdani çıkarım uygular:

- Girdiler [0,1] aralığında üçgensel/yamuksal düşük, orta ve yüksek kümelere üyelik derecesiyle dönüştürülür.
- Kuralların öncülleri MIN ile birleştirilir; sonuç kümeleri MAX ile birleştirilir.
- Kesin risk ve uygunluk puanları ağırlık merkezi (centroid) ile durulaştırılır.
- Düşük kanıt güveni doğrudan “yüksek saldırı riski” sayılmaz; belirsizlik orta risk çıktısına yönelir.

**Güvenlik bulanığı:** Beta güveni, ölçüm raporu tutarlılığı, ACK/tutarlılık gözlem sayısından hesaplanan kanıt güveni ve RTT/PRR bağlantı bağlamı. Örneğin düşük güven + yeterli kanıt yüksek risk kuralını; yüksek güven + tutarlı rapor + iyi bağlantı düşük risk kuralını etkinleştirir.

**Ağ bulanığı:** ETX/PRR türevi link kalitesi, komşudan alınan kuyruk EWMA'sı ve rota/konum ilerlemesi. Düşük link kalitesi, yüksek kuyruk veya ilerleme olmaması uygunluğu azaltır; iyi link, düşük kuyruk ve hedefe ilerleme uygunluğu artırır.

Üç varyantın her birinde `fuzzyEvalCount` sıfırdan büyük olarak ham düğüm günlüklerine yazıldı; hedef düğüm next-hop seçmediği için onun çıkarım sayısının sıfır olması beklenir. Ayrıca bulanık çıktıların ortalamaları sonuç CSV'sinde tutulur.

## 5. Deney metrikleri

- **M2 (en küçük bulanık tabanı):** PRR/RTT + yerel uygulama kuyruğu.
- **M3:** M2 + süreç CPU ve cgroup bellek telemetrisi.
- **M4:** M3 + beacon sıra boşluklarından ölçülen link kararlılığı.
- **M5:** M4 + kümülatif uygulama veri baytları.

M3–M5 alanlarının bazıları bulanık kural girdisi değil; telemetri ve ek kontrol yükünün maliyetini de karşılaştırmak için taşındı. Özellikle M5'in bayt sayaçları mevcut FIS kararına yeni bir girdi sağlamıyor. Her metrik ekinin karar kalitesini artırıp artırmadığı ve kontrol/state maliyeti ayrı değerlendirilmelidir.

## 6. 36 koşunun sonuçları

Pooled PDR, üç tekrar boyunca kaynak ACK sayısının üretilen paket sayısına oranıdır. Gecikme ve p95, üç 20 saniyelik koşunun ortalamasıdır. Kontrol baytları, beş düğümün gerçek UDP kontrol datagramı uygulama yüküdür; IP/UDP başlığı dahil değildir. Durum baytı tüm düğümlerde komşu tablosu, güven/link durumu, rota ve geçici yinelenen-paket kayıtlarının serileştirilmiş anlık toplamıdır.

| Mimari | Metrik | Pooled PDR | Ort. gecikme (ms) | Ortalama koşu p95 (ms) | Kontrol baytı/koşu | Toplam yerel durum (B) | Ort. güven riski | Ort. ağ uygunluğu |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ana Fuzzy | M2 | %96,63 | 3,217 | 6,000 | 121.755 | 6.005 | 0,167 | 0,735 |
| Ana Fuzzy | M3 | %96,25 | 5,000 | 8,333 | 143.893 | 6.178 | 0,168 | 0,734 |
| Ana Fuzzy | M4 | %96,59 | 3,503 | 6,667 | 156.728 | 7.303 | 0,175 | 0,733 |
| Ana Fuzzy | M5 | %92,37 | 3,152 | 6,667 | 167.045 | 7.820 | 0,199 | 0,730 |
| Kompakt Fuzzy | M2 | %96,65 | 3,386 | 6,333 | 122.394 | 6.423 | 0,163 | 0,734 |
| Kompakt Fuzzy | M3 | %93,58 | 3,316 | 6,333 | 143.413 | 6.559 | 0,189 | 0,731 |
| Kompakt Fuzzy | M4 | %96,65 | 3,249 | 6,667 | 156.658 | 6.687 | 0,162 | 0,734 |
| Kompakt Fuzzy | M5 | %91,85 | 3,349 | 6,000 | 166.386 | 6.605 | 0,190 | 0,728 |
| Coğrafi Fuzzy | M2 | %93,87 | 3,518 | 6,667 | 120.485 | 6.579 | 0,186 | 0,555 |
| Coğrafi Fuzzy | M3 | %94,57 | 3,413 | 6,333 | 143.102 | 7.304 | 0,188 | 0,555 |
| **Coğrafi Fuzzy** | **M4** | **%98,85** | **3,396** | **6,667** | **155.569** | **7.400** | **0,162** | **0,560** |
| Coğrafi Fuzzy | M5 | %87,83 | 3,308 | 6,333 | 166.218 | 7.807 | 0,218 | 0,549 |

Üç tekrar az olduğu için bunlar küçük bir kontrollü ağın gözlenen ortalamalarıdır; genellenebilir başarı veya istatistiksel üstünlük kanıtı değildir. Örneğin M5 bazı koşullarda teslimatı düşürürken kontrol trafiğini artırdı. Daha fazla metrik otomatik olarak daha iyi yönlendirme demek değildir.

### Sonuçların yorumu

- Projeyle en uyumlu başlangıç **Ana Fuzzy + M2**: ana mimari doğrultusunda güvenlik ve ağ bulanıklarıyla çalışır, M2'nin yalın PRR/RTT/kuyruk ölçümlerini kullanır. M2'den M4'e geçiş ana varyantta PDR'yi artırmamış; kontrol verisini koşu başına yaklaşık %28,7, toplam durum boyutunu yaklaşık %21,6 artırmıştır.
- Düşük saklama maliyeti hedeflenirken Kompakt Fuzzy+M2 de karşılaştırma seçeneği olarak kalabilir; bu deneyde PDR'si ana M2 ile hemen hemen aynıydı (%96,65'e karşı %96,63). Ancak ölçülen toplam yerel durum bu koşulda kompakt varyantta daha düşük çıkmadı; bu yüzden “kompakt kesin daha az bellek kullanır” sonucuna varılamaz.
- Yalnızca teslimat oranı ve koordinat bilgisinin bulunduğu senaryoda Coğrafi Fuzzy+M4 en yüksek sonucu verdi. Buna karşılık ana mimariden farklı bir konum varsayımı yapar ve M2'ye göre daha fazla kontrol verisi taşır.
- M3'teki CPU/bellek, M5'teki toplam bayt sayaçları mevcut bulanık kurallarda karar girdisi olarak kullanılmadı. Bunlar ana mimaride ölçülmesi düşünülebilecek bilgiler olsa da bu deney, bulanık kararın bunlardan fayda sağladığını göstermiyor.

## 7. Teknoloji kararı

Önceki sürümde Node.js ve JSON, yalnızca o sırada geliştirilmiş prototipe dayanarak önerilmişti; C/C++ veya Python ile karşılaştırma yapılmamıştı. Sonraki kontrollü dil testinde aynı beş düğümlü UDP ve Ana Fuzzy+M2 akışı Node.js 24, Python 3.12 ve C++20 ile çalıştırıldı. Dokuz 20 saniyelik koşunun ölçümleri ve sınırlamaları [dil/teknoloji raporunda](dil_teknoloji_karsilastirma_raporu.md) verilmiştir.

### Güncel SRS önerisi

- **Düğüm ajanı ve Mamdani çıkarımı: C++20.** Testte ortalama RSS 11,31 MiB, 20 saniyelik koşu başına CPU süresi 0,929 saniye oldu. Bu küçük deneyde en düşük bellek ve CPU tüketimi C++'taydı.
- **MAPPO/RL eğitimi ve çevrimdışı analiz: Python.** Python düğüm prototipi test edildi; MAPPO/PyTorch eğitimi test edilmedi. Bu nedenle Python seçimi RL ekosistemi için tasarım önerisidir, ölçülmüş eğitim sonucu değildir.
- **Node.js:** hızlı prototipleme, deney otomasyonu veya yardımcı araçlarda kullanılabilir. Bu testte en düşük gecikmeyi (2,112 ms) verdi, ancak daha yüksek süreç belleği (ortalama 61,59 MiB) kullandı.
- **UDP taşıma:** testte gerçek UDP soketleri kullanıldı. SRS'de düğümler arası mesajlar için sürümlü, kompakt ikili bir şema tanımlanmalı ve hedef yükte ölçülmelidir.
- **JSON Lines ve CSV:** yalnızca deney kayıtları ve sonuç tabloları için. JSON, düğümler arası kontrol paket biçimi olarak bu testte kullanılmadı ve önerilmiyor.
- **Docker Compose:** tekrarlanabilir sanal düğüm testleri için. Kablosuz CBR/SINR/PHY ve hareket doğrulaması için sonraki aşamada ns-3 veya fiziksel Wi-Fi gerekir.

Üç tekrar ve farklı efektif paket üretim oranları kesin performans üstünlüğü kanıtlamaz. C++ önerisi ilk uygulama/ölçüm kararıdır; hedef donanımda, sabit offered-load ve daha çok tekrar altında doğrulanmalıdır.
## 8. Önerilen geliştirme sırası

1. Ana mimaride yerel PRR/RTT, komşu özeti, yerel kuyruk ve EWMA'yı kararlı hale getirin.
2. **İlk aday olarak Ana Fuzzy+M2** kullanın; iki FIS bloğunun üyelik kümeleri ve kurallarını SRS'de tanımlayın ve denetleyici birim örnekleriyle doğrulayın.
3. Güven/rapor tutarlılığı için kötü niyetli olmayan kayıp ile saldırı kaynaklı düşürmeyi ayıran ns-3 veya kontrollü fiziksel test senaryoları oluşturun. Bu Docker matrisi saldırı tespiti doğrulaması değildir.
4. Ölçülebilen CBR/PHY girdilerini uygun kablosuz deney ortamında ekleyip ağ bulanığını tekrar ölçün.
5. Sonraki aşamada MAPPO gözlem/eylem maskesini fuzzy risk ve uygunluk çıktılarına bağlayın. Reward içinde PDR, gecikme, kayıp, kontrol yükü ve güvenlik hedeflerinin etkisini ayrı test edin. Bu rapordaki deney MAPPO eğitmedi veya karşılaştırmadı.

## 9. Yeniden üretim ve dosyalar

- Üç varyantın tamamı için çalıştırıcı: `testbed/run-fuzzy-matrix.ps1`.
- Gerçek Mamdani modülü: `testbed/fuzzy-inference.js`.
- Test düğüm ajanı: `testbed/node.js`.
- 36 koşunun birer satırlık özeti: `data/fuzzy_matrix_runs.csv`.
- 12 mimari/metrik toplu sonucu: `data/fuzzy_architecture_summary.csv`.
- Ham ölçümler: `data/fuzzy-*-node-*.jsonl`.
- Mimari varyantları ve metriklerin açıklaması: `architectures/architecture-options.md`.
- Deney sınırları: `testbed/README.md`.

## 10. Sonraki güvenlik doğrulaması

Üç Fuzzy mimariyi Fuzzy-only ve MAPPO politikalarıyla saldırı altında test eden ek matrisin ayrıntılı sonuçları [saldırı karar raporunda](saldiri_matrisi_srs_mimari_karari.md) bulunur. İlk Fuzzy/M2-M5 sonuçlarıyla karıştırılmamalıdır: saldırı matrisi yalnızca M2 kullanır ve Docker UDP uygulama emülasyonudur.
