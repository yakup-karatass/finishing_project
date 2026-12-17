# Yönlendirme kararlılığı

%95 güven aralıkları köşeli, topoloji sayıları normal parantezde. 10000 küme örneklemesi, tohum 42.
Aynı deney, koşul, düğüm sayısı, yerleşim ve simülasyon tohumu eşleştirildi. Oranlar 0–1, PDR ve APDR yüzde.
Seçimde mevcut aday ve tohumların ortak saldırı koşuları kullanıldı. Eşleşen 672, eşleşmeyen 0.
Bozuk satır: 0. Verisi olmayan takımlar: yok.

## Seçim · en kötü eğitim tohumu

Yöntem|Politikalar|Saldırısız kayıp (puan)|≤ 1 puan|APDR
---|---|---|---|---
Yalnız Fuzzy|Yalnız Fuzzy|0 [0, 0] (12)|Evet|59.49 [53.69, 64.58] (12)
Eski Fuzzy-MAPPO|Eski Fuzzy-MAPPO|-1.264 [-2.668, -0.07886] (12)|Evet|60.16 [53.54, 66.21] (12)
Fuzzy-MAPPO (RL etkin)|Fuzzy-MAPPO (RL etkin) (tohum 3)|-0.6046 [-2.712, 1.332] (12)|Evet|60.32 [53.68, 67.4] (12)
Hafızalı Fuzzy-MAPPO (AI)|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|-0.5674 [-2.933, 1.669] (12)|Evet|64.23 [60.27, 68.1] (12)

Sıralama: Hafızalı Fuzzy-MAPPO (AI), Fuzzy-MAPPO (RL etkin), Eski Fuzzy-MAPPO, Yalnız Fuzzy. İlk iki arasındaki fark (puan): 3.909 [-0.676, 8.224] (12). Farkın %95 güven aralığı sıfırı içerdiği için daha basit olan Fuzzy-MAPPO (RL etkin) seçildi.

## Duyarlılık · tohum ortalaması

Yöntem|Politikalar|Saldırısız kayıp (puan)|≤ 1 puan|APDR
---|---|---|---|---
Yalnız Fuzzy|Yalnız Fuzzy|0 [0, 0] (12)|Evet|59.49 [53.69, 64.58] (12)
Eski Fuzzy-MAPPO|Eski Fuzzy-MAPPO|-1.264 [-2.668, -0.07886] (12)|Evet|60.16 [53.54, 66.21] (12)
Fuzzy-MAPPO (RL etkin)|Fuzzy-MAPPO (RL etkin) (tohum 1), Fuzzy-MAPPO (RL etkin) (tohum 2), Fuzzy-MAPPO (RL etkin) (tohum 3)|-0.4228 [-2.446, 1.463] (12)|Evet|62.2 [55.87, 68.64] (12)
Hafızalı Fuzzy-MAPPO (AI)|Hafızalı Fuzzy-MAPPO (AI) (tohum 1), Hafızalı Fuzzy-MAPPO (AI) (tohum 2), Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|-0.866 [-3.331, 1.27] (12)|Evet|65.58 [60.89, 70.26] (12)

Sıralama: Hafızalı Fuzzy-MAPPO (AI), Fuzzy-MAPPO (RL etkin), Eski Fuzzy-MAPPO, Yalnız Fuzzy. İlk iki arasındaki fark (puan): 3.381 [1.228, 5.555] (12). Hafızalı Fuzzy-MAPPO (AI) en yüksek puanı aldı ve farkın %95 güven aralığı sıfırı dışladığı için seçildi.

## Kararlılık

Yöntem|APDR|Tohum SS|P10|Çöküş|En kötü koşul|APDR|Değişim/akış·s
---|---|---|---|---|---|---|---
Hafızalı Fuzzy-MAPPO (AI)|65.58 [60.89, 70.26] (12)|2.126|45.47|0 [0, 0] (12)|hareketli5_bh|57.59 [51.97, 63.1] (12)|0.4064 [0.3316, 0.4908] (12)
Eski Fuzzy-MAPPO|60.16 [53.54, 66.21] (12)|–|30.24|0.03571 [0, 0.09524] (12)|sabit_bh|47.28 [32.94, 63.06] (12)|0.7917 [0.6509, 0.9541] (12)
Yalnız Fuzzy|59.49 [53.69, 64.58] (12)|–|31.04|0.04762 [0, 0.119] (12)|sabit_bh|41.49 [26.25, 58.13] (12)|0.9136 [0.7602, 1.075] (12)
Fuzzy-MAPPO (RL etkin)|62.2 [55.87, 68.64] (12)|1.984|33.25|0.01984 [0, 0.05159] (12)|hareketli3_bh|54.17 [45.97, 61.5] (12)|2.204 [1.927, 2.511] (12)

SS, tohum ortalamalarının örneklem standart sapmasıdır. SS ve P10, APDR ile aynı topolojileri kullanır. Çöküş, APDR < %20 demektir.

## Öğrenme ve bulanık katkı

