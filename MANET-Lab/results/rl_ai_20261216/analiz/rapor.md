# Ağ büyüdükçe politika etkisi

Fark = politika − fz. rl etkin RL, ai hafif yapay zekâ, fz yalnız bulanık mantık.
PDR ve saldırı PDR farkları yüzde puandır. Gecikmede düşük değer iyidir.
Topolojiler yeniden örneklenerek %95 güven aralığı (GA) hesaplandı.
p değerleri için farkların işareti topoloji bazında rastgele çevrildi.
Holm düzeltmesi tüm PDR ve saldırı PDR testlerini kapsar.
G/B/M galibiyet, beraberlik ve mağlubiyettir. PDR için ±0,5 puan beraberliktir.
Eksik veya bozuk satır sayısı 0.

Deney / durum / saldırı|n|Politika|Ölçüt|Çift|Eksik ölçümden elenen|Topoloji|Ortalama|Referans|Fark|%95 GA|p|Holm p|G/B/M|Sonuç
---|---|---|---|---|---|---|---|---|---|---|---|---|---|---
robust / grayhole_p25 / grayhole|50|ai|PDR|10|0|10|86|87.28|-1.272|[-4.001, 1.472]|0.3953|1|3/1/6|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|ai|Saldırı PDR|10|0|10|77.21|79.49|-2.276|[-6.556, 2.089]|0.346|1|3/1/6|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|ai|Gecikme (ms)|10|0|10|8.151|7.833|0.3176|[-0.4035, 1.188]|0.5659|–|5/0/5|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|fm|PDR|10|0|10|87.75|87.28|0.4784|[-1.267, 2.371]|0.6413|1|5/1/4|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|fm|Saldırı PDR|10|0|10|80.09|79.49|0.5968|[-2.106, 3.402]|0.6875|1|5/1/4|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|fm|Gecikme (ms)|10|0|10|7.986|7.833|0.1531|[-0.6569, 0.8645]|0.6397|–|4/0/6|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|fw|PDR|10|0|10|84.8|87.28|-2.476|[-4.117, -0.8833]|0.02695|1|2/1/7|daha kötü
robust / grayhole_p25 / grayhole|50|fw|Saldırı PDR|10|0|10|75.29|79.49|-4.194|[-6.726, -1.79]|0.0161|1|2/0/8|daha kötü
robust / grayhole_p25 / grayhole|50|fw|Gecikme (ms)|10|0|10|7.767|7.833|-0.06596|[-0.8851, 0.5404]|0.9217|–|5/0/5|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|rl|PDR|10|0|10|88.19|87.28|0.9148|[-2.871, 6.315]|0.9074|1|4/1/5|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|rl|Saldırı PDR|10|0|10|80.82|79.49|1.33|[-4.757, 10.09]|0.9203|1|3/2/5|fark gösterilemedi
robust / grayhole_p25 / grayhole|50|rl|Gecikme (ms)|10|0|10|7.275|7.833|-0.5585|[-1.2, 0.03519]|0.1219|–|6/0/4|fark gösterilemedi
robust / hareketli / blackhole|50|ai|PDR|10|0|10|69.46|64.33|5.131|[-0.7309, 10.64]|0.1357|1|7/0/3|fark gösterilemedi
robust / hareketli / blackhole|50|ai|Saldırı PDR|10|0|10|64.5|60.55|3.956|[-4.774, 12.34]|0.4014|1|7/0/3|fark gösterilemedi
robust / hareketli / blackhole|50|ai|Gecikme (ms)|10|0|10|30.96|17.13|13.83|[1.226, 32.99]|0.06375|–|2/0/8|daha kötü
robust / hareketli / blackhole|50|fm|PDR|10|0|10|64.94|64.33|0.6151|[-5.589, 7.019]|0.851|1|5/0/5|fark gösterilemedi
robust / hareketli / blackhole|50|fm|Saldırı PDR|10|0|10|57.28|60.55|-3.265|[-12.16, 5.558]|0.5146|1|3/0/7|fark gösterilemedi
robust / hareketli / blackhole|50|fm|Gecikme (ms)|10|0|10|12.05|17.13|-5.077|[-9.559, -0.9729]|0.0888|–|6/0/4|daha iyi
robust / hareketli / blackhole|50|fw|PDR|10|0|10|63.12|64.33|-1.204|[-5.621, 3.407]|0.6161|1|4/1/5|fark gösterilemedi
robust / hareketli / blackhole|50|fw|Saldırı PDR|10|0|10|55.4|60.55|-5.149|[-10.87, 0.5627]|0.1213|1|4/0/6|fark gösterilemedi
robust / hareketli / blackhole|50|fw|Gecikme (ms)|10|0|10|17.46|17.13|0.3327|[-3.74, 4.236]|0.8697|–|4/0/6|fark gösterilemedi
robust / hareketli / blackhole|50|rl|PDR|10|0|10|67.75|64.33|3.428|[-2.314, 9.038]|0.2898|1|7/0/3|fark gösterilemedi
robust / hareketli / blackhole|50|rl|Saldırı PDR|10|0|10|62.55|60.55|2.003|[-6.488, 9.779]|0.6523|1|6/1/3|fark gösterilemedi
robust / hareketli / blackhole|50|rl|Gecikme (ms)|10|0|10|19.31|17.13|2.185|[-3.764, 8.437]|0.5386|–|4/0/6|fark gösterilemedi
robust / yuk400 / blackhole|50|ai|PDR|10|0|10|66.76|61.6|5.161|[-1.339, 11.97]|0.1844|1|7/0/3|fark gösterilemedi
robust / yuk400 / blackhole|50|ai|Saldırı PDR|10|0|10|54.96|42.19|12.77|[2.386, 23.24]|0.05515|1|8/0/2|daha iyi
robust / yuk400 / blackhole|50|ai|Gecikme (ms)|10|0|10|262|89.69|172.3|[94.46, 255.4]|0.00225|–|0/0/10|daha kötü
robust / yuk400 / blackhole|50|fm|PDR|10|0|10|61.24|61.6|-0.3597|[-3.253, 2.355]|0.8172|1|6/0/4|fark gösterilemedi
robust / yuk400 / blackhole|50|fm|Saldırı PDR|10|0|10|40.22|42.19|-1.966|[-7.313, 2.905]|0.5138|1|4/0/6|fark gösterilemedi
robust / yuk400 / blackhole|50|fm|Gecikme (ms)|10|0|10|72.59|89.69|-17.11|[-46.15, 10.23]|0.2767|–|5/0/5|fark gösterilemedi
robust / yuk400 / blackhole|50|fw|PDR|10|0|10|60.16|61.6|-1.44|[-6.113, 3.587]|0.5651|1|3/1/6|fark gösterilemedi
robust / yuk400 / blackhole|50|fw|Saldırı PDR|10|0|10|41.66|42.19|-0.5268|[-7.341, 7.506]|0.9239|1|4/1/5|fark gösterilemedi
robust / yuk400 / blackhole|50|fw|Gecikme (ms)|10|0|10|148.4|89.69|58.66|[22.9, 97.08]|0.00225|–|0/0/10|daha kötü
robust / yuk400 / blackhole|50|rl|PDR|10|0|10|66.73|61.6|5.131|[-0.3284, 10.56]|0.109|1|6/1/3|fark gösterilemedi
robust / yuk400 / blackhole|50|rl|Saldırı PDR|10|0|10|51.7|42.19|9.518|[1.458, 17.44]|0.05565|1|7/0/3|daha iyi
robust / yuk400 / blackhole|50|rl|Gecikme (ms)|10|0|10|105.1|89.69|15.37|[-22.77, 59.62]|0.5818|–|4/0/6|fark gösterilemedi
scale / sabit / blackhole|50|ai|PDR|11|0|11|80.51|65.43|15.08|[11.57, 18.76]|0.00105|0.1092|11/0/0|daha iyi
scale / sabit / blackhole|50|ai|Saldırı PDR|11|0|11|70.87|43.87|27|[20.41, 33.85]|0.00105|0.1092|11/0/0|daha iyi
scale / sabit / blackhole|50|ai|Gecikme (ms)|11|0|11|12.75|7.286|5.461|[1.05, 11.49]|0.0085|–|2/0/9|daha kötü
scale / sabit / blackhole|50|fm|PDR|11|0|11|66.98|65.43|1.549|[-0.2963, 3.69]|0.1853|1|4/5/2|fark gösterilemedi
scale / sabit / blackhole|50|fm|Saldırı PDR|11|0|11|46.42|43.87|2.55|[-0.4575, 6.045]|0.1896|1|5/3/3|fark gösterilemedi
scale / sabit / blackhole|50|fm|Gecikme (ms)|11|0|11|8.108|7.286|0.8221|[-0.4549, 2.393]|0.37|–|4/0/7|fark gösterilemedi
scale / sabit / blackhole|50|fw|PDR|11|0|11|69.43|65.43|4.001|[-1.142, 9.512]|0.1995|1|5/0/6|fark gösterilemedi
scale / sabit / blackhole|50|fw|Saldırı PDR|11|0|11|51.32|43.87|7.448|[-0.744, 16.25]|0.1407|1|5/1/5|fark gösterilemedi
scale / sabit / blackhole|50|fw|Gecikme (ms)|11|0|11|11.65|7.286|4.369|[-0.2576, 12.14]|0.2728|–|3/0/8|fark gösterilemedi
scale / sabit / blackhole|50|rl|PDR|11|0|11|75.04|65.43|9.607|[2.414, 16.56]|0.0331|1|7/3/1|daha iyi
scale / sabit / blackhole|50|rl|Saldırı PDR|11|0|11|59.62|43.87|15.75|[3.945, 27.13]|0.0331|1|9/1/1|daha iyi
scale / sabit / blackhole|50|rl|Gecikme (ms)|11|0|11|8.243|7.286|0.9575|[0.0769, 1.914]|0.0989|–|3/0/8|daha kötü
scale / sabit / blackhole|100|ai|PDR|10|0|10|82.92|67.09|15.83|[10.78, 20.5]|0.00425|0.425|9/0/1|daha iyi
scale / sabit / blackhole|100|ai|Saldırı PDR|10|0|10|72.6|46.66|25.94|[17.49, 33.82]|0.00425|0.425|9/0/1|daha iyi
scale / sabit / blackhole|100|ai|Gecikme (ms)|10|0|10|11.05|8.27|2.776|[1.795, 3.96]|0.00225|–|0/0/10|daha kötü
scale / sabit / blackhole|100|fm|PDR|10|0|10|65.14|67.09|-1.956|[-5.72, 1.204]|0.3923|1|2/2/6|fark gösterilemedi
scale / sabit / blackhole|100|fm|Saldırı PDR|10|0|10|43.44|46.66|-3.214|[-9.31, 1.91]|0.3788|1|2/2/6|fark gösterilemedi
scale / sabit / blackhole|100|fm|Gecikme (ms)|10|0|10|8.299|8.27|0.02948|[-0.1671, 0.2029]|0.758|–|3/0/7|fark gösterilemedi
scale / sabit / blackhole|100|fw|PDR|10|0|10|70.13|67.09|3.034|[-2.177, 7.608]|0.272|1|7/0/3|fark gösterilemedi
scale / sabit / blackhole|100|fw|Saldırı PDR|10|0|10|51.52|46.66|4.859|[-3.623, 12.29]|0.2797|1|7/0/3|fark gösterilemedi
scale / sabit / blackhole|100|fw|Gecikme (ms)|10|0|10|8.838|8.27|0.5679|[0.1812, 0.9647]|0.0268|–|2/0/8|daha kötü
scale / sabit / blackhole|100|rl|PDR|10|0|10|76.39|67.09|9.295|[5.363, 12.82]|0.00625|0.6125|8/1/1|daha iyi
scale / sabit / blackhole|100|rl|Saldırı PDR|10|0|10|61.96|46.66|15.3|[8.926, 20.98]|0.00825|0.8002|8/1/1|daha iyi
scale / sabit / blackhole|100|rl|Gecikme (ms)|10|0|10|8.976|8.27|0.7066|[-0.04095, 1.687]|0.1826|–|4/0/6|fark gösterilemedi
scale / sabit / blackhole|200|ai|PDR|10|0|10|82.81|69.59|13.22|[5.131, 20.48]|0.01715|1|8/0/2|daha iyi
scale / sabit / blackhole|200|ai|Saldırı PDR|10|0|10|71.9|50.66|21.24|[8.286, 32.75]|0.01885|1|8/0/2|daha iyi
scale / sabit / blackhole|200|ai|Gecikme (ms)|10|0|10|16.55|8.626|7.925|[0.6754, 20.94]|0.0413|–|3/0/7|daha kötü
scale / sabit / blackhole|200|fm|PDR|10|0|10|67.73|69.59|-1.856|[-5.689, 1.493]|0.4492|1|2/4/4|fark gösterilemedi
scale / sabit / blackhole|200|fm|Saldırı PDR|10|0|10|47.72|50.66|-2.95|[-9.199, 2.524]|0.4568|1|4/2/4|fark gösterilemedi
scale / sabit / blackhole|200|fm|Gecikme (ms)|10|0|10|8.902|8.626|0.2756|[-0.02043, 0.5799]|0.1199|–|4/0/6|fark gösterilemedi
scale / sabit / blackhole|200|fw|PDR|10|0|10|72.52|69.59|2.928|[-3.355, 8.97]|0.381|1|7/0/3|fark gösterilemedi
scale / sabit / blackhole|200|fw|Saldırı PDR|10|0|10|55.45|50.66|4.783|[-5.269, 14.48]|0.3773|1|7/0/3|fark gösterilemedi
scale / sabit / blackhole|200|fw|Gecikme (ms)|10|0|10|9.073|8.626|0.4471|[0.06335, 0.8418]|0.0808|–|4/0/6|daha kötü
scale / sabit / blackhole|200|rl|PDR|10|0|10|74.09|69.59|4.501|[-1.504, 11.06]|0.2402|1|5/3/2|fark gösterilemedi
scale / sabit / blackhole|200|rl|Saldırı PDR|10|0|10|58.05|50.66|7.383|[-2.481, 18.11]|0.2446|1|5/3/2|fark gösterilemedi
scale / sabit / blackhole|200|rl|Gecikme (ms)|10|0|10|9.219|8.626|0.5926|[0.05564, 1.166]|0.07815|–|1/0/9|daha kötü
scale / sabit / blackhole|400|ai|PDR|10|0|10|80.78|63.45|17.33|[7.481, 28.43]|0.00225|0.2295|9/1/0|daha iyi
scale / sabit / blackhole|400|ai|Saldırı PDR|10|0|10|68.99|40.78|28.22|[12.3, 46.16]|0.00225|0.2295|9/1/0|daha iyi
scale / sabit / blackhole|400|ai|Gecikme (ms)|10|0|10|9.691|7.453|2.238|[0.6241, 4.355]|0.00225|–|0/0/10|daha kötü
scale / sabit / blackhole|400|fm|PDR|10|0|10|63.84|63.45|0.3891|[-0.7886, 1.751]|0.5997|1|3/4/3|fark gösterilemedi
scale / sabit / blackhole|400|fm|Saldırı PDR|10|0|10|41.44|40.78|0.665|[-1.279, 2.907]|0.6072|1|3/4/3|fark gösterilemedi
scale / sabit / blackhole|400|fm|Gecikme (ms)|10|0|10|7.474|7.453|0.02127|[-0.05369, 0.09026]|0.6053|–|5/0/5|fark gösterilemedi
scale / sabit / blackhole|400|fw|PDR|10|0|10|68.48|63.45|5.026|[-2.208, 11.31]|0.1809|1|7/1/2|fark gösterilemedi
scale / sabit / blackhole|400|fw|Saldırı PDR|10|0|10|48.83|40.78|8.056|[-3.572, 18.17]|0.1907|1|7/1/2|fark gösterilemedi
scale / sabit / blackhole|400|fw|Gecikme (ms)|10|0|10|7.899|7.453|0.4456|[0.02377, 0.9286]|0.0726|–|1/0/9|daha kötü
scale / sabit / blackhole|400|rl|PDR|10|0|10|74.5|63.45|11.05|[4.18, 18.79]|0.015|1|8/1/1|daha iyi
scale / sabit / blackhole|400|rl|Saldırı PDR|10|0|10|58.61|40.78|17.83|[6.684, 30.39]|0.015|1|8/1/1|daha iyi
scale / sabit / blackhole|400|rl|Gecikme (ms)|10|0|10|7.91|7.453|0.4569|[-0.07768, 0.9305]|0.1333|–|2/0/8|fark gösterilemedi
scale / sabit / grayhole|50|ai|PDR|10|0|10|76.3|76.67|-0.368|[-5.757, 4.569]|0.9126|1|5/1/4|fark gösterilemedi
scale / sabit / grayhole|50|ai|Saldırı PDR|10|0|10|61.49|62.07|-0.5797|[-9.293, 7.434]|0.9143|1|5/1/4|fark gösterilemedi
scale / sabit / grayhole|50|ai|Gecikme (ms)|10|0|10|8.792|7.493|1.299|[0.295, 2.42]|0.04915|–|2/0/8|daha kötü
scale / sabit / grayhole|50|fm|PDR|10|0|10|77.39|76.67|0.7256|[-1.961, 3.649]|0.6374|1|3/3/4|fark gösterilemedi
scale / sabit / grayhole|50|fm|Saldırı PDR|10|0|10|63.31|62.07|1.236|[-3.129, 6.01]|0.6203|1|4/2/4|fark gösterilemedi
scale / sabit / grayhole|50|fm|Gecikme (ms)|10|0|10|8.039|7.493|0.5462|[-0.6045, 1.836]|0.3567|–|3/0/7|fark gösterilemedi
scale / sabit / grayhole|50|fw|PDR|10|0|10|72.93|76.67|-3.738|[-7.182, 0.0949]|0.098|1|2/0/8|fark gösterilemedi
scale / sabit / grayhole|50|fw|Saldırı PDR|10|0|10|56.05|62.07|-6.019|[-11.61, 0.2387]|0.09975|1|2/0/8|fark gösterilemedi
scale / sabit / grayhole|50|fw|Gecikme (ms)|10|0|10|7.585|7.493|0.09171|[-1.084, 1.112]|0.8662|–|5/0/5|fark gösterilemedi
scale / sabit / grayhole|50|rl|PDR|10|0|10|77.8|76.67|1.136|[-6.12, 10.11]|0.8402|1|4/1/5|fark gösterilemedi
scale / sabit / grayhole|50|rl|Saldırı PDR|10|0|10|63.93|62.07|1.858|[-9.872, 16.35]|0.8313|1|4/1/5|fark gösterilemedi
scale / sabit / grayhole|50|rl|Gecikme (ms)|10|0|10|7.097|7.493|-0.3958|[-0.8403, 0.0561]|0.1381|–|6/0/4|fark gösterilemedi
scale / sabit / grayhole|100|ai|PDR|10|0|10|77.12|72.76|4.359|[1.199, 7.645]|0.0495|1|5/4/1|daha iyi
scale / sabit / grayhole|100|ai|Saldırı PDR|10|0|10|62.99|55.92|7.076|[1.876, 12.47]|0.05105|1|6/2/2|daha iyi
scale / sabit / grayhole|100|ai|Gecikme (ms)|10|0|10|9.35|8.332|1.018|[0.494, 1.742]|0.00225|–|0/0/10|daha kötü
scale / sabit / grayhole|100|fm|PDR|10|0|10|74.39|72.76|1.63|[0.07886, 3.386]|0.156|1|3/7/0|daha iyi
scale / sabit / grayhole|100|fm|Saldırı PDR|10|0|10|58.45|55.92|2.532|[0.1194, 5.234]|0.1719|1|4/5/1|daha iyi
scale / sabit / grayhole|100|fm|Gecikme (ms)|10|0|10|8.269|8.332|-0.0624|[-0.2628, 0.1337]|0.6016|–|5/1/4|fark gösterilemedi
scale / sabit / grayhole|100|fw|PDR|10|0|10|72.69|72.76|-0.06835|[-2.802, 3.202]|0.9852|1|3/3/4|fark gösterilemedi
scale / sabit / grayhole|100|fw|Saldırı PDR|10|0|10|56.02|55.92|0.1023|[-4.177, 5.064]|0.9693|1|3/3/4|fark gösterilemedi
scale / sabit / grayhole|100|fw|Gecikme (ms)|10|0|10|8.817|8.332|0.485|[0.09952, 0.9204]|0.0459|–|3/0/7|daha kötü
scale / sabit / grayhole|100|rl|PDR|10|0|10|77.89|72.76|5.131|[1.898, 8.26]|0.032|1|7/2/1|daha iyi
scale / sabit / grayhole|100|rl|Saldırı PDR|10|0|10|64.15|55.92|8.235|[3.103, 13.3]|0.032|1|7/1/2|daha iyi
scale / sabit / grayhole|100|rl|Gecikme (ms)|10|0|10|8.666|8.332|0.3342|[-0.2754, 1.068]|0.4378|–|4/0/6|fark gösterilemedi
scale / sabit / grayhole|200|ai|PDR|10|0|10|82.67|76.3|6.367|[1.183, 10.77]|0.04625|1|8/0/2|daha iyi
scale / sabit / grayhole|200|ai|Saldırı PDR|10|0|10|71.78|61.57|10.21|[1.799, 17.35]|0.04625|1|8/0/2|daha iyi
scale / sabit / grayhole|200|ai|Gecikme (ms)|10|0|10|8.946|8.737|0.2094|[-0.3608, 0.8701]|0.5656|–|5/0/5|fark gösterilemedi
scale / sabit / grayhole|200|fm|PDR|10|0|10|75.11|76.3|-1.199|[-3.538, 1.441]|0.4051|1|2/1/7|fark gösterilemedi
scale / sabit / grayhole|200|fm|Saldırı PDR|10|0|10|59.65|61.57|-1.918|[-5.729, 2.285]|0.423|1|2/1/7|fark gösterilemedi
scale / sabit / grayhole|200|fm|Gecikme (ms)|10|0|10|9.543|8.737|0.8057|[-0.1489, 2.32]|0.4535|–|4/1/5|fark gösterilemedi
scale / sabit / grayhole|200|fw|PDR|10|0|10|74.85|76.3|-1.451|[-4.411, 1.42]|0.3914|1|4/0/6|fark gösterilemedi
scale / sabit / grayhole|200|fw|Saldırı PDR|10|0|10|59.26|61.57|-2.31|[-7.161, 2.413]|0.4041|1|4/0/6|fark gösterilemedi
scale / sabit / grayhole|200|fw|Gecikme (ms)|10|0|10|9.169|8.737|0.4321|[-0.09839, 0.921]|0.1584|–|2/0/8|fark gösterilemedi
scale / sabit / grayhole|200|rl|PDR|10|0|10|75.68|76.3|-0.6204|[-6.814, 5.042]|0.8929|1|4/2/4|fark gösterilemedi
scale / sabit / grayhole|200|rl|Saldırı PDR|10|0|10|60.66|61.57|-0.9037|[-11.07, 8.338]|0.8988|1|4/2/4|fark gösterilemedi
scale / sabit / grayhole|200|rl|Gecikme (ms)|10|0|10|8.918|8.737|0.1809|[-0.5043, 0.9104]|0.6619|–|4/0/6|fark gösterilemedi
scale / sabit / grayhole|400|ai|PDR|10|0|10|73.2|73.96|-0.7624|[-6.473, 4.422]|0.8082|1|4/2/4|fark gösterilemedi
scale / sabit / grayhole|400|ai|Saldırı PDR|10|0|10|56.71|57.84|-1.134|[-10.32, 7.221]|0.8198|1|4/2/4|fark gösterilemedi
scale / sabit / grayhole|400|ai|Gecikme (ms)|10|0|10|8.01|7.601|0.4095|[0.04998, 0.8046]|0.0964|–|1/0/9|daha kötü
scale / sabit / grayhole|400|fm|PDR|10|0|10|76.01|73.96|2.05|[-0.4627, 4.948]|0.2137|1|4/4/2|fark gösterilemedi
scale / sabit / grayhole|400|fm|Saldırı PDR|10|0|10|61.14|57.84|3.299|[-0.7673, 8.005]|0.2102|1|4/4/2|fark gösterilemedi
scale / sabit / grayhole|400|fm|Gecikme (ms)|10|0|10|7.524|7.601|-0.07627|[-0.2756, 0.1086]|0.4999|–|5/0/5|fark gösterilemedi
scale / sabit / grayhole|400|fw|PDR|10|0|10|74.74|73.96|0.7781|[-2.345, 3.822]|0.7101|1|3/4/3|fark gösterilemedi
scale / sabit / grayhole|400|fw|Saldırı PDR|10|0|10|59.05|57.84|1.202|[-3.751, 6.053]|0.7211|1|3/3/4|fark gösterilemedi
scale / sabit / grayhole|400|fw|Gecikme (ms)|10|0|10|7.778|7.601|0.1775|[-0.1254, 0.5448]|0.4101|–|6/0/4|fark gösterilemedi
scale / sabit / grayhole|400|rl|PDR|10|0|10|72.33|73.96|-1.625|[-4.942, 1.914]|0.3879|1|2/3/5|fark gösterilemedi
scale / sabit / grayhole|400|rl|Saldırı PDR|10|0|10|55.12|57.84|-2.728|[-8.056, 2.941]|0.3714|1|2/3/5|fark gösterilemedi
scale / sabit / grayhole|400|rl|Gecikme (ms)|10|0|10|7.281|7.601|-0.3193|[-0.7376, -0.01495]|0.1366|–|7/0/3|daha iyi
scale / sabit / none|50|ai|PDR|5|0|5|99.96|99.94|0.02103|[-0.02103, 0.07361]|0.7517|1|0/5/0|fark gösterilemedi
scale / sabit / none|50|ai|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|50|ai|Gecikme (ms)|5|0|5|6.794|7.428|-0.6342|[-1.22, -0.08344]|0.1866|–|4/0/1|daha iyi
scale / sabit / none|50|fm|PDR|5|0|5|99.94|99.94|0|[-0.05258, 0.04206]|1|1|0/5/0|fark gösterilemedi
scale / sabit / none|50|fm|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|50|fm|Gecikme (ms)|5|0|5|7.378|7.428|-0.05046|[-0.3532, 0.2704]|1|–|2/0/3|fark gösterilemedi
scale / sabit / none|50|fw|PDR|5|0|5|99.94|99.94|0|[-0.06309, 0.05258]|1|1|0/5/0|fark gösterilemedi
scale / sabit / none|50|fw|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|50|fw|Gecikme (ms)|5|0|5|7.562|7.428|0.1336|[-0.146, 0.4666]|0.6214|–|2/0/3|fark gösterilemedi
scale / sabit / none|50|rl|PDR|5|0|5|99.99|99.94|0.05258|[0.01052, 0.09464]|0.2499|1|0/5/0|daha iyi
scale / sabit / none|50|rl|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|50|rl|Gecikme (ms)|5|0|5|6.766|7.428|-0.6621|[-1.298, 0.00805]|0.2497|–|3/0/2|fark gösterilemedi
scale / sabit / none|100|ai|PDR|5|0|5|99.6|99.83|-0.2313|[-0.5047, 0.03155]|0.4384|1|0/3/2|fark gösterilemedi
scale / sabit / none|100|ai|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|100|ai|Gecikme (ms)|5|0|5|10.1|8.432|1.668|[0.5917, 2.99]|0.06125|–|0/0/5|daha kötü
scale / sabit / none|100|fm|PDR|5|0|5|99.8|99.83|-0.03155|[-0.1157, 0.06309]|0.6253|1|0/5/0|fark gösterilemedi
scale / sabit / none|100|fm|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|100|fm|Gecikme (ms)|5|0|5|7.97|8.432|-0.4617|[-0.9264, -0.06331]|0.1853|–|4/0/1|daha iyi
scale / sabit / none|100|fw|PDR|5|0|5|99.83|99.83|2.842e-15|[-0.08412, 0.06309]|1|1|0/5/0|fark gösterilemedi
scale / sabit / none|100|fw|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|100|fw|Gecikme (ms)|5|0|5|8.168|8.432|-0.264|[-1.122, 0.4902]|0.6208|–|3/0/2|fark gösterilemedi
scale / sabit / none|100|rl|PDR|5|0|5|99.78|99.83|-0.05258|[-0.1577, 0.02103]|0.7472|1|0/5/0|fark gösterilemedi
scale / sabit / none|100|rl|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|100|rl|Gecikme (ms)|5|0|5|9.435|8.432|1.003|[-0.1942, 2.231]|0.3143|–|1/0/4|fark gösterilemedi
scale / sabit / none|200|ai|PDR|5|0|5|99.83|99.76|0.07361|[-0.07361, 0.2313]|0.6258|1|0/5/0|fark gösterilemedi
scale / sabit / none|200|ai|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|200|ai|Gecikme (ms)|5|0|5|10.13|9.319|0.8144|[0.5155, 1.331]|0.06125|–|0/0/5|daha kötü
scale / sabit / none|200|fm|PDR|5|0|5|99.5|99.76|-0.2629|[-0.6414, -0.01052]|0.1848|1|0/4/1|daha kötü
scale / sabit / none|200|fm|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|200|fm|Gecikme (ms)|5|0|5|9.333|9.319|0.01456|[-0.3712, 0.4283]|0.9365|–|3/0/2|fark gösterilemedi
scale / sabit / none|200|fw|PDR|5|0|5|99.62|99.76|-0.1367|[-0.1577, -0.1157]|0.06125|1|0/5/0|daha kötü
scale / sabit / none|200|fw|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|200|fw|Gecikme (ms)|5|0|5|10.14|9.319|0.8242|[0.4434, 1.165]|0.06125|–|0/0/5|daha kötü
scale / sabit / none|200|rl|PDR|5|0|5|99.22|99.76|-0.5363|[-1.556, 0.01052]|0.3768|1|0/4/1|fark gösterilemedi
scale / sabit / none|200|rl|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|200|rl|Gecikme (ms)|5|0|5|10.37|9.319|1.049|[0.001352, 2.334]|0.2525|–|2/0/3|daha kötü
scale / sabit / none|400|ai|PDR|5|0|5|99.68|99.79|-0.1052|[-0.2734, 0.04206]|0.4388|1|0/5/0|fark gösterilemedi
scale / sabit / none|400|ai|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|400|ai|Gecikme (ms)|5|0|5|8.161|8.078|0.08269|[-0.1982, 0.3929]|0.6854|–|2/0/3|fark gösterilemedi
scale / sabit / none|400|fm|PDR|5|0|5|99.7|99.79|-0.09464|[-0.2524, 0.04206]|0.5007|1|0/5/0|fark gösterilemedi
scale / sabit / none|400|fm|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|400|fm|Gecikme (ms)|5|0|5|8.237|8.078|0.1588|[0.06491, 0.2719]|0.06125|–|0/0/5|daha kötü
scale / sabit / none|400|fw|PDR|5|0|5|99.83|99.79|0.04206|[-0.07361, 0.1472]|0.4974|1|0/5/0|fark gösterilemedi
scale / sabit / none|400|fw|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|400|fw|Gecikme (ms)|5|0|5|8.179|8.078|0.1015|[-0.1615, 0.3593]|0.4992|–|2/0/3|fark gösterilemedi
scale / sabit / none|400|rl|PDR|5|0|5|99.88|99.79|0.09464|[-0.01052, 0.2208]|0.3703|1|0/5/0|fark gösterilemedi
scale / sabit / none|400|rl|Saldırı PDR|0|5|0|–|–|–|–|–|–|–|eşleşme yok
scale / sabit / none|400|rl|Gecikme (ms)|5|0|5|7.775|8.078|-0.3031|[-0.955, 0.1152]|0.5601|–|3/0/2|fark gösterilemedi

