# Dil ve teknoloji karşılaştırma raporu: Mamdani bulanık yönlendirme prototipi

**Tarih:** 4 Kasım 2026 (son güncelleme)

**Amaç:** `architecture.md` ile uyumlu bulanık karar ve rota adayı aşamasını aynı sanal ağ koşullarında Node.js, Python ve C++ ile karşılaştırıp SRS için uygulanabilir teknoloji kararını vermek.

## 1. Yönetici özeti

Önceki teknoloji kararında Node.js ve JSON öne çıkarılmıştı; bunun nedeni o aşamadaki uygulamanın Node.js ile geliştirilmiş olmasıydı. Bu, diller arası performans karşılaştırması değildi. Bu raporda aynı beş düğümlü UDP deneyinde Mamdani bulanık çıkarımını Node.js, Python ve C++ ile uygulayıp karşılaştırdım.

**SRS için öneri: C++ düğüm çalışma zamanı ve bulanık çıkarım; Python MAPPO/RL eğitimi, deney analizi ve çevrimdışı model geliştirme.** Dağıtık düğümlerde düşük gecikme ve kaynak kullanımı önceliklidir; bu küçük deneyde C++ bellek ve CPU açısından en verimli sonucu verdi. Python ise ilerideki öğrenme katmanı için uygun geliştirme ortamı adayıdır. Testte MAPPO/PyTorch eğitimi çalıştırılmadığından Python’ın RL eğitimindeki uygunluğu ölçüm sonucu değil, araç ekosistemine göre SRS tasarım önerisidir.

Node.js, prototip ve deney otomasyonu için kullanılabilir; bu ölçekte gecikmesi en düşük olsa da düğüm başına bellek kullanımı C++ ve Python’dan belirgin biçimde yüksekti. **JSON, düğümler arası telsiz kontrol protokolü olarak önerilmiyor.** JSON Lines yalnızca deney günlüğü/ölçüm kaydı için kullanıldı. Düğümler arası mesaj biçimi SRS’de sürümlü, boyutu sınırlı ve ikili bir şema olarak (ör. sabit alanlar ve TLV) tanımlanmalı; ikili şema bu deneyde ayrıca karşılaştırılmadı.

### Nihai teknoloji tercihi

| Sorumluluk | Tercih | Kararın dayanağı |
|---|---|---|
| Dağıtık düğüm ajanı, UDP ve Mamdani FIS | **C++20** | Üç dil deneyinde en düşük ortalama RSS (11,31 MiB) ve CPU zamanı (0,929 s/20 s koşu); düşük kaynaklı düğüm için en uygun ölçülen aday. Ortalama gecikmede Node.js daha hızlı çıktı. |
| MAPPO/RL eğitimi ve çevrimdışı analiz | **Python + PyTorch (hedef tercih)** | PyTorch eğitimi bu deneyde ölçülmedi. Python tercihi, öğrenme ekosistemi ve eğitim/analiz araçlarına dayalı SRS kararıdır; performans sonucu gibi sunulmamalıdır. MAPPO PoC’si JavaScript ile eğitildi. |
| Düğümler arası taşıma | UDP | Beş Linux düğümünde gerçek UDP soketleri denendi. |
| Kontrol mesajı biçimi | Sürümlü, sınırlı boyutlu ikili TLV/sabit alan şeması | **Öneridir, test sonucu değildir.** Dil karşılaştırmasında kısa ASCII mesaj, mevcut Node.js düğümünde JSON mesajı kullanıldı; ikili şema ölçülmedi. |
| Deney günlüğü ve analiz | JSONL + CSV | Ham ölçüm ve okunabilir analiz çıktısı için kullanıldı; ağ kontrol paketi biçimi değildir. |
| Sanal ağ | Docker Compose; sonraki kablosuz doğrulama için ns-3/fiziksel Wi-Fi | Docker, Linux UDP davranışını test etti; kablosuz PHY/MAC’i modellemedi. |

**SRS için kısa ifade:** “Düğüm başına komşu tablosu, rota keşfi ve Mamdani FIS C++20 ile; MAPPO politika eğitimi ve deney analizi Python/PyTorch ile geliştirilecektir. Düğümler UDP üzerinden sürümlü ve sınırlı boyutlu ikili kontrol mesajları alışverişi yapacaktır. JSONL/CSV yalnızca deney kayıtlarında kullanılacaktır. C++ düğüm ile Python’da eğitilmiş politikanın entegrasyonu ve ikili mesaj biçimi sonraki prototipte ölçülecektir.”

## 2. Deney tasarımı

