+----------------------------------+
                    |        MANET AĞ ORTAMI           |
                    |  Hareketli düğümler, trafik,     |
                    |  saldırılar, kablosuz kanal      |
                    +-----------------+----------------+
                                      |
                                      v
                    +----------------------------------+
                    | 1. YEREL ÖLÇÜM ve KOMŞU TABLOSU  |
                    |----------------------------------|
                    | - ETX / ETT                      |
                    | - PHY Rate / SINR               |
                    | - Yerel Queue, λ, μ             |
                    | - Channel Busy Ratio            |
                    | - QoS bilgileri                 |
                    | - Komşu raporları (düşük güven) |
                    +-----------------+----------------+
                                      |
                     +----------------+----------------+
                     |                                 |
                     v                                 v
     +----------------------------------+   +----------------------------------+
     | 2A. GÜVEN ve DOĞRULAMA KATMANI   |   | 2B. TRAFİK TAHMİN KATMANI       |
     |----------------------------------|   |----------------------------------|
     | - Watchdog / gözlem              |   | - EWMA (V1 ana aday)            |
     | - Seçili 2ACK                    |   | - İsteğe bağlı ARIMA/LSTM        |
     | - Uçtan uca ACK                  |   | - Predicted Load                 |
     | - Beta Trust                     |   | - Predicted Queue                |
     | - Report Consistency             |   +-----------------+----------------+
     | - Evidence Confidence            |                     |
     +-----------------+----------------+                     |
                       |                                      |
                       +----------------+---------------------+
                                        |
                                        v
                    +----------------------------------------------+

## Prototip test durumu (4 Kasım 2026)

Üç Fuzzy varyantı için deneysel MAPPO aktörü eğitildi ve beş Docker UDP düğümünde çalıştırıldı. İlk 64 güncellemeli model kaynak seviyesini yüksek sınıfa yığmıştı; ödül düzenlenip 1.024 PPO güncellemesine çıkarıldıktan sonra üç kaynak seviyesi de testlerde seçildi. Canlı PDR/gecikme sonucu mimariye göre değişti; genellenebilir üstünlük gösterilmedi. Eğitim varsayımları, canlı UDP sonuçları ve sınırlar [MAPPO + Fuzzy tam sistem raporunda](reports/mappo_fuzzy_tam_sistem_raporu.md) verilmiştir. Docker deneyi kablosuz PHY/CBR/SINR veya saha saldırı doğrulaması değildir.
                    | 3. FUZZY DEĞERLENDİRME KATMANI               |
                    |----------------------------------------------|
                    | A) Security Fuzzy                            |
                    |    Girdiler: Trust, Consistency, Confidence, |
                    |    Link Context                              |
                    |    Çıktı: Security Risk Score                |
                    |                                              |
                    | B) Network Fuzzy                             |
                    |    Girdiler: ETX, Predicted Queue, CBR,      |
                    |    Progress                                  |
                    |    Çıktı: Network Suitability Score          |
                    +----------------------+-----------------------+
                                           |
                                           v
                    +----------------------------------------------+
                    | 4. ROTA KEŞFİ / ADAY NEXT-HOP BELİRLEME      |
                    |----------------------------------------------|
                    | - AODV-benzeri route discovery               |
                    | - Hedefe ulaşabilecek komşu adayları         |
                    | - Döngü önleme / hop limit / action mask     |
                    +----------------------+-----------------------+
                                           |
                                           v
                    +----------------------------------------------+
                    | 5. MARL KARAR MOTORU (MAPPO)                 |
                    |----------------------------------------------|
                    | Gözlem:                                      |
                    | - Yerel trafik durumu                        |
                    | - QoS gereksinimi                            |
                    | - Komşu bazlı ETX / ETT                      |
                    | - Security Risk                              |
                    | - Network Suitability                        |
                    |                                              |
                    | Karar:                                       |
                    | - Next-hop seçimi                            |
                    | - (V2/V3) trafik payı / kaynak tahsisi       |
                    +----------------------+-----------------------+
                                           |
                                           v
                    +----------------------------------------------+
                    | 6. İLETİM ve KAYNAK TAHSİSİ                  |
                    |----------------------------------------------|
                    | - Paket gönderimi                            |
                    | - Next-hop forwarding                        |
                    | - QoS-aware scheduling                       |
                    | - Trafik bölüştürme / airtime (ileride)      |
                    +----------------------+-----------------------+
                                           |
                                           v
                    +----------------------------------------------+
                    | 7. GERİ BESLEME ve ÖĞRENME                   |
                    |----------------------------------------------|
                    | - PDR / Goodput / Delay / Jitter             |
                    | - Loss / Congestion                          |
                    | - End-to-end ACK sonuçları                   |
                    | - Trust güncellemesi                         |
                    | - MAPPO reward ve policy update              |
                    +----------------------------------------------+

## Saldırı matrisi ve prototip kanıtı

Üç Mamdani mimari varyantı Fuzzy-only ve eğitilmiş MAPPO politikalarıyla Blackhole, Greyhole, Sinkhole, Wormhole, Flooding ve DDoS koşullarında Docker UDP sanal düğümlerinde test edilmiştir. Sonuçlar, saldırı tanımları ve deney sınırlamaları [saldırı karar raporunda](reports/saldiri_matrisi_srs_mimari_karari.md) yer alır. Bu matris M2’yi sabit tutar; PHY/MAC düzeyinde kablosuz saldırı doğrulaması değildir.
