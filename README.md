# MANET / Kablosuz Ağlarda Güvenli Dinamik Yönlendirme

Bu çalışma alanı, bitirme projesinin ana mimarisindeki güvenlik farkındalıklı dinamik yönlendirmeyi, **rota keşfi ve aday next-hop seçimi aşamasına kadar** sanal düğümler üzerinde incelemek için hazırlanmıştır. Proje, komşu düğümün ihtiyaç duyulan özet bilgilerini kullanıp gereksiz telemetri ve kontrol trafiği oluşturmamayı hedefler.

> Bu depo tam MAPPO/RL sistemi veya kablosuz PHY simülatörü değildir. Üç düğüm uygulaması gerçek UDP soketleriyle Linux ağ yığınında çalışır; Docker ağı kablosuz radyo koşullarını modellemez. MAPPO eğitimi/çıkarımı ve gerçek CBR, SINR, PHY, hareket, kanal çakışması ile saldırgan düğüm deneyleri bu testlerin kapsamı dışındadır.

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

Bu deneylerde gerçek saldırgan/blackhole düğümleri ve MAPPO eğitimi yoktur. Saldırı tespiti, radyo fiziği ve MARL iddiaları için kontrollü ns-3 veya fiziksel Wi-Fi deneyleri ve ayrı RL deneyleri gereklidir. Dil karşılaştırmasının ayrıntıları ve SRS teknoloji önerisi [Türkçe dil/teknoloji raporunda](reports/dil_teknoloji_karsilastirma_raporu.md), mimari karşılaştırma [karar raporunda](reports/turkce_karar_raporu.md) açıklanır.

## Depo yapısı

```text
architectures/  Mimari varyant tanımları
data/           Ham ölçümler ve CSV sonuçları
 reports/        Türkçe karar ve teknoloji raporları
 testbed/        Düğüm uygulamaları, Docker tanımları ve çalıştırıcılar
 architecture.md Ana proje mimarisi
 requirements.txt Python bağımlılık bildirimi (şu anda stdlib)
```