- Docker Compose içinde aynı mantıksal topolojiye bağlı beş Linux konteyneri: zincir/yan bağlantılar üzerinden gerçek UDP soketleri ve Linux ağ yığını.
- Her dil için 20 saniyelik üç tekrar; toplam dokuz tamamlanmış koşu.
- Her düğümde aynı ana mimariyle uyumlu `fuzzy_main` davranışı, M2 metrikleri (PRR/RTT ve yerel/komşu kuyruk özeti) ve iki Mamdani çıkarım bloğu: güvenlik riski ve ağ uygunluğu.
- Aynı kural/üyelik tanımı ve min-max çıkarımı ile centroid durulaştırması kullanıldı. Eşit test girdilerindeki Python ve C++ çıktıları Node.js referansıyla kayan nokta toleransı içinde eşleşti.
- Düğüm mesajları karşılaştırma için aynı kısa ASCII ayraçlı biçimde gönderildi. Günlükler JSONL olarak kaydedildi.
- Deney kapsayıcıları: Node.js 24 Alpine, Python 3.12 Alpine, C++20 (`g++ -O2`, Alpine 3.21 üzerinde derleme). Çalıştırma ve derleme Docker imajlarında yapıldı.

### Sonuç tabloları

**Teslimat ve gecikme**

| Dil | Tekrar | Üretilen paket | ACK / PDR | Ort. uçtan uca gecikme | Koşuların ort. p95 |
|---|---:|---:|---:|---:|---:|
| C++20 | 3 | 274 | 264 / %96,35 | 3,543 ms | 4,00 ms |
| Node.js 24 | 3 | 286 | 259 / %90,56 | **2,112 ms** | 4,00 ms |
| Python 3.12 | 3 | 259 | 255 / **%98,46** | 7,310 ms | 9,67 ms |

**Kaynak ve mesaj yükü**

| Dil | Kontrol baytı/koşu | Veri baytı/koşu | Fuzzy değerlendirme/koşu | Ortalama / en yüksek RSS | CPU süresi/koşu |
|---|---:|---:|---:|---:|---:|
| C++20 | 43.920 B | 8.310 B | 269 | 11,31 / 11,64 MiB | 0,929 s |
| Node.js 24 | 42.885 B | 8.291 B | 268 | 61,59 / 63,38 MiB | 0,970 s |
| Python 3.12 | 36.298 B | 13.014 B | 257 | 15,78 / 15,91 MiB | 3,008 s |

PDR, üç koşuda toplam ACK/üretilen paket olarak hesaplandı. RSS değerleri Docker içindeki süreç ölçümlerinin ortalamasıdır. Bayt sayaçları uygulama UDP yükünü ifade eder; IP/UDP başlıklarını içermez.

### Deneylerin her biri neyi gösterdi?

| Deney | Düzenek | Gösterdiği | Göstermediği |
|---|---|---|---|
| Mamdani çıktılarının diller arası eşleştirilmesi | Aynı FIS girdilerinin Node.js, Python ve C++ çıktıları karşılaştırıldı | İki Mamdani bloğunun üyelik/kural/çıkarım uygulamaları verilen test girdilerinde birbiriyle uyumlu çalışabiliyor | Paket kaybı, rota kalitesi veya hangi dilin ağda daha iyi olduğunu tek başına göstermez |
| Beş düğümlü dil çalışma zamanı matrisi | Her dilde üç adet 20 sn Docker UDP koşusu; toplam dokuz koşu | Bu prototipte C++ kaynak verimliliği, Node.js gecikmesi, Python uygulama davranışının ölçümünü verdi | Yalnız üç tekrar ve eşit olmayan efektif paket sayısı nedeniyle dilleri kesin PDR sıralamasına koymaz; fiziksel kablosuz performansı ölçmez |
| Fuzzy M2–M5 metrik matrisi | 3 mimari × 4 metrik paketi × 3 tekrar = 36 koşu; Mamdani çıkarımı açık | M2 başlangıç için düşük telemetri tabanı; ek CPU/bellek, stabilite ve sayaç alanlarının bu deneyde FIS kararına açık faydası gösterilmedi | CBR/SINR/PHY girdisini test etmedi; MAPPO eğitmedi. Ayrıntılı fuzzy sonuçları ana karar raporundadır |
| MAPPO eğitim ve stochastic değerlendirme | Üç mimari için MAPPO, her politika/mimari başına 2.000 bölüm ve 40.000 paket | Uzun eğitimden sonra kaynak eylemlerinin tek seviyeye çökmesi giderildi; simülatörde PDR az miktarda arttı, gecikme de arttı | Simülatör fiziksel veri replay’i değildir; enerji katsayısı joule ölçümü değildir |
| MAPPO + Fuzzy Docker canlı matrisi | Beş UDP düğümü, mimari/politika başına üç adet 20 sn tekrar | Ana varyantta PDR tabana çok yakın ve gecikme daha düşük; kompakt ve coğrafi sonuçları farklı yönlerde değişti | MAPPO’nun genel üstünlüğünü, gerçek radyo kanalını, gerçek enerji/airtime’ı veya saldırı tespitini ispatlamaz |

