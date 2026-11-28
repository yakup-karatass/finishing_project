# İlk Yöntem ve Fuzzy-MAPPO Karşılaştırma Raporu

**Tarih:** 26 Kasım 2026
**Kapsam:** Bulanık mantığın MAPPO karar katmanının *içine* eklenmesi (Fuzzy-MAPPO) ve ilk yöntemle (Fuzzy → doğrusal MAPPO) karşılaştırılması
**Deney ortamları:** (1) sentetik stokastik yönlendirme ortamı, (2) beş düğümlü canlı Docker UDP emülasyonu

---

## 1. Özet

İlk yöntemde bulanık mantık yalnızca MAPPO'dan **önce** çalışıyordu. İki Mamdani bloğu güvenlik riski ve ağ uygunluğu üretiyor, bu skorlar doğrusal MAPPO aktörüne girdi oluyordu. Yeni yöntemde bulanık mantık MAPPO'nun **içine** yerleştirildi:

1. **ANFIS tipi bulanık aktör (Seçenek 3):** Doğrusal aktörün yerine 27 kurallı, birinci dereceden Takagi-Sugeno bulanık sistem geldi. Üyelik fonksiyonları ve kural sonuçları PPO ile birlikte eğitiliyor.
2. **Bulanık eylem kapısı (Seçenek 2):** Her komşunun "yüksek risk" üyelik derecesi, softmax'tan önce o komşunun logit değerini düşürüyor. Kapı politikanın parçası olduğu için PPO on-policy kalıyor.
3. **Bulanık ödül (Seçenek 1):** Mamdani tabanlı adım ödülü denendi. PDR'yi düşürdüğü için nihai yönteme alınmadı (bkz. §5.2).

**Seçilen yeni yöntem:** `fmappo_anfis_gate` = ANFIS aktörü + bulanık kapı.

**Canlı Docker sonucu (189 koşu, 3 mimari × 7 saldırı × 3 tekrar):**

| Politika | Ortalama PDR (tüm hücreler) | Saldırı altında PDR | Blackhole + Grayhole PDR | En kötü hücre PDR | Ort. gecikme (ms) | Saldırgan seçimi |
|---|---|---|---|---|---|---|
| Fuzzy-only | 88.3% | 86.8% | 72.7% | 52.7% | 29.6 | 56.0% |
| MAPPO (ilk yöntem) | 86.9% | 85.4% | 63.3% | **0.0%** | 39.2 | 62.6% |
| **Fuzzy-MAPPO (yeni)** | **89.5%** | **88.4%** | **74.4%** | **55.1%** | 30.0 | **54.6%** |

