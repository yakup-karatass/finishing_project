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
