# Fuzzy MANET Rota Kesfi Icin Teknoloji Karari ve SRS Hazirligi

> **Guncelleme:** Bu belge ilk SRS taslağıdır. Güncel test kararı ve Mamdani bulanık kullanan üç mimarinin sonuçları `reports/turkce_karar_raporu.md` içindedir. Önceki ETX/weighted-score karşılaştırması bu yeni mimari kararının yerine geçmez. İlk benchmarkın sentetik sonuçları ampirik değildir.

## Karar ozeti

Projenin ilk tesliminde canli node-metric karsilastirmasi icin **Docker Linux containerlari ve Node.js UDP ajanlari** kullanilmaktadir. Bunlar gercek sanal node islem/iletisim verisi toplar; ancak kablosuz PHY/MAC'i modellemez. Radyo davranisi hakkinda sonuc icin sonraki asamada **C++/ns-3** onerilir.

Danismanin kisiti su sekilde uygulanir: bir dugum tum agin veya komsularinin tum ham verisini toplamaz. Her dugum yalnizca dogrudan komsulari icin sabit boyutlu saglik ozeti tutar; bu ozet zaman asimina ugrar. Rota kesfi hedefe erisilebilirlik bilgisini tasir, fakat next-hop karari yalnizca taze tek-atlamali kayitlar ve yerel guven kanitlari ile verilir.

## PDF ve mimariden anlasilan kapsam

Literatur calismasi MANET ortaminda guvenlik, degisen trafik, bulanık degerlendirme ve daha sonraki asamada MARL ile kaynak tahsisini birlestirmeyi onerir. Blackhole/Greyhole davranisinin normal kablosuz kayip, girisim ve tikanikliktan ayrilmasi temel problemdir. Mimari dosyasi bu fikri yedi katmana ayirir. Bu teslimde yalnizca asagidaki kisimlar uygulanmistir:

1. Yerel olcum ve komsu tablosu.
2. Watchdog/2ACK tabanli kanit ve Beta trust ile EWMA trafik kestirimi.
3. Security Fuzzy Risk ve Network Fuzzy Suitability.
4. AODV-benzeri erisilebilirlik filtresi ile aday next-hop listesi.

MAPPO, gercek veri iletimi, cok yollu trafik bolusturme ve kaynak tahsisi bilerek kapsam disidir.

## Onerilen veri siniri

Her dugum komsu `j` icin asagidaki yerel kaydi tutar. `trust(j)` sadece dugumun kendi watchdog/2ACK gozleminden uretilir; komsunun iddia ettigi trust degeri kabul edilmez. Bu, kotu niyetli rapor zehirlemesini azaltir.

| Alan | Sahibi | Nerede kullanilir | Paylasim |
|---|---|---|---|
| ETX/ETT, PHY rate, SINR | i-j baglantisi | uygunluk, baglanti baglami | kuantalanmis ozet |
| anlik kuyruk ve EWMA tahmini | dugum i | tikaniklik tahmini | kuantalanmis ozet |
| Channel Busy Ratio | dugum i | girisim/yuk | kuantalanmis ozet |
| Beta alpha/beta, 2ACK sonucu | gozlemci dugum | guven/risk | ham olarak paylasilmaz |
| sequence, age, TTL | ileti/protokol | bayat veriyi eleme | ozet basligi |
| RREQ/RREP hedef erisilebilirligi | rota kesfi | aday eylem maskesi | sadece gerektiginde |

V1 icin 22 baytlik sabit bir health-vector hedeflenir: kimlik ve sira numarasi, yas/TTL, kuantalanmis ETX/ETT, SINR/PHY sinifi, kuyruk/EWMA kuyruk, CBR, durum bayraklari ve kisa butunluk etiketi. Mesajdaki alanlar 8-bit veya 16-bit sabit nokta olmalidir; float ve JSON radyo mesaji olmamalidir. Guven karari icin ham watchdog izi, paket gecmisi veya diger komsularin listesi yayilmaz.

Onerilen tetikleme kuralı: periyodik beacon (or. 1 s) **ve** ancak metrik esigi anlamli degisirse olay-tetiklemeli guncelleme. Her kayit 3 beacon doneminden sonra gecersiz sayilir. Bu sayede "daha cok bilgi" yerine tazelik ve sinirli boyut kontrol edilir.

## Aday secim mantigi