Etki|Koşul|Çift|APDR farkı (puan)
---|---|---|---
Öğrenme|hareketli1_bh|12|9.03 [-0.07122, 18.15] (12)
Öğrenme|hareketli3_bh|12|11.2 [4.831, 16.86] (12)
Öğrenme|hareketli3_gh25|12|-2.359 [-7.183, 2.032] (12)
Öğrenme|hareketli5_bh|12|4.547 [-1.108, 10.33] (12)
Öğrenme|sabit_bh|12|22.07 [14.66, 28.82] (12)
Öğrenme|sabit_gh25|12|0.5897 [-2.707, 3.986] (12)
Öğrenme|sabit_gh50|12|0.2415 [-5.144, 5.577] (12)
Öğrenme|Tümü|84|6.474 [4.341, 8.621] (12)
Bulanık katkı|hareketli1_bh|0|–
Bulanık katkı|hareketli3_bh|12|-1.591 [-7.417, 4.092] (12)
Bulanık katkı|hareketli3_gh25|12|-1.385 [-6.415, 4.241] (12)
Bulanık katkı|hareketli5_bh|0|–
Bulanık katkı|sabit_bh|12|-15.54 [-25.19, -4.703] (12)
Bulanık katkı|sabit_gh25|12|-0.5399 [-5.591, 4.71] (12)
Bulanık katkı|sabit_gh50|0|–
Bulanık katkı|Tümü|48|-4.765 [-7.877, -1.753] (12)

Öğrenme, RL etkin model ile eğitimsiz sürümünün farkıdır. Bulanık katkı, aynı tohumda hafızalı modelin bulanık girdileri açık ve kapalı sürümlerinin farkıdır.

## Hareketlilik

Koşul|Hız (m/s)|Yöntem|PDR|APDR
---|---|---|---|---
hareketli1_bh|1|Hafızalı Fuzzy-MAPPO (AI)|77.51 [70.93, 83.99] (12)|68.02 [58.52, 77.16] (12)
hareketli1_bh|1|Eski Fuzzy-MAPPO|68.01 [59.28, 77.48] (12)|52.74 [39.12, 67.33] (12)
hareketli1_bh|1|Yalnız Fuzzy|68.41 [59.66, 77.19] (12)|53.98 [41.06, 66.72] (12)
hareketli1_bh|1|Fuzzy-MAPPO (RL etkin)|71.64 [63.11, 80.12] (12)|58.46 [45.6, 71.05] (12)
hareketli3_bh|3|Hafızalı Fuzzy-MAPPO (AI)|67.38 [61.96, 72.26] (12)|59.57 [52.82, 65.84] (12)
hareketli3_bh|3|Eski Fuzzy-MAPPO|64.57 [56.55, 72.44] (12)|52.68 [41.33, 64.14] (12)
hareketli3_bh|3|Yalnız Fuzzy|61.91 [54.22, 69.31] (12)|50.88 [39.39, 62.06] (12)
hareketli3_bh|3|Fuzzy-MAPPO (RL etkin)|64.32 [58.61, 69.67] (12)|54.17 [45.97, 61.5] (12)
hareketli3_gh25|3|Hafızalı Fuzzy-MAPPO (AI)|72.33 [68.09, 76.55] (12)|67.68 [62.84, 72.49] (12)
hareketli3_gh25|3|Eski Fuzzy-MAPPO|75.49 [70.52, 80.64] (12)|70.8 [65.26, 76.72] (12)
hareketli3_gh25|3|Yalnız Fuzzy|75.96 [71.23, 80.94] (12)|72.39 [66.3, 78.54] (12)
hareketli3_gh25|3|Fuzzy-MAPPO (RL etkin)|72.74 [68.45, 77.29] (12)|67.59 [62.48, 73.1] (12)
hareketli3_yok|3|Hafızalı Fuzzy-MAPPO (AI)|82.08 [78.72, 85.64] (12)|–
hareketli3_yok|3|AODV|65.07 [55.54, 74.03] (12)|–
hareketli3_yok|3|Eski Fuzzy-MAPPO|82.19 [77.44, 87.21] (12)|–
hareketli3_yok|3|Yalnız Fuzzy|80 [73.49, 86.18] (12)|–
hareketli3_yok|3|Fuzzy-MAPPO (RL etkin)|80.63 [76.84, 84.31] (12)|–
hareketli5_bh|5|Hafızalı Fuzzy-MAPPO (AI)|64.94 [60.67, 69.22] (12)|57.59 [51.97, 63.1] (12)
hareketli5_bh|5|Eski Fuzzy-MAPPO|62.11 [55.4, 68.59] (12)|53.29 [43.72, 62.21] (12)
hareketli5_bh|5|Yalnız Fuzzy|63.67 [58.58, 68.87] (12)|55.77 [48.66, 62.75] (12)
hareketli5_bh|5|Fuzzy-MAPPO (RL etkin)|63.68 [58.21, 68.91] (12)|55.68 [47.93, 63.33] (12)
sabit_bh|0|Hafızalı Fuzzy-MAPPO (AI)|76.63 [71.38, 82.35] (12)|62.52 [54.04, 71.76] (12)
sabit_bh|0|Eski Fuzzy-MAPPO|67.47 [58.61, 77.23] (12)|47.28 [32.94, 63.06] (12)
sabit_bh|0|Yalnız Fuzzy|63.75 [54.37, 74.07] (12)|41.49 [26.25, 58.13] (12)
sabit_bh|0|Fuzzy-MAPPO (RL etkin)|72.76 [63.67, 82.12] (12)|55.86 [41.17, 71.01] (12)
sabit_gh25|0|Hafızalı Fuzzy-MAPPO (AI)|86.9 [83.95, 90.22] (12)|79.24 [74.52, 84.58] (12)
sabit_gh25|0|Eski Fuzzy-MAPPO|87.3 [84.2, 90.97] (12)|79.43 [74.46, 85.34] (12)
sabit_gh25|0|Yalnız Fuzzy|87.07 [83.99, 90.72] (12)|79.23 [74.34, 85.01] (12)
sabit_gh25|0|Fuzzy-MAPPO (RL etkin)|87.37 [83.88, 91.12] (12)|79.67 [74.1, 85.67] (12)
sabit_gh50|0|Hafızalı Fuzzy-MAPPO (AI)|77.85 [73.03, 83.37] (12)|64.41 [56.63, 73.43] (12)
sabit_gh50|0|Eski Fuzzy-MAPPO|78.36 [73.05, 84.73] (12)|64.9 [56.32, 75.21] (12)
sabit_gh50|0|Yalnız Fuzzy|76.85 [71.39, 83.33] (12)|62.7 [53.84, 73.08] (12)
sabit_gh50|0|Fuzzy-MAPPO (RL etkin)|77.73 [71.51, 84.33] (12)|63.94 [53.9, 74.62] (12)
sabit_yok|0|Hafızalı Fuzzy-MAPPO (AI)|99.12 [98.39, 99.7] (12)|–
sabit_yok|0|AODV|99.77 [99.61, 99.89] (12)|–
sabit_yok|0|Eski Fuzzy-MAPPO|99.82 [99.72, 99.91] (12)|–
sabit_yok|0|Yalnız Fuzzy|99.47 [98.76, 99.89] (12)|–
sabit_yok|0|Fuzzy-MAPPO (RL etkin)|99.69 [99.48, 99.87] (12)|–



