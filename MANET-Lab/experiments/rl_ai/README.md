# RL etkisi ve hafif AI deneyi (16 Aralık 2026 gecesi)

## Sorular
1. Ağ büyüdükçe RL, yalnız bulanık mantığa göre sonucu ne kadar değiştiriyor?
2. Komşu başına hafıza tutan çok küçük bir AI, saldırıyı fark edip daha iyi yol seçebiliyor mu?

## Politikalar
| Kod | Ne yapar |
|---|---|
| `fz` | Yalnız bulanık mantık (mevcut) |
| `fw` | Bulanık mantık, RL ile aynı geniş aday kümesi. `rl - fw` öğrenmenin, `fw - fz` aday kümesinin etkisidir |
| `fm` | Mevcut Fuzzy-MAPPO (5 düğümde eğitilmiş) |
| `rl` | RL'i etkin Fuzzy-MAPPO: bulanık skorlar girdi, kararı ns-3 içinde MAPPO ile eğitilen 27 kurallı ANFIS verir (423 parametre) |
| `ai` | "Nöbetçi": GRU hafıza + saldırı olasılığı + sonraki atlama (2045 parametre). Türkçe gerekçe üretir |

## Düzen
- Eğitim: 16-36 düğüm, topoloji 10000+. Seçim: 5000+. Değerlendirme: 50/100/200/400 düğüm, topoloji 1-20.
- Her politika aynı topoloji, saldırgan, akış ve tohumla koşar. Saldırganlar düğümlerin %20'si, her akış için dürüst bir yol kalır.
- Akış uçları 4-8 atlama uzaklıkta. Neden: ns-3 kodunda rota ilanı en çok 16 düğüm taşır ve 12 s sonra bayatlar.

## Bilinen sınırlar
- `apdr`, saldırı penceresinde alınan/gönderilen paket oranıdır; yoldaki paketler ayrılmaz.
- Uyum, saldırgan seçimi ve tespit, her politikanın kendi yolunda ölçülür. Tespitte `ai` kendi çıktısını, diğerleri bulanık risk >= 0,60 eşiğini kullanır.
- AI ağırlıkları görev sırasında değişmez; uyum, hafızadan gelir. Yorumlar modelin kendi çıktılarından şablonla kurulur, dil modeli değildir.
- Yalnız blackhole ve grayhole sınanır. Simülasyon sonucudur, gerçek telsiz ölçümü değildir.

## Çalıştırma (Ubuntu, kullanıcı `manet`)
`bash night.sh CIKTI 02:40 07:50 -- --sizes 50,100,200,400 --topos 20`, ardından Windows'ta `python analyze.py CIKTI/runs.jsonl --out CIKTI/analiz`.

## Stabilite deneyi (v2, 16-17 Aralık 2026)
Plan ve önceden yazılmış seçim kuralı: `PLAN.md`. Sonuçlar bu commit sırasında henüz yoktu.

1. `bash build_long.sh`: uzun rota için ayrı ns-3 ikilisi (yol 64 düğüm, ömür 40 s). `~/tools/ns-3.47/scratch/manetlab` kurulu olmalıdır.
2. `bash gece.sh 08:00`: eğitim ve bütün test takımları. Yarıda kesilirse aynı komut kaldığı yerden sürer.
3. Windows'ta: `python stability.py SONUC/*.jsonl --out SONUC/analiz`, ardından `python rapor.py --analiz SONUC/analiz --out SONUC/RAPOR.pdf`.

| Dosya | Görev |
|---|---|
| `env.py` | Senaryo üretimi, bir ns-3 bölümü, tepki süresi ölçümü |
| `policies.py` | Yöntemler; bütün kararlar `Policy.decide` içindedir |
| `train.py`, `train_all.sh` | MAPPO eğitimi, kesintiye dayanıklı |
| `suites.py`, `evaluate.py` | Test takımları ve zaman sınırlı koşucu |
| `stability.py`, `rapor.py` | Analiz, seçim kuralı, PDF |

## Yeni yöntem eklemek (ör. graf tabanlı model)
1. Ayrı bir dal açın: `git switch -c graf-deneyi`.
2. `policies.py`: `init_params` içine ağırlıkları, `Policy.decide` içine yeni `kind` için komşu puanlarını ekleyin. Girdi `candidates()` çıktısıdır (komşu başına 14 değer).
3. `train.py`: `forward` içine aynı hesabın torch karşılığını, `kind` seçeneğine yeni adı ekleyin. `tests/test_rl_ai_policies.py` numpy ve torch sonuçlarının eşitliğini sınar; yeni yöntem için de bir sınama yazın.
4. `suites.py` ve `stability.py` içindeki yöntem listelerine adı ekleyin.
5. Adil karşılaştırma için `PLAN.md` içindeki yerleşim aralıklarını, tohumları ve tur sayısını değiştirmeyin. Düğüm yalnız yerel bilgiyi görmelidir; saldırgan etiketi karara girmemelidir.