Yeni yöntem ilk yönteme göre:
- Ortalama PDR'yi +2.6 puan, blackhole/grayhole altındaki PDR'yi +11.1 puan artırdı.
- Gecikmeyi 39.2 ms'den 30.0 ms'ye indirdi.
- İlk yöntemin fuzzy_compact + blackhole hücresindeki tam çöküşünü (3 koşunun 3'ünde PDR = 0) büyük ölçüde giderdi. Yeni yöntemde bu hücrede 3 koşunun 1'i yine çöktü (bkz. §6).

Fark tutarlı ama küçük. Hücre bazında yeni yöntem ilk yönteme karşı 8 kazanç, 6 kayıp, 7 berabere (±1 puan) verdi. Her hücrede yalnızca 3 tekrar var ve bazı hücrelerin varyansı yüksek. Bu nedenle sonuç "yeni yöntem daha dengeli ve saldırıya daha dayanıklı" şeklinde okunmalı, kesin üstünlük olarak değil.

---

## 2. İlk Yöntem (Fuzzy → MAPPO)

```
Ölçümler ─► Mamdani Güvenlik ─► risk ┐
           Mamdani Ağ        ─► uygunluk ┴─► Doğrusal MAPPO aktörü ─► (next-hop, kaynak seviyesi)
```

- **Gözlem (29 boyut):** yerel kuyruk, aciliyet, yerel ilerleme, düğüm kimliği, aday sayısı. Ayrıca her komşu yuvası için PRR, RTT, kuyruk, bulanık risk, bulanık uygunluk ve ilerleme.
- **Aktör:** 29 × 12 ağırlık matrisi (4 komşu yuvası × 3 kaynak seviyesi), yuvaya özgü ağırlıklar.
- **Critic:** 15 boyutlu global durum üzerinde doğrusal (CTDE).
- **Ödül:** el ile ayarlanmış doğrusal toplam: `−0.02 − gecikme·ağırlık − 0.20·risk − kaynak maliyeti`. Teslimde +1, kayıpta −0.75, takım ödülü ±.
- **Eğitim ortamı (v1):** bölümlerin %25'inde düğüm 2 veya 3 paketlerin %72'sini sessizce düşürür. Sahte RREP ile rota çekme yoktur.

Canlı blackhole saldırısında saldırgan sahte RREP gönderir ve hedefe tek atlamalı görünür. v1 eğitim ortamı bu davranışı modellemediği için ilk yöntem bu saldırıda zayıf kaldı.

## 3. Yeni Yöntem (Fuzzy → Fuzzy-MAPPO)

```
Ölçümler ─► Mamdani Güvenlik/Ağ ─► risk, uygunluk ─┐
                                                    ▼
                              ┌──────── Fuzzy-MAPPO aktörü ─────────┐
                              │ ANFIS: 27 kural (risk×uygunluk×aciliyet) │
                              │ + bulanık risk kapısı (−β·μ_yüksek(risk)) │
                              └──────────────► softmax ─► (next-hop, kaynak)
```

### 3.1 ANFIS aktörü (Seçenek 3)
- **Kural girdileri:** adayın bulanık güvenlik riski, bulanık ağ uygunluğu ve paket aciliyeti. Her biri 3 Gauss etiketli (düşük/orta/yüksek), toplam 3³ = 27 kural.
- **Kural sonucu:** her kaynak seviyesi için aday öznitelik vektörü φ (10 boyut) üzerinde doğrusal fonksiyon.
- **Logit:** `logit(aday, kaynak) = Σ_r w̄_r · (θ_r,kaynak · φ)`, burada w̄_r normalize kural ateşleme gücüdür.
- **Parametre paylaşımı:** kurallar tüm komşu yuvaları için ortaktır. İlk yöntemde her yuva ayrı ağırlık öğreniyordu.
- **Eğitilen parametreler:** 810 kural sonucu parametresi, 9 merkez ve 9 genişlik. Analitik gradyanlar sonlu farkla doğrulandı (maks. hata 7.6·10⁻⁶).
- **Başlangıç:** her kural, ilk yöntemin bulanık-bilgili önceliğiyle başlar. "Yüksek risk" kuralları negatif, "düşük risk + yüksek uygunluk" kuralları pozitif sapma ile başlar.

### 3.2 Bulanık eylem kapısı (Seçenek 2)
`logit += −β · μ_yüksek(risk)`, β = 4. μ_yüksek, mevcut Mamdani risk çıktı kümesinin "yüksek" trapezoididir [0.60, 0.82, 1, 1]. Kapı yumuşaktır: alternatif kalmadığında riskli komşu yine seçilebilir. Böylece yanlış pozitifler ağı kilitlemez.

### 3.3 Bulanık ödül (Seçenek 1)
Gecikme, risk, kaynak maliyeti ve aciliyet girdili 10 kurallı Mamdani adım ödülü kullanıldı. Teslim, kayıp ve takım terimleri kesin (crisp) bırakıldı. Sonuç: §5.2.

### 3.4 Eğitim ortamı güncellemesi (v2 saldırı modeli)
- Bölümlerin %30'unda düğüm 2 veya 3 saldırgandır. Yarı olasılıkla **rota çeken blackhole**, yarı olasılıkla **%30–80 grayhole** olur.
- Blackhole'da sahte RREP, atlama sayısına dayalı ilerlemeyi 1'e çeker. `fuzzy_geo` koordinat kullandığı için bu aldatmadan etkilenmez; bu, canlı düğümdeki davranışla aynıdır.
- Yöntem etkisini ortam etkisinden ayırmak için doğrusal MAPPO aynı v2 ortamında yeniden eğitildi (`mappo_v2`).

## 4. Metrikler

İlk yöntemdeki metrik paketi aynen korundu: düğüm kimliği, komşu tablosu, PRR/RTT, kuyruk EWMA'sı, güven (Beta), rapor tutarlılığı, M2 telemetri paketi. Kontrol trafiği değişmedi; yeni yöntem ek mesaj veya ek telemetri alanı gerektirmez. Ek hesap yalnızca düğüm içindedir: paket başına 27 kural × 3 kaynak × aday sayısı.

| Metrik | Tanım |
|---|---|
| PDR | Hedefe ulaşan meşru paket / üretilen paket |
| Gecikme | Uçtan uca ortalama ve p95 (ms) |
| Saldırgan seçimi | Kaynağın saldırgan komşuyu next-hop seçme oranı |
| Saldırgan yolu (sentetik) | Saldırı bölümlerinde yolu saldırgandan geçen paket oranı |
| Saldırı başarısı | Saldırıya göre düşürülen / çekilen / tünellenen pay |
| Tespit F1, FPR | Risk ≥ 0.60 bayrağının saldırgan etiketine göre doğruluğu |
| Kontrol yükü | Kontrol baytı/s (UDP yükü) |
| Kaynak | Ortalama kaynak payı (0.65 / 1 / 1.35) |

## 5. Sentetik Ortam Sonuçları

**Protokol:**
- Her mimari için eğitim: 1024 PPO güncellemesi × 16 bölüm × 16 paket.
- Değerlendirme: 2000 bölüm × 20 paket, açgözlü politika, v2 saldırı modeli.
- Varyant **seçimi** 9 100 000 tohumuyla yapıldı (`results/fmappo_selection_evaluation.json`). Aşağıdaki nihai tablo **ayrı** 9 300 000 tohumuyla üretildi (`results/fmappo_final_evaluation.json`), böylece seçim kendi test kümesine göre ayarlanmadı.

### 5.1 Nihai sentetik tablo

| Mimari | Politika | PDR | Saldırısız | Blackhole | Grayhole | Saldırgan yolu | Gecikme ms | Kaynak |
|---|---|---|---|---|---|---|---|---|
| fuzzy_main | fuzzy_only | 58.9 | 63.8 | 44.5 | 51.9 | 32.2 | 208.4 | 1.00 |
| fuzzy_main | mappo_v1 (ilk yöntem) | 60.3 | 64.3 | 48.7 | 54.1 | 27.2 | 224.8 | 0.92 |
| fuzzy_main | mappo_v2 | 61.6 | 64.4 | 54.2 | 56.2 | 20.7 | 228.3 | 0.93 |
| fuzzy_main | mappo_v2_freward | 59.0 | 61.4 | 54.1 | 53.4 | 15.2 | 257.1 | 1.10 |
| fuzzy_main | mappo_v2_gate | 61.4 | 64.6 | 53.0 | 55.6 | 22.4 | 228.3 | 0.93 |
| fuzzy_main | fmappo_anfis | 61.1 | 63.3 | 56.6 | 56.1 | 15.1 | 228.2 | 1.01 |
| fuzzy_main | **fmappo_anfis_gate (yeni)** | 61.5 | 63.7 | 55.9 | 57.4 | 15.7 | 230.7 | 0.98 |
| fuzzy_main | fmappo_full | 58.5 | 60.0 | 56.4 | 54.0 | 11.6 | 250.3 | 1.13 |
| fuzzy_compact | fuzzy_only | 58.9 | 63.2 | 44.6 | 52.6 | 31.4 | 209.3 | 1.00 |
| fuzzy_compact | mappo_v1 (ilk yöntem) | 59.7 | 63.2 | 48.1 | 54.0 | 26.8 | 224.7 | 1.03 |
| fuzzy_compact | mappo_v2 | 60.8 | 63.4 | 53.6 | 55.3 | 20.2 | 228.4 | 0.97 |
| fuzzy_compact | mappo_v2_freward | 57.8 | 60.0 | 53.0 | 52.2 | 16.5 | 249.8 | 1.15 |
| fuzzy_compact | mappo_v2_gate | 60.6 | 63.6 | 51.2 | 54.8 | 23.4 | 226.6 | 0.95 |
| fuzzy_compact | fmappo_anfis | 60.8 | 63.1 | 54.1 | 56.3 | 19.0 | 229.2 | 0.99 |
| fuzzy_compact | **fmappo_anfis_gate (yeni)** | 61.3 | 62.9 | 57.2 | 57.6 | 14.2 | 224.8 | 1.01 |
| fuzzy_compact | fmappo_full | 59.5 | 60.8 | 56.8 | 56.0 | 11.8 | 246.5 | 1.08 |
| fuzzy_geo | fuzzy_only | 60.9 | 63.1 | 53.5 | 58.0 | 15.5 | 222.1 | 1.00 |
| fuzzy_geo | mappo_v1 (ilk yöntem) | 61.3 | 64.5 | 51.5 | 56.0 | 22.3 | 233.2 | 0.92 |
| fuzzy_geo | mappo_v2 | 61.0 | 64.0 | 52.6 | 56.0 | 20.3 | 232.4 | 0.90 |
| fuzzy_geo | mappo_v2_freward | 57.8 | 60.5 | 49.1 | 54.2 | 20.5 | 251.1 | 1.12 |
| fuzzy_geo | mappo_v2_gate | 61.1 | 64.3 | 51.4 | 55.9 | 22.1 | 232.1 | 0.94 |
| fuzzy_geo | fmappo_anfis | 60.5 | 63.4 | 51.5 | 56.4 | 19.8 | 236.2 | 0.96 |
| fuzzy_geo | **fmappo_anfis_gate (yeni)** | 59.6 | 62.4 | 50.6 | 56.0 | 19.5 | 235.9 | 1.01 |
| fuzzy_geo | fmappo_full | 58.1 | 60.7 | 49.9 | 54.1 | 19.5 | 244.8 | 1.09 |

### 5.2 Ablasyon bulguları
- **En büyük kazanç, eğitim ortamının gerçek saldırıyı modellemesinden geldi.** fuzzy_main blackhole PDR'si: mappo_v1 %48.7 → mappo_v2 %54.2.
- **ANFIS aktörü (Seçenek 3)** saldırgan yolunu belirgin biçimde azalttı: fuzzy_main %20.7 → %15.1, fuzzy_compact %20.2 → %19.0. Grayhole PDR'sini korudu veya artırdı. Toplam PDR değişmedi.
- **Bulanık kapı (Seçenek 2)** tek başına doğrusal aktörde etkisizdi (±0.3 puan). ANFIS ile birlikte en iyi sonucu verdi: fuzzy_compact'ta blackhole %57.2 ve saldırgan yolu %14.2.
- **Bulanık ödül (Seçenek 1)** saldırgan yolunu en çok azaltan bileşendi (%11.6). Ancak PDR'yi 2–3 puan düşürdü, gecikmeyi yaklaşık 20–30 ms artırdı ve yüksek kaynak seviyesine kaydı (ort. 1.10–1.15). Nedeni: ödül adım başına hesaplanıyor ve yüksek kaynağın kuyruk ve girişime etkisini görmüyor (miyopik). Nihai yönteme alınmadı. İleride kuyruk/girişim girdisi eklenerek yeniden denenebilir.
- **fuzzy_geo'da yeni yöntem kazanç sağlamadı** (%59.6 vs mappo_v1 %61.3). Coğrafi ilerleme zaten blackhole aldatmasına bağışık olduğundan kapı ve kurallar ek bilgi taşımıyor.

### 5.3 Öğrenilen bulanık kurallar

Üç mimaride de PPO üyelik fonksiyonlarını aynı yönde değiştirdi. Bu, kuralların veriye uyum sağladığını gösteriyor.

| Mimari | Risk merkezleri (düşük/orta/yüksek) | Uygunluk merkezleri | En negatif kural | En pozitif kural |
|---|---|---|---|---|
| Başlangıç | 0.15 / 0.50 / 0.85 | 0.15 / 0.50 / 0.85 | – | – |
| fuzzy_main | 0.15 / **0.75** / 0.84 | 0.08 / 0.38 / 0.83 | risk=yüksek ∧ uygunluk=yüksek ∧ aciliyet=düşük (−1.66) | risk=düşük ∧ uygunluk=yüksek ∧ aciliyet=orta (+0.73) |
| fuzzy_compact | 0.14 / **0.71** / 0.83 | 0.18 / 0.41 / 0.81 | risk=yüksek ∧ uygunluk=düşük ∧ aciliyet=yüksek (−1.72) | risk=düşük ∧ uygunluk=yüksek ∧ aciliyet=orta (+0.71) |
| fuzzy_geo | 0.15 / **0.76** / 0.83 | 0.01 / 0.52 / 0.97 | risk=yüksek ∧ uygunluk=orta ∧ aciliyet=düşük (−1.79) | risk=düşük ∧ uygunluk=yüksek ∧ aciliyet=orta (+0.50) |

"Orta risk" kümesi 0.50'den yaklaşık 0.73'e kaydı. Model, Mamdani güvenlik çıktısında "orta" bölgenin aslında "yüksek riske yakın" olduğunu öğrendi. "Yüksek risk ve yüksek uygunluk" kuralının en negatif kurallardan biri olması dikkat çekici: blackhole saldırganı sahte RREP ile yüksek uygunluk gösterir, ancak güven düştüğünde risk yükselir. Kural bu durumu doğrudan cezalandırıyor. Kural tabloları model JSON dosyalarında `ruleTable` alanında saklanıyor.

## 6. Canlı Docker UDP Sonuçları

**Protokol:**
- 5 düğüm, M2 metrik paketi, 5 pps, 20 s.
- Saldırgan: düğüm 2. DDoS'ta 2, 3 ve 4; wormhole'da 2↔5 tüneli.
- Her hücre 3 tekrar. Hücreler "ortalama (min–maks)" olarak verildi; kalın değer o satırdaki en iyi PDR'dir.
- Üç politika da **aynı imajla** (`finishing-project-node:fmappo-test`) ve aynı oturumda (26.11.2026 12:51–14:19) koşuldu.
- Ham veriler: `results/attack_matrix_20261126_fmappo/`.

#### fuzzy_main

| Saldırı | PDR Fuzzy-only | PDR MAPPO (ilk) | PDR Fuzzy-MAPPO (yeni) | Gecikme ms (F / M / FM) | Saldırgan seçimi % (F / M / FM) |
|---|---|---|---|---|---|
| none | **98.1 (95.6–100.0)** | 92.8 (85.1–97.7) | 92.8 (85.1–97.8) | 31.1 / 37.0 / 32.1 | – |
| blackhole | 75.3 (51.7–88.5) | 83.1 (74.2–95.4) | **85.7 (65.2–97.8)** | 31.7 / 41.5 / 31.7 | 18.2 / 14.7 / 10.5 |
| grayhole | 70.3 (60.0–77.9) | 84.0 (83.3–84.7) | **84.4 (71.8–98.9)** | 31.8 / 35.9 / 31.5 | 52.6 / 28.2 / 29.3 |
| sinkhole | 87.7 (83.7–95.5) | **97.1 (95.6–100.0)** | 92.7 (83.9–97.7) | 31.5 / 36.7 / 32.4 | 42.6 / 41.3 / 32.4 |
| wormhole | **98.1 (97.8–98.9)** | 93.5 (87.2–96.7) | 97.0 (95.6–98.9) | 22.3 / 25.8 / 21.4 | 88.6 / 91.1 / 100.0 |
| flooding | 94.9 (91.5–96.7) | **97.8 (95.6–100.0)** | 97.7 (95.5–100.0) | 29.3 / 34.2 / 29.5 | 28.7 / 61.3 / 61.1 |
| ddos | **98.5 (97.7–100.0)** | 97.4 (95.6–100.0) | 98.5 (97.7–98.9) | 27.6 / 34.2 / 28.1 | 100.0 / 100.0 / 100.0 |

#### fuzzy_compact

| Saldırı | PDR Fuzzy-only | PDR MAPPO (ilk) | PDR Fuzzy-MAPPO (yeni) | Gecikme ms (F / M / FM) | Saldırgan seçimi % (F / M / FM) |
|---|---|---|---|---|---|
| none | 95.9 (93.4–97.7) | 97.3 (96.5–97.7) | **97.8 (96.6–100.0)** | 31.6 / 39.5 / 32.2 | – |
| blackhole | 52.7 (45.4–59.8) | 0.0 (0.0–0.0) | **55.1 (0.0–84.5)** | 31.5 / – / 31.8 | 41.3 / 95.4 / 38.7 |
| grayhole | 82.1 (75.6–85.6) | 77.3 (46.4–96.6) | **86.0 (84.5–88.6)** | 31.3 / 39.7 / 32.1 | 32.0 / 38.9 / 23.2 |
| sinkhole | **98.1 (96.6–98.9)** | 95.9 (95.5–96.6) | 93.1 (83.9–98.8) | 31.9 / 39.9 / 32.1 | 23.3 / 57.0 / 33.4 |
| wormhole | 97.8 (96.6–98.9) | **98.5 (96.6–100.0)** | 98.2 (96.7–100.0) | 21.8 / 32.8 / 23.7 | 94.1 / 95.1 / 88.6 |
| flooding | 64.4 (0.0–96.7) | **94.7 (86.2–100.0)** | 91.9 (83.7–97.7) | 30.6 / 37.7 / 31.4 | 41.7 / 56.9 / 32.9 |
| ddos | **98.9 (97.7–100.0)** | 97.4 (96.7–97.7) | 97.7 (96.6–98.9) | 28.1 / 36.5 / 27.7 | 100.0 / 100.0 / 100.0 |

#### fuzzy_geo

| Saldırı | PDR Fuzzy-only | PDR MAPPO (ilk) | PDR Fuzzy-MAPPO (yeni) | Gecikme ms (F / M / FM) | Saldırgan seçimi % (F / M / FM) |
|---|---|---|---|---|---|
| none | **98.1 (96.7–98.9)** | 97.0 (95.6–98.8) | 96.7 (95.6–97.8) | 32.0 / 47.6 / 32.8 | – |
| blackhole | **91.7 (86.2–95.9)** | 49.0 (27.8–64.8) | 62.2 (53.3–75.9) | 32.5 / 48.8 / 33.0 | 6.1 / 49.5 / 34.7 |
| grayhole | 64.0 (44.4–74.4) | **86.6 (83.9–90.9)** | 73.0 (60.0–95.5) | 31.6 / 47.4 / 32.8 | 62.8 / 4.9 / 47.6 |
| sinkhole | 93.8 (85.9–98.9) | 94.2 (88.1–97.8) | **97.4 (96.6–98.9)** | 32.3 / 47.3 / 32.8 | 37.9 / 80.9 / 29.2 |
| wormhole | **98.5 (97.8–98.9)** | 93.6 (84.1–100.0) | 83.5 (81.3–85.4) | 21.9 / 31.5 / 21.8 | 95.4 / 98.1 / 84.3 |
| flooding | 98.1 (96.6–98.9) | 97.8 (94.5–100.0) | **98.9 (96.7–100.0)** | 31.0 / 46.2 / 31.1 | 42.7 / 13.8 / 37.6 |
| ddos | 97.4 (95.5–100.0) | **99.6 (98.9–100.0)** | 98.1 (96.7–100.0) | 28.7 / 43.8 / 28.0 | 100.0 / 100.0 / 100.0 |

### 6.1 Canlı bulgular
- **Blackhole/grayhole:** Yeni yöntem fuzzy_main'de en iyi sonucu verdi (blackhole %85.7, grayhole %84.4). Saldırgan seçimini %14.7'den %10.5'e indirdi.
- **fuzzy_compact + blackhole:** İlk yöntem 3 koşunun 3'ünde tamamen çöktü (PDR = 0, saldırgan seçimi %95). Sahte RREP rotasına kilitlendi. Yeni yöntem 3 koşunun 2'sinde %81–85 teslim etti, 1'inde yine çöktü. Kilitlenme riski azaldı ama yok olmadı.
- **fuzzy_geo + blackhole:** Fuzzy-only açık ara en iyisi (%91.7). Yeni yöntem %62.2 ile ilk yöntemi (%49.0) geçti, ama Fuzzy-only'nin gerisinde kaldı. Sentetik ortamdaki geo bulgusuyla tutarlı.
- **fuzzy_geo + wormhole:** Yeni yöntem %83.5 PDR ve %69 yanlış pozitif oranıyla zayıf kaldı. Tünel bağlantısının yüksek uygunluğu ile risk kuralları çelişiyor. İyileştirilmesi gereken bir hücre.
- **Gecikme:** Yeni yöntem ilk yönteme göre mimariye bağlı olarak yaklaşık 5–15 ms daha düşük (fuzzy_geo’da en büyük fark) ve Fuzzy-only’ye yakın. İlk yöntem düşük kaynak seviyesini (0.65) sık seçtiği için kuyruk gecikmesi artıyordu.
- **Saldırısız durum:** Fuzzy-only fuzzy_main'de en yüksek PDR'ye sahip (%98.1). Her iki öğrenen politika da %92.8'de. Öğrenen politikalar benign ortamda küçük bir bedel ödüyor.

## 7. Sınırlamalar ve Dürüstlük Notları
1. **Örneklem küçük:** hücre başına 3 tekrar var ve bazı hücrelerde aralık çok geniş (ör. 0–84.5%). Kesin sonuç için hücre başına en az 10 tekrar ve güven aralıkları önerilir.
2. **5 Kasım matrisiyle doğrudan kıyas yapılmamalı:** `testbed/node.js` bu oturumdan önce commit edilmemiş değişiklikler içeriyordu ve imaj yeniden derlendi. Tüm politikaların mutlak PDR'leri 5 Kasım sonuçlarından farklı. Karşılaştırma yalnızca aynı imajla koşulan 26 Kasım matrisi içinde geçerlidir. Eski sonuçlar `results/attack_matrix_20261105/` altında saklandı.
3. **Docker emülasyonu kablosuz PHY/MAC değildir:** gerçek kanal, girişim, SINR, CBR veya fiziksel hareketlilik yoktur.
4. **Sentetik ortam yapılandırılmış varsayımlardır:** v2 saldırı modeli canlı saldırılara yaklaştırıldı, ancak birebir değildir.
5. **ns-3 deneyi yapılmadı.** Algoritmanın ns-3'e taşınması (C++ port veya ns3-gym) ayrı bir iş paketidir. 802.11 PHY/MAC, hareketlilik ve CBR doğrulaması için bir sonraki adım olarak önerilir.

## 8. Karar ve Sonraki Adımlar
- **Karar:** Bulanık mantık MAPPO'nun içine ANFIS aktörü + bulanık risk kapısı biçiminde eklenmeli. Bulanık ödül şimdilik dışarıda kalmalı.
- **Mimari:** Yeni yöntem fuzzy_main ve fuzzy_compact için önerilir. fuzzy_geo için Fuzzy-only hâlâ blackhole'a karşı en güçlü seçenek.
- **Sonraki adımlar:**
  1. Hücre başına 10 tekrar.
  2. Wormhole ve geo için kural/öznitelik iyileştirmesi.
  3. Kuyruk ve girişim farkındalıklı bulanık ödül.
  4. ns-3 entegrasyonu.

## 9. Yeniden Üretim

```powershell
npm run check; npm run test:arbiter
node src/train-fmappo.js                              # 6 varyant × 3 mimari -> models/fmappo/<varyant>/
$env:MAPPO_EVAL_SEED=9300000; node src/evaluate-fmappo.js
powershell -ExecutionPolicy Bypass -File .\testbed\run-attack-matrix.ps1 -Policy all -Repeats 3
node testbed/summarize-attacks.js 20261126-125105
```

| Dosya | İçerik |
|---|---|
| `testbed/fmappo-core.js` | ANFIS aktörü + bulanık kapı (eğitim ve canlı düğüm ortak) |
| `src/fmappo.js` | Fuzzy-MAPPO PPO eğitimi (analitik gradyanlar) |
| `src/fuzzy-reward.js` | Mamdani adım ödülü (Seçenek 1, deneysel) |
| `src/train-fmappo.js`, `src/evaluate-fmappo.js` | Eğitim ve ablasyon değerlendirmesi |
| `testbed/fmappo-inference.js` | Canlı düğüm çıkarımı (`POLICY_MODE=fmappo`) |
| `testbed/fuzzy-arbiter.js` | MAPPO sonrası isteğe bağlı bulanık hakem (`POLICY_MODE=hybrid`; bu raporda değerlendirilmedi) |