## Tespit · trafik alan saldırganlar

Yöntem|İşaretlenen oranı|Medyan (s)|P90 (s)|Süre topolojileri|Yanlış alarm|Tüm adaylarda duyarlılık
---|---|---|---|---|---|---
Hafızalı Fuzzy-MAPPO (AI)|0.2944 [0.261, 0.334] (12)|4|5.8|12|0 [0, 0] (12)|0.02384 [0.01983, 0.02774] (12)
Eski Fuzzy-MAPPO|0.2132 [0.1793, 0.2465] (12)|4.3|5.96|12|0.008929 [0.005489, 0.01241] (12)|0.02048 [0.01602, 0.02548] (12)
Yalnız Fuzzy|0.2018 [0.165, 0.247] (12)|4.4|8.02|12|0.01605 [0.008756, 0.02357] (12)|0.01985 [0.0151, 0.02452] (12)
Fuzzy-MAPPO (RL etkin)|0.1435 [0.1211, 0.1647] (12)|4.4|7.1|12|0.008384 [0.006392, 0.01029] (12)|0.01202 [0.008505, 0.01507] (12)

Hafızalı Fuzzy-MAPPO (AI) saldırı olasılığını (≥ 0,5), diğer adaylar Mamdani riskini (≥ 0,60) kullanır. Süreler yalnız işaretlenen çiftler içindir.

## Kaçış · Kaplan–Meier

Yöntem|Topoloji|Akış|Sansürlü|Medyan (s)|1 s|2 s|5 s
---|---|---|---|---|---|---|---
Hafızalı Fuzzy-MAPPO (AI)|12|587|186|5.3|0.1267|0.2247|0.4957
Eski Fuzzy-MAPPO|12|206|76|4.9|0.2194|0.3091|0.5056
Yalnız Fuzzy|12|203|83|6.4|0.1823|0.266|0.4539
Fuzzy-MAPPO (RL etkin)|12|619|225|5.2|0.1511|0.2608|0.4918

Oranlar belirtilen sürede kaçan akışları gösterir. İzlem dışı süreler boş bırakıldı.

## Yapay gecikme

Politika|Süre (s)|APDR|0 saniyeye göre kayıp (puan)
---|---|---|---
Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|0|55.56 [47.44, 63.81] (12)|0 [0, 0] (12)
Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|1|60.42 [47.43, 74.47] (12)|-4.859 [-14.61, 4.305] (12)
Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|2|57.32 [46.33, 68.63] (12)|-1.755 [-7.794, 3.843] (12)
Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|4|53.4 [41.15, 65.84] (12)|2.16 [-7.282, 11.37] (12)
Yalnız Fuzzy|0|41.49 [26.25, 58.13] (12)|0 [0, 0] (12)
Yalnız Fuzzy|1|39.11 [23.96, 55.49] (12)|2.38 [-1.677, 7.289] (12)
Yalnız Fuzzy|2|37.8 [23.8, 53.1] (12)|3.687 [-0.6181, 8.475] (12)
Yalnız Fuzzy|4|39.16 [27.37, 53.16] (12)|2.33 [-3.979, 8.753] (12)
Fuzzy-MAPPO (RL etkin) (tohum 1)|0|63.93 [50.75, 78.02] (12)|0 [0, 0] (12)
Fuzzy-MAPPO (RL etkin) (tohum 1)|1|54.94 [40, 70.22] (12)|8.987 [3.645, 15.21] (12)
Fuzzy-MAPPO (RL etkin) (tohum 1)|2|52.99 [39.22, 67.35] (12)|10.94 [4.952, 17.79] (12)
Fuzzy-MAPPO (RL etkin) (tohum 1)|4|51.38 [37.75, 66.43] (12)|12.55 [6.195, 20.89] (12)

Her gecikmede politikalar eşleştirildi. APDR için varsa gecikmesiz koşuyla eşleşen kayıtlar kullanıldı.

## Saldırıya göre zaman

