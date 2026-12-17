# Yayınların test koşulları ve bizim koşullarımız (17 Aralık 2026)

Kaynak: makalelerin tam metinleri. "Belirtilmemiş" = metinde bulunamadı.

| | Biz (`stab`) | Yazdanypoor 2024 | D-DQN ve güven 2026 | EMARL (MADDPG) 2026 | AIRouteOpt 2026 |
|---|---|---|---|---|---|
| Bağlantı | – | [10.3390/app14177982](https://www.mdpi.com/2076-3417/14/17/7982) | [10.18280/ijsse.160102](https://www.iieta.org/journals/ijsse/paper/10.18280/ijsse.160102) | [10.1038/s41598-026-39366-x](https://pmc.ncbi.nlm.nih.gov/articles/PMC13065831/) | Ön baskı |
| Benzetici | ns-3.47 | ns-3 | ns-3 (SUMO) | ns-3 + AirSim | Kendi Python kodu |
| Düğüm, alan | 50, yaklaşık 360x320 m | 50-100, 1000x1000 m | 120, 2000x2000 m | 20-50 İHA, 1 km² | – |
| Menzil | 80 m | Belirtilmemiş | 250 m | 150-200 m | SNR modeline bağlı |
| Hız | 0, 1, 3, 5 m/s | 1-20 m/s | en çok 50 km/h | 10-15 m/s | en çok 20 m/s |
| Saldırgan | %20 | %5, %10, %20; sonuç oranlara ayrılmamış | %20 | %10-30; Tablo 13'te %20 | %20 |
| Saldırı | blackhole; grayhole %50 ve %25 | blackhole; içeriğe göre seçen grayhole | blackhole + grayhole karışık | karıştırma, Sybil, sahte konum, blackhole (%80-100 düşürme ve sahte yüksek güven ilanı) | blackhole/sinkhole (rota ilanı ile çeker); grayhole |
| Atlama | 4-8, ortalama 4,5 | Belirtilmemiş | Belirtilmemiş | Belirtilmemiş | 1,74-2,0 (ölçülmüş) |
| Süre | 40 s; saldırı 16 s | 1000 s | 500 s (başka yerde 200 s) | Belirtilmemiş | – |
| Ölçüm aralığı | Yalnız saldırı anı | Belirtilmemiş | 50 s'lik aralıklar | Belirtilmemiş | Isınma hariç |
| Tekrar | 12 yerleşim x 3 eğitim | Belirtilmemiş | 15 (başka yerde 10) | 20 | 12 |
| Savunmasız referans, saldırı altında | AODV %49,9 | DSR %78-79 | DSR %76,5-81,6 | AODV %79,5 | AODV %44,7 |
| Önerilen yöntem | %62,2 (rl), %65,6 (ai) | %88 / %87 | %89,2-93,2 | %90,7 (Tablo 9), %94,1 (Tablo 13) | %63,0 |

## Yol uzunluğunun etkisi (bizim hesabımız, `literatur_zorluk.py`)
En kısa yol, savunma yok, yoldaki saldırgan her paketi düşürüyor, uçlar dürüst, düğümler 2B alanda düzgün dağılmış, kanal kaybı yok.

| Ortam | Ortalama atlama | Bağlı çift | %5 | %10 | %20 | %30 |
|---|---|---|---|---|---|---|
| Biz | 4,53 | %100 (seçilmiş) | 84 | 69 | 46 | 29 |
| 50 düğüm, 1000 m, 250 m (Yazdanypoor, menzil VARSAYIM) | 3,23 | %98 | 89 | 80 | 65 | 52 |
| 100 düğüm, 1000 m, 250 m (Yazdanypoor, menzil VARSAYIM) | 2,92 | %100 | 91 | 82 | 68 | 56 |
| 120 düğüm, 2000 m, 250 m (D-DQN) | 7,52 | %81 | 73 | 55 | 34 | 23 |
| 30 düğüm, 1000 m, 200 m (EMARL) | 3,31 | %42 | 89 | 80 | 66 | 56 |
| 30 düğüm, 1000 m, 150 m (EMARL) | 2,18 | %14 | 94 | 89 | 81 | 73 |

Yüzdeler yalnız bağlı çiftler içindir. Hareket, kuyruk ve rota onarımı hesapta yoktur; bu tablo kanıt değil, zorluk göstergesidir.

## Metinlerdeki tutarsızlıklar ve boşluklar
- Yazdanypoor: menzil, akış sayısı, tekrar sayısı, güven aralığı yok. Üç saldırgan oranı için tek sonuç verilmiş.
- D-DQN: 200 s / 10 tohum ile 500 s / 15 tekrar; SUMO ile random waypoint aynı metinde. Akış sayısı ve uç seçimi yok. Düzgün dağılımda çiftlerin yalnız yaklaşık %81'i bağlı, savunmasız beklenen teslim %34 iken DSR %76-82 bildirilmiş.
- EMARL: 30 İHA için saldırısız ölçek tablosu ile saldırılı karşılaştırma tablosu aynı değeri (%94,1) veriyor. Verilen menzilde 2B düzgün dağılımda çiftlerin yalnız %14-42'si bağlı; yerleşim ayrıntısı verilmemiş.
- Üçü için yaptığımız aramada geri çekme veya düzeltme kaydı görülmedi; dergi kayıtları ayrıca kontrol edilmedi.