RREQ/RREP hedefe dogru ilerleyebilecek komsulari bulur. Bir komsu aday olabilmek icin (i) kaydi taze olmali, (ii) hedefe atlama sayisini azaltmali, (iii) `securityRisk <= 0.45`, (iv) `networkSuitability >= 0.38` kosullarini saglamalidir. Esikler sabit sonuc olarak degil, ilk ns-3 kalibrasyonunda degistirilecek deney parametreleri olarak ele alinmalidir.

Bu belgedeki ağırlıklı formüller ilk taslakta kullanılmıştı; gerçek bulanık çıkarım değildir ve güncel test motoru olarak kullanılmamalıdır. Üç güncel varyantta `testbed/fuzzy-inference.js` içindeki Mamdani üyelik kümeleri, min-max kural değerlendirmesi ve centroid durulaştırması kullanılır. Docker CBR ölçemediği için mevcut ağ bulanığı ETX/PRR kalitesi, kuyruk ve ilerleme girdileriyle denenmiştir; CBR eklenmesi ns-3 veya fiziksel kablosuz test gerektirir. RL/MAPPO sonraki aşamadır.

## Onceki sentetik prototip (kaldirildi, ampirik sonuc degildir)

Ilk iterasyonda `src/manet_step4_prototype.js` deterministik ayrik-zamanli bir graph modeli kullanmisti. Bu dosya kaldirilmistir; olusturdugu veriler gercek ag olcumunu temsil etmedigi icin mevcut teknoloji kararinda kullanilmaz.

| Bicim | Bir komsu ilaninin boyutu | Anlami |
|---|---:|---|
| Compact health vector | 22 B | V1 icin gerekli kuantalanmis durum ozeti |
| Full diagnostic record | 132 B | Karsilastirma tabani; ayrintili komsu durumu |

Onceki `results/step4_benchmark.json` sayilari model icinde uretilmis yuk, kayip ve hareketlilik degerlerine dayaniyordu. Bunlar gercek agdan veya sanal dugumlerden toplanmamistir. Bu nedenle olcu, basari orani veya performans kaniti degildir; yalnizca eski kod yolunun tekrarlanabilir oldugunu gosteren bir yazilim kontroludur.

Guncel kod denetimi:

```powershell
npm.cmd run check
```

`npm.cmd` kullanimi bu Windows ortamindaki PowerShell execution-policy kisitindan dolayidir.

## Denenen teknolojiler ve secim

| Teknoloji | Deneme/inceleme | Sonuc |
|---|---|---|
| Node.js 24, UDP + Docker Compose | Üç Mamdani bulanık varyantında, M2–M5 ve üç tekrar ile toplam 36 beş düğümlü koşu tamamlandı. | Hızlı, denetlenebilir canlı sanal düğüm prototipi; radyo simülasyonu değil |
| Python | Ortamda calistirilabilir Python yoktu | Bu teslimde kullanilmadi; ns-3 deneylerini calistirma/CSV analizi icin sonraki asamada uygundur |
| C/C++ | Ortamda C/C++ derleyicisi yoktu | Bu teslimde derlenmedi; asıl simulatör olarak ns-3 C++ onerilir |
| ns-3 | Bu makinada kurulu degil, bu nedenle calistirilmadi | Kablosuz MANET PHY/MAC dogrulamasi icin hedef deney platformu |

JavaScript'i nihai kablosuz ag implementasyonu olarak secmek dogru olmaz. ns-3, IEEE 802.11 PHY/MAC davranisi, kayip, interferans, hareketlilik ve AODV tabani icin model saglar. C++ ile yeni `NeighborHealthHeader`, watchdog/2ACK izleyicisi, Beta-trust tablosu, EWMA ve AODV candidate filter eklenmelidir. Python, ns-3 calistirma betikleri, parametre taramasi, CSV/Parquet analizi ve grafikler icin kullanilmalidir.

## SRS icin onerilen teknoloji yiginı

| Katman | Secim | Gerekce |
|---|---|---|
| Simulasyon | ns-3, C++ | MANET, Wi-Fi, hareketlilik, AODV, FlowMonitor |
| Protokol mantigi | C++ (ns-3 module/application) | paket basligi, zamanlama, gercekci olay modeli |
| Deney otomasyonu | Python 3.11+ | seed ve parametre matrisi, tekrar, CSV isleme |
| Veri ciktisi | CSV (V1), Parquet (buyuk kosular) | denetlenebilir ve kolay analiz |
| Grafik/istatistik | pandas, matplotlib/seaborn | guven araligi ve karsilastirma |
| Konfigurasyon | YAML/JSON, surum kontrollu | ayni deneyin tekrar uretimi |
| ML sonraki asama | PyTorch + RLlib veya temiz MAPPO kodu | CTDE egitimi, dagitik yurutme |