Yöntem|Saniye|Teslim (%)|Kayıp paket/s
---|---|---|---
Hafızalı Fuzzy-MAPPO (AI)|-6|88.1 [82.59, 92.72] (12)|–
Hafızalı Fuzzy-MAPPO (AI)|-5|90.99 [87.37, 94.4] (12)|–
Hafızalı Fuzzy-MAPPO (AI)|-4|90.4 [85.77, 94.13] (12)|–
Hafızalı Fuzzy-MAPPO (AI)|-3|90.02 [87.04, 92.71] (12)|–
Hafızalı Fuzzy-MAPPO (AI)|-2|86.97 [84.79, 89.02] (12)|–
Hafızalı Fuzzy-MAPPO (AI)|-1|92 [88.83, 95.55] (12)|–
Hafızalı Fuzzy-MAPPO (AI)|0|47.81 [41.21, 54.89] (12)|37.58 [32.48, 42.33] (12)
Hafızalı Fuzzy-MAPPO (AI)|1|50.69 [43.22, 58.83] (12)|36.98 [30.88, 42.58] (12)
Hafızalı Fuzzy-MAPPO (AI)|2|53.86 [47.55, 61.03] (12)|33.22 [28.06, 37.76] (12)
Hafızalı Fuzzy-MAPPO (AI)|3|57.52 [50.98, 64.33] (12)|31.86 [26.75, 36.77] (12)
Hafızalı Fuzzy-MAPPO (AI)|4|65.54 [58.86, 72.59] (12)|24.81 [19.73, 29.62] (12)
Hafızalı Fuzzy-MAPPO (AI)|5|67.01 [61.96, 72.65] (12)|23.75 [19.69, 27.39] (12)
Hafızalı Fuzzy-MAPPO (AI)|6|68.57 [64.21, 73.76] (12)|23.57 [19.68, 26.84] (12)
Hafızalı Fuzzy-MAPPO (AI)|7|69.64 [65.11, 74.59] (12)|21.86 [18.29, 25.12] (12)
Hafızalı Fuzzy-MAPPO (AI)|8|70.86 [66.78, 74.75] (12)|21.86 [18.94, 24.92] (12)
Hafızalı Fuzzy-MAPPO (AI)|9|74.13 [69.15, 79.1] (12)|18.63 [15.05, 22.21] (12)
Hafızalı Fuzzy-MAPPO (AI)|10|68.6 [64.32, 73.26] (12)|23.55 [20.06, 26.76] (12)
Hafızalı Fuzzy-MAPPO (AI)|11|73.57 [69.52, 77.38] (12)|19.03 [16.29, 21.95] (12)
Hafızalı Fuzzy-MAPPO (AI)|12|69.79 [65.24, 74.05] (12)|21.75 [18.68, 25.02] (12)
Hafızalı Fuzzy-MAPPO (AI)|13|69.9 [63.33, 75.89] (12)|22.57 [18.08, 27.5] (12)
Hafızalı Fuzzy-MAPPO (AI)|14|72.4 [67.38, 76.69] (12)|19.87 [16.78, 23.49] (12)
Hafızalı Fuzzy-MAPPO (AI)|15|69.49 [64.64, 73.81] (12)|22.88 [19.64, 26.52] (12)
Hafızalı Fuzzy-MAPPO (AI)|16|89.42 [85.85, 93.26] (12)|7.619 [4.849, 10.19] (12)
Hafızalı Fuzzy-MAPPO (AI)|17|89.32 [84.01, 94.47] (12)|7.69 [3.984, 11.52] (12)
Hafızalı Fuzzy-MAPPO (AI)|18|88.97 [85.93, 91.93] (12)|8.27 [6.052, 10.56] (12)
Hafızalı Fuzzy-MAPPO (AI)|19|89.72 [86.75, 92.33] (12)|7.401 [5.52, 9.54] (12)
Eski Fuzzy-MAPPO|-6|90.61 [86.06, 94.92] (12)|–
Eski Fuzzy-MAPPO|-5|93.8 [90.2, 97.06] (12)|–
Eski Fuzzy-MAPPO|-4|90.1 [86.14, 93.84] (12)|–
Eski Fuzzy-MAPPO|-3|93.06 [89.88, 96.15] (12)|–
Eski Fuzzy-MAPPO|-2|87.52 [83.37, 91.79] (12)|–
Eski Fuzzy-MAPPO|-1|92.71 [87.24, 97.78] (12)|–
Eski Fuzzy-MAPPO|0|52.51 [44.03, 60.32] (12)|34.19 [28.57, 40.3] (12)
Eski Fuzzy-MAPPO|1|54.48 [46.68, 61.76] (12)|34.14 [28.68, 39.99] (12)
Eski Fuzzy-MAPPO|2|55.27 [48.93, 61.24] (12)|32.2 [27.9, 36.77] (12)
Eski Fuzzy-MAPPO|3|58.21 [51.67, 64.33] (12)|31.35 [26.75, 36.25] (12)
Eski Fuzzy-MAPPO|4|63.67 [58.61, 68.22] (12)|26.15 [22.88, 29.8] (12)
Eski Fuzzy-MAPPO|5|62.33 [57.34, 67.05] (12)|27.12 [23.73, 30.71] (12)
Eski Fuzzy-MAPPO|6|60.92 [55.36, 65.92] (12)|29.31 [25.56, 33.48] (12)
Eski Fuzzy-MAPPO|7|59.57 [52.51, 66.34] (12)|29.11 [24.24, 34.19] (12)
Eski Fuzzy-MAPPO|8|61.94 [53.9, 68.89] (12)|28.55 [23.33, 34.57] (12)
Eski Fuzzy-MAPPO|9|61.26 [53.72, 68.52] (12)|27.89 [22.67, 33.32] (12)
Eski Fuzzy-MAPPO|10|58.63 [51.16, 65.51] (12)|31.02 [25.87, 36.63] (12)
Eski Fuzzy-MAPPO|11|66.14 [57.37, 73.96] (12)|24.38 [18.75, 30.69] (12)
Eski Fuzzy-MAPPO|12|63 [55.51, 70.59] (12)|26.64 [21.18, 32.04] (12)
Eski Fuzzy-MAPPO|13|62.87 [54.21, 71.25] (12)|27.85 [21.56, 34.35] (12)
Eski Fuzzy-MAPPO|14|61.51 [52.89, 69.83] (12)|27.71 [21.73, 33.92] (12)
Eski Fuzzy-MAPPO|15|60.4 [54.79, 66.02] (12)|29.7 [25.49, 33.91] (12)
Eski Fuzzy-MAPPO|16|90.91 [87.53, 94.25] (12)|6.548 [4.143, 8.976] (12)
Eski Fuzzy-MAPPO|17|90.41 [86.24, 94.48] (12)|6.905 [3.976, 9.905] (12)
Eski Fuzzy-MAPPO|18|89.33 [85.68, 92.59] (12)|8 [5.56, 10.74] (12)
Eski Fuzzy-MAPPO|19|89.22 [86.11, 92.18] (12)|7.762 [5.631, 10] (12)
Yalnız Fuzzy|-6|88.71 [83.99, 93.34] (12)|–
Yalnız Fuzzy|-5|91.35 [87.93, 94.71] (12)|–
Yalnız Fuzzy|-4|88.57 [84.95, 92.32] (12)|–
Yalnız Fuzzy|-3|89.09 [85.96, 92.28] (12)|–
Yalnız Fuzzy|-2|84.65 [79.41, 89.38] (12)|–
Yalnız Fuzzy|-1|92.81 [88.1, 97.69] (12)|–
Yalnız Fuzzy|0|56.51 [50.81, 61.72] (12)|31.31 [27.56, 35.42] (12)
Yalnız Fuzzy|1|55.6 [48.89, 62.37] (12)|33.3 [28.23, 38.33] (12)
Yalnız Fuzzy|2|54.79 [49.16, 60.52] (12)|32.55 [28.43, 36.61] (12)
Yalnız Fuzzy|3|56.57 [51.46, 61.71] (12)|32.57 [28.71, 36.4] (12)
Yalnız Fuzzy|4|63.82 [56.71, 70.55] (12)|26.05 [21.2, 31.17] (12)
Yalnız Fuzzy|5|63.31 [55.67, 70.95] (12)|26.42 [20.92, 31.92] (12)
Yalnız Fuzzy|6|60.52 [53.82, 66.78] (12)|29.61 [24.92, 34.63] (12)
Yalnız Fuzzy|7|59.92 [52.78, 66.22] (12)|28.86 [24.32, 34] (12)
Yalnız Fuzzy|8|57.86 [52.06, 62.6] (12)|31.61 [28.05, 35.95] (12)
Yalnız Fuzzy|9|60.17 [53.49, 66.75] (12)|28.68 [23.94, 33.49] (12)
Yalnız Fuzzy|10|58.11 [51.98, 62.92] (12)|31.42 [27.81, 36.01] (12)
Yalnız Fuzzy|11|61.87 [55.29, 66.8] (12)|27.45 [23.9, 32.19] (12)
Yalnız Fuzzy|12|60.85 [54.15, 66.98] (12)|28.19 [23.77, 33.01] (12)
Yalnız Fuzzy|13|60.73 [53.56, 67.63] (12)|29.45 [24.27, 34.83] (12)
Yalnız Fuzzy|14|61.43 [55.57, 67.08] (12)|27.77 [23.7, 31.99] (12)
Yalnız Fuzzy|15|60.05 [54.02, 65.75] (12)|29.96 [25.69, 34.49] (12)
Yalnız Fuzzy|16|90.72 [87.63, 94.1] (12)|6.679 [4.25, 8.905] (12)
Yalnız Fuzzy|17|91.02 [87.22, 94.96] (12)|6.464 [3.631, 9.202] (12)
Yalnız Fuzzy|18|91.21 [88.11, 94.14] (12)|6.595 [4.393, 8.917] (12)
Yalnız Fuzzy|19|89.07 [85.75, 92.51] (12)|7.869 [5.393, 10.26] (12)
Fuzzy-MAPPO (RL etkin)|-6|88.36 [83.86, 92.82] (12)|–
Fuzzy-MAPPO (RL etkin)|-5|91.28 [87.47, 94.91] (12)|–
Fuzzy-MAPPO (RL etkin)|-4|89.38 [85.34, 92.97] (12)|–
Fuzzy-MAPPO (RL etkin)|-3|90.81 [88.12, 93.38] (12)|–
Fuzzy-MAPPO (RL etkin)|-2|86.68 [82.96, 89.4] (12)|–
Fuzzy-MAPPO (RL etkin)|-1|92.91 [88.08, 96.58] (12)|–
Fuzzy-MAPPO (RL etkin)|0|52.41 [45.22, 60.46] (12)|34.26 [28.47, 39.44] (12)
Fuzzy-MAPPO (RL etkin)|1|52.88 [46.3, 60.72] (12)|35.34 [29.46, 40.27] (12)
Fuzzy-MAPPO (RL etkin)|2|53.1 [46.52, 60.37] (12)|33.77 [28.53, 38.5] (12)
Fuzzy-MAPPO (RL etkin)|3|53.02 [46.43, 59.51] (12)|35.23 [30.36, 40.17] (12)
Fuzzy-MAPPO (RL etkin)|4|63.53 [56.19, 70.19] (12)|26.26 [21.46, 31.54] (12)
Fuzzy-MAPPO (RL etkin)|5|64.53 [58.23, 70.92] (12)|25.54 [20.94, 30.07] (12)
Fuzzy-MAPPO (RL etkin)|6|64.51 [57.94, 71.72] (12)|26.62 [21.21, 31.54] (12)
Fuzzy-MAPPO (RL etkin)|7|63.57 [56.82, 70.95] (12)|26.23 [20.92, 31.09] (12)
Fuzzy-MAPPO (RL etkin)|8|64.29 [57.6, 70.99] (12)|26.79 [21.75, 31.8] (12)
Fuzzy-MAPPO (RL etkin)|9|66.6 [59.33, 73.58] (12)|24.05 [19.02, 29.29] (12)
Fuzzy-MAPPO (RL etkin)|10|63.51 [57.16, 69.08] (12)|27.37 [23.19, 32.13] (12)
Fuzzy-MAPPO (RL etkin)|11|70.38 [62.76, 78.35] (12)|21.33 [15.59, 26.81] (12)
Fuzzy-MAPPO (RL etkin)|12|67.87 [62.33, 73.53] (12)|23.13 [19.06, 27.12] (12)
Fuzzy-MAPPO (RL etkin)|13|66.58 [59.48, 73.33] (12)|25.06 [20, 30.39] (12)
Fuzzy-MAPPO (RL etkin)|14|64.99 [57.79, 71.65] (12)|25.21 [20.41, 30.39] (12)
Fuzzy-MAPPO (RL etkin)|15|63.67 [57.74, 69.72] (12)|27.25 [22.71, 31.69] (12)
Fuzzy-MAPPO (RL etkin)|16|91.09 [88.84, 93.5] (12)|6.417 [4.679, 8.036] (12)
Fuzzy-MAPPO (RL etkin)|17|89.14 [85.04, 92.94] (12)|7.821 [5.083, 10.77] (12)
Fuzzy-MAPPO (RL etkin)|18|90.68 [88.39, 93.17] (12)|6.992 [5.123, 8.706] (12)
Fuzzy-MAPPO (RL etkin)|19|90.51 [88.37, 92.84] (12)|6.829 [5.155, 8.377] (12)