MAPPO ve üç mimarinin son sonuçları [tam sistem raporunda](mappo_fuzzy_tam_sistem_raporu.md) bulunur. Buradaki C++/Python/Node.js dil tablosu MAPPO/PyTorch eğitimini değil, Mamdani yönlendirme düğüm prototipini karşılaştırır.

## 3. Sonuçların doğru yorumu

- **C++20:** En düşük RSS ve en düşük toplam CPU süresi. Gecikmesi Node.js’den yüksek, Python’dan düşük. Düşük kaynaklı düğüm ajanı ve sık çalışan yönlendirme/FIS döngüsü için en güçlü ölçüm sonucu.
- **Node.js 24:** En düşük ortalama gecikme ve yaklaşık C++ ile benzer CPU süresi. Bu deneyde RSS yaklaşık 63 MiB oldu; bellek kısıtlı düğümlerde dezavantaj olabilir.
- **Python 3.12:** En yüksek ham PDR, ancak en az paket üretti (259; C++ 274, Node.js 286). Daha düşük efektif üretim yükü ve daha uzun çalışma gecikmesi nedeniyle PDR farkı doğrudan dilin yönlendirmeyi daha iyi yaptığı anlamına gelmez. Aynı sabit offered-load altında tekrar test edilmelidir. Python’da yorumlanan Mamdani centroid döngüsü CPU’yu daha fazla kullandı.
- Her dilde yalnızca üç tekrar, küçük ve sabit bir beş düğüm topolojisi kullanıldı. Ölçümler mühendislik prototipi için karşılaştırmadır; genellenebilir performans veya istatistiksel üstünlük kanıtı değildir.
- Aynı FIS vektör çıktıları ve aynı amaçlanan mesaj alanları karşılaştırıldı; uygulama çalışma süreleri farklı olduğundan zamanlayıcı yükü ve paket üretim sayıları aynı kalmadı.

## 4. Mimari ve ana `architecture.md` uyumu

Bu karşılaştırma daha önceki üç bulanık mimari varyantının yerini almaz. Dil karşılaştırması, ana mimariye en yakın **fuzzy_main + M2** akışını seçerek çalışma zamanı dilini izole etmeye çalıştı. Her üç uygulamada da güvenlik riski bulanığı ile ağ uygunluğu bulanığı gerçek Mamdani çıkarımı yaptı; yalnızca eşik tabanlı düz bir skor kullanılmadı. Süreç rota keşfi/aday next-hop aşamasında durur; MAPPO/MARL karar politikası ve öğrenme bu koşuların parçası değildir.

Dil karşılaştırma deneyi CBR, SINR, PHY hızı, radyo kanal çakışması, hareket veya havadan pasif Watchdog ölçmedi ve trust katmanını saldırgan düğümlerle sınamadı. Sonraki kontrollü saldırı matrisinin uygulama düzeyi sonuçları [ayrı karar raporundadır](saldiri_matrisi_srs_mimari_karari.md); bu da radyo düzeyi doğrulama değildir.

## 5. SRS teknoloji kararı

