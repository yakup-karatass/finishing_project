# Stabilite deneyi planı (16 Aralık 2026, sonuçlardan ÖNCE yazıldı)

Hedef: 24 Aralık'a kadar tek algoritma seçmek ve hocaya kısa PDF rapor vermek.

## Adaylar
`fz` yalnız Fuzzy · `fm` eski Fuzzy-MAPPO · `rl` RL'i etkin Fuzzy-MAPPO (27 kurallı ANFIS) · `ai` hafızalı Fuzzy-MAPPO (GRU; girdilerinde Mamdani risk ve uygunluk vardır, MAPPO ile eğitilir).
Kontroller: `rl0` eğitimsiz RL · `ainf` bulanık girdileri kapatılmış AI (bulanık mantık gerekli mi?) · `aodv` (yalnız saldırısız).

## Eğitim (v2)
5 tohum x (rl, ai) + 3 tohum ainf. Her biri tam 140 tur. Hareketli (5 m/s'ye kadar) ve hafif grayhole (%20+) eğitim dağılımına eklendi.
Eğitim topolojisi 10000+, seçim 5000+, değerlendirme 101+ (ilk deneyde kullanılan 1-20 tekrar kullanılmaz).

## Testler
| Takım | İçerik |
|---|---|
| `stab` | 50 düğüm, 20 yerleşim, 9 koşul: sabit/hareketli 1-3-5 m/s, blackhole, grayhole %50 ve %25, saldırısız; bütün tohumlar |
| `olcek` | 100 ve 200 düğüm, blackhole ve hafif grayhole, sabit ve hareketli |
| `uzun` | 400 düğüm, köşeden köşeye akış (yaklaşık 14-19+ atlama), özel ns-3 derlemesi (yol 64 düğüm, ömür 40 s) |
| `gecikme` | Kararı yapay olarak 0/1/2/4 s geciktir: yavaş kalmanın bedeli |

## Ölçüler
Saldırı altında teslim (apdr), kaçış süresi, tespit oranı ve süresi, yanlış alarm, rota değişimi, gecikme, enerji/bit.

## Seçim kuralı
1. Ön koşul: saldırısız ağda Fuzzy'ye göre kayıp en çok 1 puan.
2. Ana ölçü: `stab` saldırı koşullarında ortalama apdr. Her yöntem **en kötü eğitim tohumuyla** temsil edilir.
3. Destek ölçüler: en kötü %10'luk dilim, çöküş oranı (apdr < %20), tohumlar arası standart sapma, en kötü koşul.
4. Birinci ile ikinci arasındaki eşleşmiş farkın %95 güven aralığı (yerleşim kümeli) sıfırı içeriyorsa daha basit olan seçilir.
5. Sonuç beklenenin tersi çıksa da kural değişmez.

## Değişiklik 1 (16 Aralık 2026, 09:55, yeni modellerin hiçbir sonucu görülmeden)
Rapor 17 Aralık'a istendi ve bilgisayar yalnız gece açık kalabiliyor. Seçim kuralı AYNI; yalnız kapsam küçüldü:
- Eğitim: 3 tohum x (rl, ai), her biri 80 tur (5 ve 140 yerine; ilk gecenin doğrulama eğrileri 60-80 turda düzleşti). Zaman kalırsa `ainf` 1 tohum.
- `stab`: 12 yerleşim (20 yerine). Yerleşimler 201+ (101, duman testinde eski modellerle görüldü).
- `uzun`: 100 düğüm, köşeden köşeye (400 yerine; 400 düğümde tek koşu yaklaşık 20 dakika).
- `olcek`: 100 düğüm 4 koşul, 200 düğüm yalnız hareketli blackhole ve hafif grayhole.
- Saldırganlar her yerleşimde rastgele yeniden seçilir; bir yerleşimde bütün yöntemler aynı saldırganlarla yarışır.

## Değişiklik 2 (16 Aralık 2026, 16:55; `stab` sürerken, yeni modellerin test sonuçlarına bakılmadan)
Seçim kuralı ve adaylar AYNI. Aşağıdakiler ek deneydir; ana seçimi değiştirmez.

1. **AODV referansı** (`aodv_attack.py`): `stab` saldırı koşulları, aynı yerleşim, saldırgan ve tohumlar. Aday değildir. Saldırgan paketi sessizce düşürür, sahte rota ilan etmez.
2. **Saldırgan tespiti** (`tespit.py`): Alarm katmanı yönlendirme kararını değiştirmez. Bütün yöntemler (fz, fm, rl, ai) aynı kurallarla ayarlanır.
   - Ayar yalnız 20000+ (öğrenme) ve 21000+ (eşik) yerleşimlerinde yapılır; test 301-312'de bir kez yapılır.
   - Eşik kuralı: eşik yerleşimlerinde dürüst düğüm yanlış alarmı en çok %5 iken en yüksek tespit.
   - Ana ölçü: en az 10 veri paketi almış saldırganların, en az bir dürüst düğümce işaretlenen oranı. Yanında her zaman: bütün saldırganlara göre oran, yanlış alarm, doğruluk, dengeli doğruluk, süre.
   - Hiç trafik almayan saldırgan paket düşürmemiştir; pasif gözlemle bulunamaz. Bu sınır raporda yazılır.
3. **Hafif grayhole** (`karma`): yeni bir karma yönlendirme denemesi. Kanıt zayıfken bulanık puan, kanıt güçlüyken AI puanı ağır basar. Tek parametresi 21000+ yerleşimlerinde seçilir, 301-312'de bir kez sınanır. Fuzzy'ye denk veya üstün çıkmazsa öyle yazılır.

## Değişiklik 3 (16 Aralık 2026, 18:00; test yerleşimlerinden önce. Bakılan veri: 20000 numaralı öğrenme yerleşimi ve 21000'de tek bir `karma@0.85` deneme koşusu)
- `karma` adaylarına alarmlı yönlendirme eklendi: biriktirmeli test (SPRT) bir komşuda eşiği aşarsa o komşu 10 saniye aday olmaz (başka komşu varsa). Taban olarak bulanık puan (`fz+h`), Fuzzy-MAPPO (`rl+h`) veya AI (`ai+h`), eşik h = 5 veya 15.
- Adaylar: k = 0, 0.85, 1 ve fz+5, fz+15, rl+5, rl+15, ai+5, ai+15. Seçim kuralı aynı: 21000+ yerleşimlerinde en iyi hafif grayhole teslimi, blackhole'da AI'dan en çok 2 puan düşük. Seçilen tek aday 301-312'de bir kez sınanır. Ana seçimi (PLAN, "Seçim kuralı") değiştirmez.
- Bağımsız kod incelemesinden sonra tespit ölçüsü sıkılaştırıldı: saldırıdan önce yanan alarm tespit sayılmaz; yalnız dürüst gözlemcinin saldırı sırasında verdiği paketler kanıt sayılır.

## Değişiklik 4: bağımsız doğrulama (16 Aralık 2026, 23:52; `stab` sonuçları GÖRÜLDÜKTEN sonra, yeni yerleşimlerde tek koşu yapılmadan)
**Neden:** `stab` sonucunda en kötü tohumlar arasındaki ai - rl farkı +3,9 puan, %95 GA [-0,7, +8,2]. Seçim kuralı bu yüzden `rl` diyor. Bu karar geçerli kalır ve raporda yazılır. Fark gerçek mi sorusu yeni veriyle sınanır.
- Yerleşimler: 401-424 (24 adet, daha önce hiçbir eğitim, ayar veya testte kullanılmadı). Koşullar: `stab`ın 7 saldırı koşulu.
- Yöntemler: `fz` ve `stab`ta en kötü çıkan tohumlar: `rl@3`, `ai@1`. Toplam 504 koşu.
- Ana ölçü: koşullar üzerinden ortalama apdr farkı `ai@1 - rl@3`, yerleşim kümeli %95 güven aralığı, yalnız yeni 24 yerleşim (eski 12 ile birleştirilmez).
- Karar: aralığın alt sınırı sıfırın üstündeyse son öneri Hafızalı Fuzzy-MAPPO (`ai`) olur. Değilse ilk seçim (`rl`) kalır.
- Destek: `ai@1 - fz`, `rl@3 - fz`. Kararı değiştirmez.
- Tek sefer yapılır. Yerleşim sonradan eklenmez. 24 yerleşim tamamlanmazsa sonuç "eksik" diye yazılır ve karar değiştirmez.
- Sıra (17 Aralık 00:10): `olcek`, `ainf` eğitiminden önce koşar; gece sınırı 10:00. İçerik değişmedi.

## Değişiklik 5: 2024 makalesinin koşulları (17 Aralık 2026; bu koşullarda tek koşu yapılmadan yazıldı)
Amaç: Yazdanypoor ve ark. 2024 (10.3390/app14177982) ile aynı yazılı koşullarda kendi teslim oranımızı ölçmek. Yöntem seçimini değiştirmez; modeller yeniden eğitilmez ve ayarlanmaz.
- Makalede yazan: 50-100 düğüm, 1000x1000 m, rastgele yerleşim, random waypoint 1-20 m/s, rastgele çiftler, 512 bayt / 0,1 s, %5-10-20 saldırgan, kara delik her paketi düşürür, teslim = alınan / gönderilen.
- Makalede yazmayan, bizim VARSAYIM: 250 m menzil, 5 akış, gri delik %50, saldırı trafik boyunca sürer, saldırgan uç düğüm olmaz. Uçlar süzülmez (kopuk veya dürüst yolsuz çift olabilir).
- Radyo modelimiz 80 m için ayarlı. Uzunluk ve hızlar 80/250 ile çarpılır (320x320 m, 0,32-6,4 m/s); atlama sayısı ve bağ ömrü aynı kalır. Trafik 1000 s yerine 60 s.
- Yerleşimler 501-512 (düğüm sayısı sırayla 50, 75, 100). Yöntemler: `fz`, `rl@1`, `ai@1` (doğrulama seçimi, `olcek` ile aynı), referans `aodv`.
- Ana ölçü: saldırgan oranları üzerinden ortalama teslim; kara delik, gri delik, saldırısız ayrı. Yalnız bütün koşulları tamamlanan yerleşimler sayılır, %95 GA yerleşim kümeli.
- Makalenin sayıları (hibrit 88 / 87 / 97, DSR 78 / 79 / 93) aynı tabloda verilir. Makale yöntemi bizim benzeticimizde koşmadığı için üstünlük iddiası yazılmaz. AODV'nin DSR sayılarına yakınlığı yalnız zorluk göstergesidir.
- Süre ölçümü 29001+ deneme yerleşimlerinde yapılır; varsayımlar sonuç görülünce değiştirilmez.
- Teknik düzeltme (17 Aralık 10:15; hiçbir teslim sonucuna bakılmadan): bellek dolduğu için 2 AODV koşusu zaman aşımına uğradı. Benzetici bekleme sınırı 30 s'den 600 s'ye çıktı, büyük ağlarda aynı anda daha az koşu çalışır. Benzetim içeriği aynı; düşen koşular yeniden çalışır.
- Teknik düzeltme 2 (17 Aralık 11:55; teslim sonucuna bakılmadan): tek bir AODV koşusu 75 düğümde 2,1 GB bellek kullanıyor ve 11:34'te sistem belleği tükendi. Koşular artık sabit sayıda değil, beklenen bellek toplamı bütçeye sığdıkça başlar. Benzetim içeriği aynı.
- Kapsam değişikliği (17 Aralık 12:05; teslim sonucuna bakılmadan): 100 düğümde tek bir AODV koşusu 5,5 GB'ı geçti ve 8 GB'lık ortama sığmıyor. AODV (yalnız referans) 50 ve 75 düğümlü yerleşimlerde koşar; farklar ortak yerleşimlerde hesaplanır. `fz`, `rl@1`, `ai@1` için plan aynı. Toplam 336 yerine 308 koşu.

## Değişiklik 6 (17 Aralık 2026, 12:20, fx'in hiçbir test sonucu görülmeden; aynı gün ekibin Değişiklik 5'iyle birleşirken 6 olarak numaralandı)
Bitirme çalışmasının yöntemi Fuzzy + MAPPO'dur; GRU'lu model (`ai`) yalnız denemeydi ve karşılaştırmadan çıkarıldı.
Yeni aday `fx` (Fuzzy-MAPPO v3): hafızasız iki aşamalı eğitilebilir bulanık aktör. 1. aşama 16 TSK kuralıyla güven, kesinlik,
uzun dönem kötü kanıt payı ve sönümlenen en yüksek güvensizlikten risk üretir. 2. aşama 27 kuralla risk x uygunluk x ilerleme puanlar.
Öğrenilen bir histerezis terimi iyi olan mevcut komşuyu korur. Uzun dönem kanıt klasik bir sayaçtır (20 s yarı ömür), sinir ağı hafızası değildir.
Eğitim `rl` ile aynı: aynı senaryo dağılımı, 80 tur, tohum 1-3, MAPPO + karşı-olgusal terim.

Ortam: macOS üzerinde derlenen ns-3.47 (Ubuntu ikilisiyle bire bir aynı sayıları vermeyebilir). Bu yüzden bütün yöntemler aynı makinede yeniden koşulur;
`rl` için Ubuntu'da eğitilen `stabilite_20261217/models/rl_{1,2,3}` ağırlıkları kullanılır.

Test (`fx_test.py`): 24 yeni yerleşim (501-524; eğitim, ayar ve önceki testlerde kullanılmadı), 50 düğüm, yedi saldırı koşulu
(sabit kara delik, sabit gri delik %50 ve %25, 1/3/5 m/s kara delik, 3 m/s gri delik %25) ve iki saldırısız koşul (sabit, 3 m/s).
Yöntemler: fz, rl@1-3, fx@1-3, fx0@1 (eğitimsiz fx).

Karar kuralı:
1. Ön koşul: saldırısız iki koşulun ortalamasında fx'in PDR kaybı fz'ye göre en çok 1 puan.
2. Her öğrenen yöntem, bu testteki saldırı koşulları ortalamasında **en kötü eğitim tohumuyla** temsil edilir.
3. Ana ölçüt: fx − fz eşleşmiş APDR farkı, yerleşim kümeli %95 bootstrap aralığı (10000 örnek, tohum 1). Alt sınır > 0 ise "fx yalnız bulanık mantıktan iyi".
4. fx − rl alt sınırı > −1 ise (eşdeğer ya da daha iyi) fx ana yöntem olur; değilse rl kalır.
5. Destek: fx − fx0 (öğrenmenin etkisi), koşul bazında farklar, komşu değiştirme sıklığı, uzun rota (100 düğüm köşegen, ayrı koşu).
6. Sonuç beklenenin tersi çıksa da kural değişmez.