## Enerji ve gecikme

Koşul|Yöntem|J/teslim edilen bit|Gecikme (ms)
---|---|---|---
Saldırı|Hafızalı Fuzzy-MAPPO (AI)|0.0002886 [0.0002776, 0.0003012] (12)|21.29 [15.65, 27.37] (12)
Saldırı|Eski Fuzzy-MAPPO|0.0002997 [0.0002848, 0.0003193] (12)|14.04 [11.17, 16.93] (12)
Saldırı|Yalnız Fuzzy|0.0003032 [0.0002905, 0.0003198] (12)|13.89 [10.46, 17.63] (12)
Saldırı|Fuzzy-MAPPO (RL etkin)|0.0002959 [0.0002808, 0.000313] (12)|16.08 [12.54, 19.9] (12)
Saldırısız|Hafızalı Fuzzy-MAPPO (AI)|0.0002384 [0.0002337, 0.0002432] (12)|23.25 [17.05, 29.88] (12)
Saldırısız|AODV|0.0002617 [0.0002481, 0.0002776] (12)|18.6 [14.74, 24.54] (12)
Saldırısız|Eski Fuzzy-MAPPO|0.0002372 [0.0002308, 0.0002436] (12)|19.1 [10.92, 31.89] (12)
Saldırısız|Yalnız Fuzzy|0.0002406 [0.0002327, 0.0002495] (12)|21.34 [11.78, 36.54] (12)
Saldırısız|Fuzzy-MAPPO (RL etkin)|0.0002394 [0.0002345, 0.0002448] (12)|16.9 [12.77, 21.44] (12)

