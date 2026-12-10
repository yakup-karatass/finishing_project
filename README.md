# MANET / Kablosuz Ağlarda Güvenli Dinamik Yönlendirme

Bu çalışma alanı, bitirme projesinin ana mimarisindeki güvenlik farkındalıklı dinamik yönlendirmeyi, **rota keşfi ve aday next-hop seçimi aşamasına kadar** sanal düğümler üzerinde incelemek için hazırlanmıştır. Proje, komşu düğümün ihtiyaç duyulan özet bilgilerini kullanıp gereksiz telemetri ve kontrol trafiği oluşturmamayı hedefler.

> Depoda üç fuzzy varyantına eklenmiş deneysel bir MAPPO next-hop prototipi vardır. Doğrusal, parametre paylaşan aktör ve merkezi critic eğitilir; JSON modelleri canlı UDP düğümlerinde next-hop ve kaynak düzeyi seçer. İlk modelde kaynak seviyesi yüksek eyleme yığılmıştı; ödül dengesi değiştirilip eğitim uzatıldıktan sonra simülasyon ve Docker testlerinde üç kaynak seviyesi de seçildi. Performans mimariye bağlı ve radyo katmanı doğrulaması değildir. Tam değerlendirme [MAPPO + Fuzzy raporundadır](reports/mappo_fuzzy_tam_sistem_raporu.md).

## Mimari akış

Beş sanal düğüm UDP beacon/ACK mesajlarıyla komşularını gözler. Her düğüm doğrudan ölçümler ve sınırlı komşu özetleri üzerinden PRR/RTT, kuyruk EWMA'sı, güven ve rapor tutarlılığı gibi girdileri günceller. İki ayrı Mamdani bulanık çıkarım bloğu güvenlik riskini ve ağ uygunluğunu hesaplar. Dördüncü aşamada rota keşfi aday next-hop'ları bulur; adaylar döngü kontrolü ve bulanık puanlarla değerlendirilir.

Ana mimariyle uyumlu üç varyant karşılaştırılır. Her varyantta aynı iki Mamdani bloğu, üyelik kümeleri, min-max kural birleştirmesi ve centroid durulaştırması bulunur:

| Varyant | Farkı |
|---|---|
| `fuzzy_main` | Ana mimariye yakın komşu durumu, EWMA kuyruk ve rota ilerleme girdileri |
| `fuzzy_compact` | Komşu durumunu sınırlı/yuvarlanmış özetlerle saklama yaklaşımı |
| `fuzzy_geo` | Yapılandırılmış koordinatlardan hedefe ilerleme bilgisini kullanma |

Dört metrik paketi karşılaştırmada kullanılır: M2 (PRR/RTT ve kuyruk), M3 (M2 + CPU/bellek), M4 (M3 + beacon sıra boşluğu/link kararlılığı), M5 (M4 + uygulama bayt sayaçları). M3–M5'teki her ek alan fuzzy kararına yeni bir girdi değildir; ek telemetri ve kontrol yükünün maliyetini incelemek için tutulur.

## Diller ve bağımlılıklar

- **C++20:** düşük kaynaklı düğüm ajanı adayı; Docker imajında `g++ -O2` ile derlenir.
- **Python 3.12:** ayrı UDP düğüm uygulaması ve sonraki MAPPO/RL eğitim/analiz araçları için aday. Mevcut Python düğümü yalnızca standart kütüphaneyi kullanır.
- **Node.js 24:** düğüm prototipi, Mamdani çıkarım kodu, sonuç özetleme ve doğrulama araçları.
- **Docker Desktop + Docker Compose:** Linux konteynerlerinden oluşan beş düğümlü deney ağı.
- **PowerShell 5.1+:** deney matrislerini başlatan Windows betikleri.

Python tarafında şu an pip ile kurulacak üçüncü taraf bağımlılık yoktur. Bu nedenle [requirements.txt](requirements.txt) bunu açıkça belirtir. Düğüm uygulamalarının Python/C++ çalışma zamanları Docker imajlarının içinde kurulur; yerel bilgisayara Python veya C++ derleyici kurmak dil matrisi için gerekmez. Node.js, özetleme/doğrulama komutları için yerel makinede bulunmalıdır.

## Başlarken

### Gerekenler

1. Windows 10/11, PowerShell 5.1 veya üstü.
2. Docker Desktop kurulmuş ve **Linux engine** çalışır durumda.
3. Node.js 24 ve npm (CSV özetleme ve kontrol komutları için).
4. İlk çalıştırmada `node:24-alpine`, `python:3.12-alpine` ve C++ derleme imajları için internet erişimi.

Docker Desktop'ı açıp Engine çalışır hale geldikten sonra depo kökünde PowerShell kullanın. İlk çalıştırmada Compose imajları indirip/derlediği için birkaç dakika sürebilir.

### Mimari ve metrik matrisi

Varsayılan komut üç bulanık varyant × M2–M5 × üç tekrar = 36 adet 20 saniyelik koşuyu başlatır:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-fuzzy-matrix.ps1
node .\testbed\summarize-fuzzy.js
node .\testbed\validate-fuzzy.js
```

Hızlı deneme için tek varyant, tek metrik ve kısa süre seçilebilir:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-fuzzy-matrix.ps1 -RunSeconds 5 -Repeats 1 -Architectures fuzzy_main -MetricSets M2
```

Parametreler: `-RunSeconds`, `-Repeats`, `-RatePps`, `-Architectures` ve `-MetricSets`. Çalıştırıcı yalnızca kendisinin başlattığı Compose projesini kapatır.

