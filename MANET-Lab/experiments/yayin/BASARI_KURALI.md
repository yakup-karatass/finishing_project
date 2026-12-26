# Başarı kuralı (17.12.2026, eğitimden ve 701-730 testinden önce yazıldı)

**Yöntem (aday):** eğitilmiş `fuzzy`. Bulanık kurallar komşunun paket düşürme riskini ve "bilinmiyor" durumunu hesaplar.
Komşular HELLO ile yol değerini paylaşır. RL (MAPPO) sonraki düğümü ve paketin yeniden gönderilmesini ya da kopyalanmasını seçer.

**Eğitim:** 25 düğüm (16 düğümlü ve saldırganı az ağları elle yazılmış kurallar zaten %100 çözüyor, öğrenilecek şey kalmıyor). Model seçimi yalnız 5000+ doğrulama yerleşimlerinde yapılır. 601-620 geliştirme içindir.
**Test:** 50 düğüm, 701-730. Bu yerleşimler hiç kullanılmadı; test başladıktan sonra yöntemde hiçbir ayar değişmez.
**Durumlar:** `sabit_bh`, `sabit_gh25`, `hareketli3_bh`, `hareketli3_gh25`; saldırısız kontrol `sabit_yok`, `hareketli3_yok`.
**Ana ölçü:** saldırı sürerken teslim oranı; dört saldırı durumunun yerleşim başına ortalaması. Eşleştirilmiş fark, yerleşim bazında %95 bootstrap aralığı.

| No | Soru | Geçme koşulu |
|---|---|---|
| 1 | En iyi eski yöntemden iyi mi? Eski yöntemlere **aynı kurtarma** verilir (`kurt:ai@1`, `kurt:rl@3`, `kurt:fz`; üçünü de geçmeli). | Fark en az +3 puan ve alt sınır > 0 |
| 2 | RL katkısı var mı? (elle yazılmış kurallara **ve** RL'siz, yalnız etiketle ayarlanmış kurallara göre; ikisini de geçmeli) | Fark en az +1 puan ve alt sınır > 0 |
| 3 | Bulanık mantık katkısı var mı? (aynı eğitimi gören 136 parametreli MLP ve 23 parametreli Beta'ya göre; bulanık 138 parametre; ikisini de geçmeli) | Fark en az +1 puan ve alt sınır > 0 |
| 4 | Saldırı yokken zarar veriyor mu? | Kayıp en çok 1 puan |
| 5 | Ek yük | Fazladan gönderim `kurt:ai@1` değerinin en çok 1,5 katı. HELLO sayısı ve gecikme de raporlanır |

dış inceleme ilk öneride 2 ve 3 için +2 puan istemişti. Geliştirme yerleşimlerinde kusursuz bilgiye kalan mesafe yaklaşık 3 puan olduğu
için sınır testten önce +1'e indirildi. Bu değişiklik raporda da belirtilir.

**Ek ayrım:** Yöntemin kurtarma kararını sabitleyen sürümü (`febS`) eski yöntemlerle bire bir aynı kurtarmayı kullanır; mimarinin katkısı onunla ölçülür.
**Başarısız koşu:** bir kez tekrarlanır. Yine olmazsa o yerleşim o karşılaştırmadan çıkar ve sayısı bildirilir.
**Bilinen sınırlar:** yol değerini taşıyan HELLO baytları havadan gönderilmiyor (hesap: düğüm başına 0,7-2,3 kbit/s, bant genişliğinin en çok yaklaşık %0,04'ü,
çerçeve yükü hariç). Paket etiketi de bayt olarak sayılmıyor. Tam testlerden önce bunlar simülatörde gerçekten gönderilmeli.

**Karar:** 1 ve 4 geçerse yol değeri + kurtarma mimarisi sürer. 2 veya 3 geçmezse o bileşen için katkı iddiası yazılmaz.
Başarısız koşular sayılır ve bildirilir. Sonuç olumsuzsa da raporlanır.