Paket yükü 512 bayt.

## Köşeden köşeye

Düğüm|Koşul|Politika|PDR|APDR|Yol (atlama)
---|---|---|---|---|---
100|uzun_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|63.24 [52.2, 74.01] (12)|40.37 [22.5, 57.87] (12)|9.825 [9.458, 10.24] (12)
100|uzun_bh|Eski Fuzzy-MAPPO|53.5 [45.42, 62.29] (12)|24.61 [11.58, 38.8] (12)|9.306 [9.132, 9.506] (12)
100|uzun_bh|Yalnız Fuzzy|58.27 [48.37, 69.17] (12)|32.35 [16.36, 50] (12)|9.307 [9.133, 9.506] (12)
100|uzun_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|73.08 [64.51, 81.62] (12)|56.32 [42.42, 70.19] (12)|9.797 [9.478, 10.12] (12)
100|uzun_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|75.34 [70.65, 80.72] (12)|59.92 [52.24, 68.73] (12)|9.754 [9.477, 10.04] (12)
100|uzun_gh25|Eski Fuzzy-MAPPO|78.54 [75.93, 80.97] (12)|65.16 [60.97, 69.09] (12)|9.311 [9.139, 9.5] (12)
100|uzun_gh25|Yalnız Fuzzy|80.06 [76.08, 83.29] (12)|67.57 [61.1, 72.84] (12)|9.307 [9.133, 9.507] (12)
100|uzun_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|82.18 [77, 87.13] (12)|71.3 [62.84, 79.34] (12)|9.38 [9.176, 9.602] (12)
100|uzun_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|99.87 [99.77, 99.95] (12)|–|9.703 [9.467, 9.93] (12)
100|uzun_yok|AODV|98.37 [97.46, 99.18] (12)|–|–
100|uzun_yok|Eski Fuzzy-MAPPO|99.84 [99.74, 99.92] (12)|–|9.323 [9.141, 9.532] (12)
100|uzun_yok|Yalnız Fuzzy|99.84 [99.76, 99.91] (12)|–|9.316 [9.147, 9.508] (12)
100|uzun_yok|Fuzzy-MAPPO (RL etkin) (tohum 1)|99.72 [99.61, 99.83] (12)|–|9.384 [9.174, 9.618] (12)



## Ölçek

