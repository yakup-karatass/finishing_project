# Saldırgan tespiti

Oranlar yüzde, süreler saniye. Parantez içinde düğüm veya süre sayısı.
Yanlış alarm ve dengeli doğruluk kanıtlı aracılarda, doğruluk tüm aracılarda ölçülür.
Süre saldırı başladıktan sonraki ilk kanıttan sayılır. Saldırıdan önce yanan alarm tespit sayılmaz.
En az 10 paket alan saldırganlar ana ölçüdür. Trafik almayan saldırgan pasif gözlemle bulunamaz.
Yeni paket sayısı beş saniyelik kayan sayaçtan geri hesaplanır.

| Yöntem | Algılayıcı | ≥10 | Tümü | Yanlış | Doğruluk | Dengeli | Kesinlik | Saldırı öncesi yanlış | Saldırısız yanlış | Ortanca | %90 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fz Önce | Eşik | 22.6 (177) | 6.8 (600) | 7.1 (567) | 77.3 (2640) | 57.3 (751) | 48.2 (85) | 0.2 (2640) | 1.2 (600) | 3.5 (40) | 5.0 (40) |
| fz Sonra | SPRT | 44.6 (177) | 13.2 (600) | 3.9 (567) | 79.4 (2640) | 69.5 (751) | 73.1 (108) | 0.5 (2640) | 1.7 (600) | 1.5 (79) | 5.5 (79) |
| fm Önce | Eşik | 25.5 (184) | 7.8 (600) | 6.0 (582) | 77.7 (2640) | 59.0 (777) | 54.7 (86) | 0.2 (2640) | 0.2 (600) | 3.5 (47) | 8.7 (47) |
| fm Sonra | SPRT | 52.7 (184) | 16.2 (600) | 1.4 (582) | 80.6 (2640) | 74.2 (777) | 86.6 (112) | 0.6 (2640) | 1.8 (600) | 2.0 (97) | 8.7 (97) |
| rl Önce | Eşik | 20.4 (157) | 5.7 (600) | 7.5 (585) | 76.9 (2640) | 55.2 (763) | 38.2 (89) | 0.7 (2640) | 0.5 (600) | 3.5 (32) | 6.5 (32) |
| rl Sonra | SPRT | 54.8 (157) | 14.5 (600) | 9.9 (585) | 78.3 (2640) | 69.5 (763) | 55.4 (157) | 1.0 (2640) | 1.7 (600) | 1.0 (87) | 5.2 (87) |
| ai Önce | Eşik | 29.8 (161) | 8.0 (600) | 0.8 (476) | 78.9 (2640) | 65.3 (629) | 90.6 (53) | 0.0 (2640) | 0.0 (600) | 4.0 (48) | 6.5 (48) |
| ai Sonra | SPRT | 34.8 (161) | 9.3 (600) | 1.7 (476) | 79.1 (2640) | 67.5 (629) | 87.5 (64) | 0.1 (2640) | 0.7 (600) | 2.0 (56) | 8.8 (56) |

## %25 paket düşürme

Sabit ve hareketli ağlar birlikte. Farklar aynı yerleşimde fz’ye göre yüzde puandır.
Aralıklar yerleşim kümeli %95 güven aralıklarıdır.

| Yöntem | Teslim (%) | Fark |
|---|---|---|
| fz | 77.68 [73.49, 81.69] | 0.00 [0.00, 0.00] |
| fm | 79.05 [75.36, 82.57] | 1.36 [-0.84, 3.92] |
| rl | 79.26 [75.89, 82.92] | 1.58 [-1.15, 4.66] |
| ai | 75.71 [71.02, 80.29] | -1.97 [-7.07, 3.03] |
| karma | 79.23 [74.93, 82.75] | 1.55 [-2.05, 5.12] |
