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
