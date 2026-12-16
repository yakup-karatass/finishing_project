# RL etkisi ve hafif AI: ns-3 ölçek deneyi

16 Aralık 2026 · ns-3.47 · 50, 100, 200, 400 düğüm · 736 koşu, 0 hata

## Sonuç
1. **Mevcut Fuzzy-MAPPO, yalnız bulanık mantıktan ayırt edilemiyor.** Fark +0,2 puan [−2,1, +2,2]. Kararlarının %95-98'i aynı.
2. **RL'e gerçekten karar verdirilince fark oluşuyor.** Aynı ağın eğitimsiz haline göre +5,4 puan [+1,0, +10,5]. Etki blackhole'dan geliyor (+13,3 [+6,5, +20,5]). Grayhole'da öğrenmenin katkısı gösterilemedi (−2,5 [−6,3, +1,4]).
3. **Hafif AI en iyi sonucu veriyor.** Bulanık mantığa göre +14,5 puan [+10,9, +18,4], 10 yerleşimin 10'unda önde. RL'e göre +6,9 [+3,3, +9,9].

![Saldırı altında teslim](ozet_grafik.png)

## Saldırı sırasında teslim oranı (%)
| Düğüm | Yalnız Fuzzy | Fuzzy, geniş aday | Eski Fuzzy-MAPPO | RL eğitimsiz | RL eğitilmiş | Hafif AI |
|---|---|---|---|---|---|---|
| 50 | 52,9 | 52,9 | 54,5 | 57,2 | 60,8 | 65,3 |
| 100 | 51,3 | 53,8 | 50,9 | 58,3 | 63,1 | 67,8 |
| 200 | 56,1 | 57,4 | 53,7 | 56,3 | 59,4 | 71,8 |
| 400 | 49,3 | 53,9 | 51,3 | 46,7 | 56,9 | 62,9 |
| Ortalama | 52,4 | 54,5 | 52,6 | 54,6 | 60,0 | 66,9 |
| Yalnız blackhole | 45,5 | 51,4 | 44,6 | 45,7 | 59,1 | 70,7 |
| Yalnız grayhole | 59,3 | 57,6 | 60,6 | 63,5 | 61,0 | 63,2 |

## RL'in etkisi nasıl ayrıştırıldı?
| Karşılaştırma | Neyi ölçer | Fark (puan) | %95 güven aralığı | p |
|---|---|---|---|---|
| Geniş adaylı Fuzzy − Fuzzy | Yalnız aday listesinin etkisi | +2,1 | −2,0, +6,0 | 0,38 |
| Eğitimsiz RL − geniş adaylı Fuzzy | Model yapısının etkisi | +0,1 | −3,8, +5,2 | 0,96 |
| **Eğitilmiş RL − eğitimsiz RL** | **Öğrenmenin etkisi** | **+5,4** | **+1,0, +10,5** | **0,049** |
| Eğitilmiş RL − Fuzzy | Toplam etki | +7,6 | +3,9, +11,5 | 0,004 |

Ağ büyüdükçe öğrenme etkisi: 50'de +3,6, 100'de +4,7, 200'de +3,1, 400'de +10,1 puan. Tek başına yalnız 400'de aralık sıfırın üstünde [+3,0, +17,3]. Düzenli bir artış olduğu bu veriyle söylenemez.

## Zorlayıcı koşullar (50 düğüm, 10 yerleşim)
| Koşul | Fuzzy | RL | AI | AI − Fuzzy |
|---|---|---|---|---|
| Hareketli, blackhole | 60,5 | 62,5 | 64,5 | +4,0 [−4,9, +12,3] |
| Hafif grayhole (%25 düşürme) | 79,5 | 80,8 | 77,2 | −2,3 [−6,5, +2,2] |
| Yüksek yük (400 kbps), blackhole | 42,2 | 51,7 | 55,0 | +12,8 [+2,5, +23,2] |

Hareketlilikte ve hafif grayhole'da AI üstünlüğü gösterilemedi. Saldırısız ağda bütün politikalar %99,7-99,8 teslim etti.

## Eski Fuzzy-MAPPO neden aynı kararı veriyordu?
- Adaylar RL'den önce bulanık skora göre eleniyor ve sıralanıyor (`algorithms/team_fmappo.py`, `select_candidates`).
- Model bulanık mantığa benzer kurallarla başlatılmış, üstüne sabit risk cezası eklenmiş.
- Aciliyet ve RTT girdileri ns-3'te hep sabit.
- ns-3'teki tek eğitim 6 bölümdü; teslim hep %100 olduğu için ödül değişmedi.

## Hafif AI
Komşu başına 16 sayılık GRU hafızası, saldırı olasılığı ve yol seçimi; toplam 2045 parametre. Karar yaklaşık 0,34 ms (Fuzzy 0,15 ms), bu bilgisayarda. Ek ağ mesajı göndermez. `ai_yorum.log` içindeki Türkçe gerekçeler modelin kendi çıktılarından şablonla kurulur.

Olası kazanç nedeni: güven kanıtı 2 s yarı ömürle soluyor ve zayıf bağlantıda düşürülen paket ceza yazmıyor. Hafıza bu değişimi izleyebiliyor. Bu açıklama ayrı bir deneyle sınanmadı.

**Tespit zayıf:** yoldaki düğümlerin saldırgan komşularının yalnız %5'i işaretlendi (Fuzzy %3). İşaretlerin %80'i doğru. Hiç trafik almamış saldırgan hakkında kanıt olmadığı için oran doğal olarak düşük; yine de bu sistem "saldırı tespit sistemi" diye sunulmamalı.

## Süre ve ölçek
Süre üstel değil, doğrusal: 40 s simülasyon, 8 paralel koşuda düğüm başına yaklaşık 1,2 s (36-400 düğüm). Kaynak-hedef arası 4-8 atlamayla sınırlandı, çünkü koddaki rota ilanı en çok 16 düğüm taşıyor ve 12 s sonra geçersiz oluyor. Yani sonuç "400 düğümlü ağda 4-8 atlamalı akış" içindir, ağı boydan boya geçen akış için değil.

## Sınırlar
- Her model **tek eğitim tohumuyla** eğitildi (RL 144, AI 136 tur). Tekrar eğitimde sonuç değişebilir.
- 10 yerleşim var. p değerleri çoklu karşılaştırma için düzeltilmedi; öğrenme etkisi (p = 0,049) sınırda.
- Eğitimsiz kontrol, sonuçlar görüldükten sonra eklendi.
- Eğitimde saldırgan etiketleri kullanıldı. Test sırasında hiçbir politika etiketi görmedi.
- Saldırı penceresindeki oran, o sırada alınan/gönderilen pakettir. Yalnız blackhole ve grayhole denendi. Simülasyondur, gerçek telsiz ölçümü değildir.

## Dosyalar
`runs.jsonl` ve `control.jsonl` ham sonuçlar · `rl/`, `ai/` modeller ve eğitim kaydı · `analiz/` otomatik tablolar (kontrol hariç) · `../../experiments/rl_ai/` kod.