| Katman | SRS önerisi | Gerekçe ve ölçüm durumu |
|---|---|---|
| Dağıtık düğüm ajanı | **C++20** | Bu deneyde en düşük bellek (ortalama 11,31 MiB) ve CPU (0,929 s/20 s koşu); UDP soketleri ve FIS çalıştı. Gerçek hedef donanımda tekrar ölçülmeli. |
| Güvenlik ve ağ Mamdani FIS | İlk sürümde C++20 çalışma zamanı; kurallar/üyelik parametreleri ayrı yapılandırma | C++ uygulaması aynı golden vektörleri verdi ve düşük kaynak ölçtü. FIS kuralları test vektörleriyle dil bağımsız doğrulanmalı. |
| MAPPO/RL eğitim ve analiz | **Python** (PyTorch tabanlı eğitim aracı SRS’de aday) | Python deney düğümü çalıştı, ancak bu çalışma PyTorch, MAPPO veya öğrenme süresini ölçmedi. Eğitim/yayın/çıkarım ayrımı gereksinimlerde açık yazılmalı; C++ düğümün eylem seçimine model aktarımı sonraki prototipte doğrulanmalı. |
| Düğümler arası taşıma | UDP; SRS’de sürümlü kompakt ikili mesaj şeması | Testte UDP gerçek soketlerle kullanıldı. Mevcut test ASCII ayraçlı mesaj kullandı; TLV/sabit alan biçimi performans testinden geçmedi. Güvenlik için mesaj kimlik doğrulaması/tekrar koruması ayrıca tanımlanmalı. |
| Günlük ve deney çıktısı | JSON Lines (JSONL), analizde CSV | İnsan tarafından incelenebilir ve ham ölçüm kaydı olarak yeterli. JSONL, ağın kontrol paketi biçimi değildir. |
| Sanal test/CI | Docker Compose + PowerShell; ns-3 sonraki radyo doğrulaması | Üç Linux çalışma zamanı tekrarlanabilir beş düğümlü UDP ağına kuruldu. Docker PHY/radyo simülasyonu değildir. |
| Prototip/arayüz | Node.js opsiyonel | Bu çalışmada hızlı deney kodu ve düşük gecikme gösterdi; son gömülü ajan için gerekli olduğu yönünde kanıt yok. |

**SRS’ye yazılacak kısa karar:** “Düğüm başına rota keşfi, yerel/komşu durum özeti ve iki Mamdani bulanık çıkarım bloğu C++20 ile geliştirilecektir. MAPPO politikasının eğitimi ve deney analizi Python ile yürütülecektir. Düğüm içi kontrol mesajları UDP üzerinden sürümlü kompakt ikili şemayla taşınacak; JSON Lines yalnızca deney günlüklerinde kullanılacaktır. Bu ikili şema, hedef donanım ve sabit paket yükü altında sonraki doğrulama testinden geçirilecektir.”

## 6. Kısıtlar ve sonraki doğrulama

1. Aynı sabit trafik üretim oranında (offered-load) daha fazla tekrar ve farklı düğüm sayılarıyla diller arası testi tekrarlayın; CPU yükünden bağımsız PDR/iyi veri oranı ölçün.
2. Hedef Raspberry Pi/mini bilgisayar veya gerçek düğüm donanımında RSS, CPU, kuyruk, paket kaybı ve pil/enerji ölçümü yapın.
3. UDP test mesajından sabit başlıklı TLV/ikili şemaya geçip bant yükünü, kodlama maliyetini ve sürüm uyumluluğunu ölçün.
4. FIS kurallarını paylaşılan test vektörleriyle C++ ve Python’da doğrulayın; kural tabanını mimari raporundaki bulanık girdilerle izlenebilir tutun.
5. MAPPO eğitim/çıkarım prototipini Python’da ayrı ölçün. Politika düğümde çalışacaksa C++ çıkarım kitaplığı, ONNX veya başka aktarım yolu gerçek hedefte ayrıca karşılaştırılsın; bu rapor bunlar arasında karar vermiyor.
6. Saldırı tespiti, hareket, CBR/SINR/PHY ve kablosuz kanal sonuçları için kontrollü ns-3 veya fiziksel Wi-Fi senaryoları ekleyin.

## 7. Yeniden üretim ve dosyalar

- Çalıştırıcı: `testbed/run-language-matrix.ps1` (ör. `-Language all -RunSeconds 20 -Repeats 3`).
- Compose: `testbed/docker-compose-crosslang.yml`; Dockerfile: `testbed/Dockerfile.crosslang`.
- Uygulamalar: `testbed/node-crosslang.js`, `testbed/python-node.py`, `testbed/cpp-node.cpp`.
- Ham düğüm JSONL, konsol ve Compose kayıtları: `data/lang-*-M2-*-20261103-*`.
- Tek koşu tablosu: `data/language_matrix_runs.csv`; toplu özet: `data/language_summary.csv`.
- Ana bulanık mimari raporu: `reports/turkce_karar_raporu.md`; varyant tanımları: `architectures/architecture-options.md`.

## Saldırı testlerinin teknoloji kapsamı

Sonraki saldırı matrisi Node.js 24 UDP düğümleri ve Docker Compose ile çalıştırılmıştır; bu matris C++20/Python/PyTorch dillerini veya ns-3’ü karşılaştırmamıştır. Saldırı bazında sonuçlar ve SRS teknoloji kararı [saldırı karar raporunda](saldiri_matrisi_srs_mimari_karari.md) yer alır. Teknoloji karşılaştırmasının önceki ölçümleri ayrı deneydir.