## Fonksiyonel gereksinimler

- FR-01: Dugum, dogrudan komsulari icin TTL'li health kaydi tutar.
- FR-02: Her kayit ETX/ETT, SINR/PHY, kuyruk, EWMA kuyruk ve CBR'yi kuantalanmis bicimde tutar.
- FR-03: Watchdog ve secili 2ACK kanitlari komsu-basina Beta trust gunceller.
- FR-04: Rota kesfi yalnizca hedefe ilerleyen komsulari aday yapar; dongu/hop-limit kurali uygular.
- FR-05: Security risk ve network suitability esigi action mask uygular.
- FR-06: Sistem her secim ve reddetme icin metrik anlik goruntusu ve nedeni loglar.

## Fonksiyonel olmayan gereksinimler

- NFR-01: V1 kontrol ozeti 22 B hedefini asmamalidir (MAC/PHY cerceve ustbilgisi haric).
- NFR-02: Bayat komsu bilgisi en fazla 3 beacon donemi kullanilabilir.
- NFR-03: Tum deneyler seed, parametre dosyasi ve ns-3 surumu ile tekrarlanabilir olmalidir.
- NFR-04: Her senaryo en az 20 farkli seed ile calistirilmali; ortalama ile %95 guven araligi raporlanmalidir.
- NFR-05: Guven mekanizmasi sadece paket kaybini saldiri olarak etiketlememelidir; link/CBR/kuyruk baglami karar kaydinda bulunmalidir.

## Ilk ns-3 deney matrisi

| Degisken | Degerler |
|---|---|
| Dugum sayisi | 25, 50, 100 |
| Hiz | 0, 1-5, 5-15 m/s |
| Trafik yukü | dusuk, orta, yuksek; CBR ve bursty UDP |
| Kotu niyetli dugum | %0, %5, %10, Blackhole ve Greyhole |
| Beacon araligi | 0.5, 1, 2 s |
| Kayit TTL | 2, 3, 5 beacon |
| Karsilastirma | AODV; AODV + compact olcum; AODV + trust; AODV + fuzzy gate |

Olcutler: PDR, goodput, ortalama/p95 gecikme, jitter, rota kesif basarisi, yanlis pozitif/negatif guvenlik tespiti, kontrol byte/paket sayisi, aday sayisi ve enerji modeli etkinse enerji/tuketim. "Full state" yalnizca ust sinir referansi olmalidir; uygulanabilir dagitik protokol secenegi olarak sunulmamalidir.

## Sonraki 10 gun

1. Gun 1-2: ns-3 kurulumu, temel AODV ve 25 dugumluk dogrulama.
2. Gun 3: `NeighborHealthHeader` ve TTL tablosu; compact/full kontrol yukunun olcumu.
3. Gun 4: EWMA kuyruk ve CBR/ETX olcumu.
4. Gun 5: Watchdog + Beta trust; normal kayip ile Blackhole ayrimi.
5. Gun 6: Fuzzy kural tabani, esik taramasi ve aday maskesi.
6. Gun 7-8: Deney matrisi, 20 seed, CSV ve guven araliklari.
7. Gun 9: SRS diyagrami, veri sozlugu, tehdit modeli ve kabul kriterleri.
8. Gun 10: Sonuc tablolari, sinirliliklar ve MARL sonraki faz plani.

## Sinirliliklar

Docker prototipi gerçek UDP uçtan uca veri/ACK iletimi ve Linux süreç ölçümleri yapar; ancak gerçek 802.11 MAC/PHY, CBR, SINR, PHY hızı, pasif kablosuz Watchdog, 2ACK güvenliği, kriptografik doğrulama veya fiziksel hareketlilik sağlamaz. Bu nedenle ölçümler yalnızca beş düğümlü sanal ağdaki karar ve yük karşılaştırmasıdır; radyo davranışı iddiası değildir. Saldırı tespiti ve MAPPO/RL de bu testte doğrulanmadı.