### Diller arası karşılaştırma

Ana mimariye yakın `fuzzy_main + M2` akışını üç dilde de çalıştırmak için:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-language-matrix.ps1 -Language all -RunSeconds 20 -Repeats 3
npm run summarize:language
```

Tek dili seçmek için `-Language nodejs`, `-Language python` veya `-Language cpp` verilebilir. Bu akış her tekrarda beş düğümden özet gelmesini bekler.

### MAPPO eğitimi ve canlı test

Üç fuzzy varyantı için MAPPO aktörlerini eğitin, stochastic ortamda Fuzzy-only ile karşılaştırın ve beş UDP düğümünde test edin:

```powershell
npm run train:mappo
npm run evaluate:mappo
npm run test:mappo:live -- -Architecture all -RunSeconds 20 -Repeats 3
npm run summarize:mappo:live
```

Eğitim kısa denemeleri için `MAPPO_UPDATES`, `MAPPO_EPISODES_PER_UPDATE` ve `MAPPO_PACKETS_PER_EPISODE` ortam değişkenlerini düşürün. Canlı test Docker Desktop Linux Engine gerektirir. Eğitim simülatörü yapılandırılmış stochastic varsayımlar kullanır; canlı UDP koşuları ayrı veri olarak raporlanır.

### JavaScript kontrolü

```powershell
npm run check
npm run validate:fuzzy
```

`npm run check` JavaScript dosyalarının sözdizimini denetler. Son doğrulanmış fuzzy matrisi `validate:fuzzy` ile 36 koşu, 12 mimari/metrik hücresi ve Mamdani değerlendirme kayıtları açısından kontrol edilir.

## Sonuç dosyaları

Deney çalıştırıcıları ham düğüm olaylarını `data/` altına JSON Lines (`.jsonl`) biçiminde yazar. Özetleyiciler şu tabloları oluşturur:

- `data/fuzzy_matrix_runs.csv`: bulanık matrisin her koşusu.
- `data/fuzzy_architecture_summary.csv`: mimari/metrik başına toplu sonuç.
- `data/language_matrix_runs.csv`: C++/Python/Node.js dil koşuları.
- `data/language_summary.csv`: diller için toplu ölçümler.
- `data/summary.csv`: genel sanal düğüm koşusu özeti.

Kontrol/veri baytları UDP uygulama yükü sayaçlarıdır; IP/UDP başlıklarını içermez. PDR ACK'lerle hesaplanır. Süreç RSS/CPU, fuzzy skorları, komşu PRR/RTT, kuyruk ve gecikme ölçümleri raporlara göre yorumlanmalıdır. JSONL ham ölçümleri ve CSV sonuçları deney kanıtı olduğu için depoda tutulur; yalnızca geçici Compose/konsol günlükleri ignore edilir.

## Önemli deney sınırları

Docker bridge gerçek Linux ağ yığınını ve UDP soketlerini sağlar, ancak IEEE 802.11 PHY/MAC, kablosuz parazit, kanal kullanım oranı (CBR), SINR, PHY veri hızı, fiziksel hareketlilik veya havadan pasif watchdog dinlemesi üretmez. Koordinatlar ve bağlantı grafiği yapılandırılmış test girdileridir. Bu nedenle sonuçlar **canlı UDP sanal düğüm emülasyonu** olarak raporlanmalıdır.

Eski MAPPO canlı matrisi temiz ağ koşullarıydı. Üç mimarinin Blackhole, Greyhole, Sinkhole, Wormhole, Flooding ve DDoS altındaki ayrı Docker UDP sonuçları [saldırı karar raporunda](reports/saldiri_matrisi_srs_mimari_karari.md) bulunur. Bu emülasyon PHY/MAC kablosuz doğrulaması değildir.

## Depo yapısı

```text
MANET-Lab/      ns-3.47 deney platformu (Python + C++), testler ve senaryolar
MANET-Lab/results/
  ns3_native_20261127/   SDD'deki ns-3 sonuçlarının ham kayıtları
  ns3_metrics_20261210/  Veri, başarı ölçütü ve özgünlük testleri (betikler + sonuçlar)
src/, testbed/  Bulanık mantık ve MAPPO kodu, Docker UDP test ortamı
models/         Eğitilmiş modeller
data/, results/ Docker deneylerinin ham ölçümleri ve özetleri
reports/        Bütün raporlar (PDF, Word, Markdown)
reports/sdd_gorseller/   SDD şekilleri ve grafikleri
reports/kaynak/          Raporların kaynak dosyaları
architecture.md, architectures/   Mimari tanımları
```

Güncel raporlar: [veri, ölçüt ve özgünlük raporu](reports/Danisman_Raporu_Veri_Olcut_Ozgunluk.pdf), [danışman toplantı raporu](reports/Danisman_Toplanti_Raporu.pdf), [SDD](reports/SDD_Son_Surum_imzasiz.pdf). İmza içeren belgeler bu herkese açık depoda tutulmaz.

Saldırı matrisi ve danışman raporu için [saldırı karar raporuna](reports/saldiri_matrisi_srs_mimari_karari.md) bakın. Tamamlanmış koşu kayıtlarından yeniden üretmek için npm run summarize:attacks, ardından npm run report:attacks çalıştırın. Sonuçlar Docker UDP uygulama emülasyonudur; fiziksel kablosuz güvenlik doğrulaması değildir.