Düğüm|Koşul|Politika|PDR|APDR|Yol (atlama)
---|---|---|---|---|---
100|hareketli3_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|65.14 [59.57, 69.92] (12)|61.81 [55.04, 67.07] (12)|5.162 [4.725, 5.633] (12)
100|hareketli3_bh|Eski Fuzzy-MAPPO|58.13 [52.62, 63.31] (12)|44.33 [37.75, 50.36] (12)|4.217 [3.894, 4.606] (12)
100|hareketli3_bh|Yalnız Fuzzy|57.41 [51.31, 63.07] (12)|46.59 [37.8, 54.75] (12)|4.208 [3.871, 4.604] (12)
100|hareketli3_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|62.69 [56.34, 68.44] (12)|55.84 [48.44, 62.57] (12)|4.634 [4.248, 5.066] (12)
200|hareketli3_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|61.11 [52.39, 69.12] (12)|53.99 [43.73, 63.62] (12)|5.781 [5.204, 6.365] (12)
200|hareketli3_bh|Eski Fuzzy-MAPPO|53.33 [43.68, 62.01] (12)|45.21 [34.24, 55.38] (12)|4.95 [4.48, 5.435] (12)
200|hareketli3_bh|Yalnız Fuzzy|49.3 [39.55, 58.71] (12)|39.77 [28.26, 50.96] (12)|4.977 [4.494, 5.477] (12)
200|hareketli3_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|52.66 [44.78, 59.6] (12)|44.55 [34.51, 52.82] (12)|5.449 [4.97, 5.954] (12)
100|hareketli3_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|64.02 [59.91, 68.64] (12)|62.64 [57.89, 67.57] (12)|5.2 [4.792, 5.662] (12)
100|hareketli3_gh25|Eski Fuzzy-MAPPO|67.46 [63.2, 72.16] (12)|60.15 [54.99, 65.5] (12)|4.2 [3.855, 4.614] (12)
100|hareketli3_gh25|Yalnız Fuzzy|68.03 [63.06, 72.81] (12)|62.26 [56.25, 68.46] (12)|4.228 [3.876, 4.651] (12)
100|hareketli3_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|70.59 [65.18, 75.47] (12)|67.81 [61.98, 73.49] (12)|4.618 [4.258, 5.015] (12)
200|hareketli3_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|63.92 [57, 69.83] (12)|60.71 [52.01, 68.48] (12)|5.75 [5.182, 6.346] (12)
200|hareketli3_gh25|Eski Fuzzy-MAPPO|62.76 [55.53, 69.41] (12)|59.51 [51.98, 66.42] (12)|4.986 [4.503, 5.496] (12)
200|hareketli3_gh25|Yalnız Fuzzy|60.94 [52.68, 68.79] (12)|59.13 [50.55, 66.71] (12)|4.974 [4.514, 5.454] (12)
200|hareketli3_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|61.08 [54.34, 68.17] (12)|58.5 [52.02, 65.24] (12)|5.462 [4.922, 6.028] (12)
100|sabit_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|80.16 [74.15, 86.3] (12)|68.18 [58.55, 77.97] (12)|5.327 [4.949, 5.753] (12)
100|sabit_bh|Eski Fuzzy-MAPPO|71.16 [63.09, 78.89] (12)|53.3 [40.24, 65.83] (12)|5.09 [4.779, 5.45] (12)
100|sabit_bh|Yalnız Fuzzy|71.76 [63.97, 79.17] (12)|54.32 [41.71, 66.38] (12)|5.097 [4.783, 5.461] (12)
100|sabit_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|79.6 [73.13, 85.61] (12)|66.92 [56.54, 76.58] (12)|5.265 [4.936, 5.664] (12)
100|sabit_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|89.2 [86.07, 92.4] (12)|82.46 [77.38, 87.65] (12)|5.199 [4.864, 5.571] (12)
100|sabit_gh25|Eski Fuzzy-MAPPO|86.17 [82.18, 89.74] (12)|77.66 [71.2, 83.47] (12)|5.107 [4.792, 5.468] (12)
100|sabit_gh25|Yalnız Fuzzy|87.58 [83.03, 91.35] (12)|79.97 [72.63, 86.07] (12)|5.095 [4.781, 5.456] (12)
100|sabit_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|86.36 [82.61, 89.32] (12)|77.91 [71.83, 82.67] (12)|5.184 [4.852, 5.555] (12)



## Koşu dökümü