## Uyum ve tespit

Deney / durum / saldırı|n|Politika|Bulanık mantıkla uyum|Kesinlik|Duyarlılık|F1|Yanlış pozitif oranı
---|---|---|---|---|---|---|---
robust / grayhole_p25 / grayhole|50|ai|0.8495|0|0|0|0.001374
robust / grayhole_p25 / grayhole|50|fm|0.9605|0.05882|0.0005516|0.001093|0.001333
robust / grayhole_p25 / grayhole|50|fw|0.899|0|0|0|0.0007725
robust / grayhole_p25 / grayhole|50|fz|1|0|0|0|0.001677
robust / grayhole_p25 / grayhole|50|rl|0.869|0|0|0|0.0008455
robust / hareketli / blackhole|50|ai|0.4877|0.8138|0.03458|0.06635|0.00128
robust / hareketli / blackhole|50|fm|0.8834|0.4634|0.007588|0.01493|0.001423
robust / hareketli / blackhole|50|fw|0.7731|0.625|0.00997|0.01963|0.0009549
robust / hareketli / blackhole|50|fz|1|0.6389|0.008809|0.01738|0.000835
robust / hareketli / blackhole|50|rl|0.6318|0.4231|0.00377|0.007473|0.0008419
robust / yuk400 / blackhole|50|ai|0.6164|0.8008|0.1485|0.2506|0.006665
robust / yuk400 / blackhole|50|fm|0.9225|0.7805|0.06823|0.1255|0.003002
robust / yuk400 / blackhole|50|fw|0.8165|0.7513|0.06307|0.1164|0.003438
robust / yuk400 / blackhole|50|fz|1|0.7958|0.06118|0.1136|0.002409
robust / yuk400 / blackhole|50|rl|0.6952|0.8661|0.05167|0.09752|0.001294
scale / sabit / blackhole|50|ai|0.7485|0.8817|0.1114|0.1977|0.002718
scale / sabit / blackhole|50|fm|0.9519|0.7225|0.07095|0.1292|0.004136
scale / sabit / blackhole|50|fw|0.8722|0.7832|0.0484|0.09117|0.002199
scale / sabit / blackhole|50|fz|1|0.7969|0.07511|0.1373|0.00299
scale / sabit / blackhole|50|rl|0.7769|0.7931|0.02947|0.05684|0.001291
scale / sabit / blackhole|100|ai|0.7531|0.8671|0.08102|0.1482|0.002153
scale / sabit / blackhole|100|fm|0.9651|0.7627|0.05424|0.1013|0.002707
scale / sabit / blackhole|100|fw|0.8968|0.6761|0.03332|0.06351|0.002688
scale / sabit / blackhole|100|fz|1|0.7564|0.04659|0.08776|0.002462
scale / sabit / blackhole|100|rl|0.8281|0.7975|0.02235|0.04348|0.0009565
scale / sabit / blackhole|200|ai|0.7737|0.8018|0.08427|0.1525|0.003289
scale / sabit / blackhole|200|fm|0.9746|0.75|0.04833|0.09081|0.002428
scale / sabit / blackhole|200|fw|0.9132|0.731|0.03651|0.06955|0.001978
scale / sabit / blackhole|200|fz|1|0.8308|0.04083|0.07784|0.001244
scale / sabit / blackhole|200|rl|0.8654|0.75|0.02306|0.04475|0.001255
scale / sabit / blackhole|400|ai|0.8121|0.925|0.09108|0.1658|0.001279
scale / sabit / blackhole|400|fm|0.9764|0.8641|0.05944|0.1112|0.001516
scale / sabit / blackhole|400|fw|0.9375|0.8261|0.0407|0.07758|0.001332
scale / sabit / blackhole|400|fz|1|0.8556|0.05993|0.112|0.001633
scale / sabit / blackhole|400|rl|0.857|0.8472|0.01972|0.03855|0.0006078
scale / sabit / grayhole|50|ai|0.8356|0|0|0|0.001357
scale / sabit / grayhole|50|fm|0.963|0.07143|0.001087|0.002141|0.00218
scale / sabit / grayhole|50|fw|0.9056|0|0|0|0.001095
scale / sabit / grayhole|50|fz|1|0.09524|0.001017|0.002012|0.00146
scale / sabit / grayhole|50|rl|0.8695|0|0|0|0.001005
scale / sabit / grayhole|100|ai|0.8293|0.04762|0.0003887|0.000771|0.00122
scale / sabit / grayhole|100|fm|0.9817|0.09091|0.000814|0.001614|0.001261
scale / sabit / grayhole|100|fw|0.9204|0|0|0|0.0007639
scale / sabit / grayhole|100|fz|1|0.05882|0.0004158|0.0008258|0.001023
scale / sabit / grayhole|100|rl|0.9077|0|0|0|0.0003163
scale / sabit / grayhole|200|ai|0.8537|0.03704|0.0003452|0.000684|0.001369
scale / sabit / grayhole|200|fm|0.9864|0.5714|0.006079|0.01203|0.0006704
scale / sabit / grayhole|200|fw|0.9138|0.375|0.004418|0.008734|0.000996
scale / sabit / grayhole|200|fz|1|0.4872|0.007325|0.01443|0.001117
scale / sabit / grayhole|200|rl|0.9004|0|0|0|0.0005958
scale / sabit / grayhole|400|ai|0.8723|0.8235|0.00524|0.01041|0.0001708
scale / sabit / grayhole|400|fm|0.9789|0.1111|0.0003719|0.0007413|0.00048
scale / sabit / grayhole|400|fw|0.961|0.1053|0.0007491|0.001488|0.0009782
scale / sabit / grayhole|400|fz|1|0.09091|0.0003894|0.0007755|0.0006073
scale / sabit / grayhole|400|rl|0.9384|0|0|0|0.0003584
scale / sabit / none|50|ai|0.8967|0|–|0|0.001709
scale / sabit / none|50|fm|0.9489|0|–|0|0.002693
scale / sabit / none|50|fw|0.9434|0|–|0|0.00085
scale / sabit / none|50|fz|1|0|–|0|0.002029
scale / sabit / none|50|rl|0.899|0|–|0|0.0002892
scale / sabit / none|100|ai|0.8453|0|–|0|0.002004
scale / sabit / none|100|fm|0.9655|0|–|0|0.00212
scale / sabit / none|100|fw|0.9553|0|–|0|0.0005681
scale / sabit / none|100|fz|1|0|–|0|0.001282
scale / sabit / none|100|rl|0.8912|0|–|0|0.0001189
scale / sabit / none|200|ai|0.846|0|–|0|0.0008148
scale / sabit / none|200|fm|0.9844|0|–|0|0.0009303
scale / sabit / none|200|fw|0.9055|0|–|0|0.002203
scale / sabit / none|200|fz|1|0|–|0|0.001343
scale / sabit / none|200|rl|0.9244|0|–|0|0.000994
scale / sabit / none|400|ai|0.9118|0|–|0|0.0002084
scale / sabit / none|400|fm|0.9739|0|–|0|0.000651
scale / sabit / none|400|fw|0.9669|0|–|0|0.0005216
scale / sabit / none|400|fz|1|0|–|0|0.0005334
scale / sabit / none|400|rl|0.9493|–|–|–|0

## Başarısız koşular

Yok.