Deney|Düğüm|Koşul|Politika|Başarılı|Topoloji|Hata|Eksik
---|---|---|---|---|---|---|---
gecikme|50|gecikme0|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
gecikme|50|gecikme0|Yalnız Fuzzy|12|12|0|0
gecikme|50|gecikme0|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
gecikme|50|gecikme1|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
gecikme|50|gecikme1|Yalnız Fuzzy|12|12|0|0
gecikme|50|gecikme1|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
gecikme|50|gecikme2|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
gecikme|50|gecikme2|Yalnız Fuzzy|12|12|0|0
gecikme|50|gecikme2|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
gecikme|50|gecikme4|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
gecikme|50|gecikme4|Yalnız Fuzzy|12|12|0|0
gecikme|50|gecikme4|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
olcek|100|hareketli3_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
olcek|100|hareketli3_bh|Eski Fuzzy-MAPPO|12|12|0|0
olcek|100|hareketli3_bh|Yalnız Fuzzy|12|12|0|0
olcek|100|hareketli3_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
olcek|100|hareketli3_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
olcek|100|hareketli3_gh25|Eski Fuzzy-MAPPO|12|12|0|0
olcek|100|hareketli3_gh25|Yalnız Fuzzy|12|12|0|0
olcek|100|hareketli3_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
olcek|100|sabit_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
olcek|100|sabit_bh|Eski Fuzzy-MAPPO|12|12|0|0
olcek|100|sabit_bh|Yalnız Fuzzy|12|12|0|0
olcek|100|sabit_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
olcek|100|sabit_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
olcek|100|sabit_gh25|Eski Fuzzy-MAPPO|12|12|0|0
olcek|100|sabit_gh25|Yalnız Fuzzy|12|12|0|0
olcek|100|sabit_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
olcek|200|hareketli3_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
olcek|200|hareketli3_bh|Eski Fuzzy-MAPPO|12|12|0|0
olcek|200|hareketli3_bh|Yalnız Fuzzy|12|12|0|0
olcek|200|hareketli3_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
olcek|200|hareketli3_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
olcek|200|hareketli3_gh25|Eski Fuzzy-MAPPO|12|12|0|0
olcek|200|hareketli3_gh25|Yalnız Fuzzy|12|12|0|0
olcek|200|hareketli3_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|hareketli1_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|hareketli1_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|hareketli1_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|hareketli1_bh|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|hareketli1_bh|Yalnız Fuzzy|12|12|0|0
stab|50|hareketli1_bh|Eğitimsiz RL (tohum 1)|12|12|0|0
stab|50|hareketli1_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|hareketli1_bh|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|hareketli1_bh|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|hareketli3_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|hareketli3_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|hareketli3_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|hareketli3_bh|Hafızalı model (bulanık girdiler kapalı) (tohum 1)|12|12|0|0
stab|50|hareketli3_bh|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|hareketli3_bh|Yalnız Fuzzy|12|12|0|0
stab|50|hareketli3_bh|Eğitimsiz RL (tohum 1)|12|12|0|0
stab|50|hareketli3_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|hareketli3_bh|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|hareketli3_bh|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|hareketli3_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|hareketli3_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|hareketli3_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|hareketli3_gh25|Hafızalı model (bulanık girdiler kapalı) (tohum 1)|12|12|0|0
stab|50|hareketli3_gh25|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|hareketli3_gh25|Yalnız Fuzzy|12|12|0|0
stab|50|hareketli3_gh25|Eğitimsiz RL (tohum 1)|12|12|0|0
stab|50|hareketli3_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|hareketli3_gh25|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|hareketli3_gh25|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|hareketli3_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|hareketli3_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|hareketli3_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|hareketli3_yok|AODV|12|12|0|0
stab|50|hareketli3_yok|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|hareketli3_yok|Yalnız Fuzzy|12|12|0|0
stab|50|hareketli3_yok|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|hareketli3_yok|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|hareketli3_yok|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|hareketli5_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|hareketli5_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|hareketli5_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|hareketli5_bh|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|hareketli5_bh|Yalnız Fuzzy|12|12|0|0
stab|50|hareketli5_bh|Eğitimsiz RL (tohum 1)|12|12|0|0
stab|50|hareketli5_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|hareketli5_bh|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|hareketli5_bh|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|sabit_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|sabit_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|sabit_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|sabit_bh|Hafızalı model (bulanık girdiler kapalı) (tohum 1)|12|12|0|0
stab|50|sabit_bh|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|sabit_bh|Yalnız Fuzzy|12|12|0|0
stab|50|sabit_bh|Eğitimsiz RL (tohum 1)|12|12|0|0
stab|50|sabit_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|sabit_bh|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|sabit_bh|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|sabit_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|sabit_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|sabit_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|sabit_gh25|Hafızalı model (bulanık girdiler kapalı) (tohum 1)|12|12|0|0
stab|50|sabit_gh25|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|sabit_gh25|Yalnız Fuzzy|12|12|0|0
stab|50|sabit_gh25|Eğitimsiz RL (tohum 1)|12|12|0|0
stab|50|sabit_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|sabit_gh25|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|sabit_gh25|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|sabit_gh50|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|sabit_gh50|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|sabit_gh50|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|sabit_gh50|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|sabit_gh50|Yalnız Fuzzy|12|12|0|0
stab|50|sabit_gh50|Eğitimsiz RL (tohum 1)|12|12|0|0
stab|50|sabit_gh50|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|sabit_gh50|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|sabit_gh50|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
stab|50|sabit_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
stab|50|sabit_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 2)|12|12|0|0
stab|50|sabit_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 3)|12|12|0|0
stab|50|sabit_yok|AODV|12|12|0|0
stab|50|sabit_yok|Eski Fuzzy-MAPPO|12|12|0|0
stab|50|sabit_yok|Yalnız Fuzzy|12|12|0|0
stab|50|sabit_yok|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
stab|50|sabit_yok|Fuzzy-MAPPO (RL etkin) (tohum 2)|12|12|0|0
stab|50|sabit_yok|Fuzzy-MAPPO (RL etkin) (tohum 3)|12|12|0|0
uzun|100|uzun_bh|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
uzun|100|uzun_bh|Eski Fuzzy-MAPPO|12|12|0|0
uzun|100|uzun_bh|Yalnız Fuzzy|12|12|0|0
uzun|100|uzun_bh|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
uzun|100|uzun_gh25|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
uzun|100|uzun_gh25|Eski Fuzzy-MAPPO|12|12|0|0
uzun|100|uzun_gh25|Yalnız Fuzzy|12|12|0|0
uzun|100|uzun_gh25|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0
uzun|100|uzun_yok|Hafızalı Fuzzy-MAPPO (AI) (tohum 1)|12|12|0|0
uzun|100|uzun_yok|AODV|12|12|0|0
uzun|100|uzun_yok|Eski Fuzzy-MAPPO|12|12|0|0
uzun|100|uzun_yok|Yalnız Fuzzy|12|12|0|0
uzun|100|uzun_yok|Fuzzy-MAPPO (RL etkin) (tohum 1)|12|12|0|0

Eksikler, takımda gözlenen yerleşim ve simülasyon tohumu çiftlerine göredir. Hatalar tekrarları içerir. @? bilinmeyen eğitim tohumudur.
