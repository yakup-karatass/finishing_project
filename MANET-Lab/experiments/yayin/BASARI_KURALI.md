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

---

# Kural 6: fx@1 kurtarma yığınında, tüm ağ ölçütleri (27.12.2026 00:55, kb_dev sonuçları okunmadan ve test başlamadan yazıldı)

**Neden ayrı ağlar:** 701-712 ekibin T2/T3 testi için, 713-730 ekibin sonraki testleri için kalıyor. Bu test hiç kullanılmamış **801-818** (18 ağ, 50 düğüm) ağlarında bir kez yapılır.
Makine macOS, ikili `manetkurtarma16` (ölçüm ve kb kancaları; kb kapalıyken 14 ile birebir aynı). Ubuntu sonuçlarıyla sayı sayı karşılaştırılmaz.

**kb'nin adaya katılması (geliştirme 611-616, `~/yayin/kb_dev.jsonl`):** `kurt:fx@1+T+kb` ile `kurt:fx@1+T` karşılaştırılır (T = s3+l20+d1000+u1+y4).
Üç koşul birlikte aranır: (a) 10 saldırılı vakanın ortalama teslimi en az +1 puan artmalı ve alt sınır > 0 olmalı; (b) hiçbir vakanın 6 ağ ortalaması 3 puandan fazla düşmemeli;
(c) saldırısız teslim en çok 0,5 puan düşmeli. Geçerse aday `kurt:fx@1+T+kb` olur ve `kurt:fx@1+T` de teste girer. Geçmezse aday `kurt:fx@1+T` olur ve kb teste girmez.

**Vakalar (16):** sabit ve hareketli3 için bh, gh25, sh, tm, oo, fl, jm, yok.
**Politikalar:** `kurt:fz+T`, `kurt:ai@1+T`, `kurt:rl@3+T` (ekibin adayı, referans), `kurt:fx@1+T`, kb geçtiyse `kurt:fx@1+T+kb`.
**İstatistik:** yerleşim kümeli eşleştirilmiş bootstrap, 10000 örnek, tohum 1, %95 aralık (`ozet_tum.py`).

| No | Soru | Geçme koşulu |
|---|---|---|
| K1 | Teslim: aday referanstan iyi mi? (14 saldırılı vakanın ortalaması, apdr) | Fark en az +1 puan, alt sınır > 0 |
| K2 | Gecikme | Saldırısız p95 en çok 50 ms (sabit ve hareketli ayrı); saldırılı p95 farkının üst sınırı en çok +10 ms |
| K3 | Bant genişliği ve yük | Kanal kullanımı (ort.) ve havadaki trafik referansın en çok 1,1 katı; kurtarma ek gönderimi en çok 1,5 katı |
| K4 | Güvenilirlik | Yanlış alarm en çok referans + 1 puan; en kötü akışın teslimi en çok 1 puan düşük; kesinti süresi en çok +0,5 s |
| K5 | Saldırı yokken zarar | Teslim kaybı en çok 1 puan |
| K6 | Bulanık ve RL katkısı (aday − `kurt:fz+T`, aday − `kurt:ai@1+T`, K1 ölçüsüyle) | En az +1 puan, alt sınır > 0; geçmezse katkı iddiası yazılmaz |

Diğer ölçütler de (goodput, jitter, p99, 100 ms içinde teslim, kontrol yükü, MAC tekrar ve düşürme, Jain, enerji, rota değişimi, tespit süresi) farkları ve aralıklarıyla raporlanır; geçme koşulları yok.
**Karar:** K1, K2 ve K5 geçerse aday ekibe yeni ana algoritma olarak önerilir; K3 ve K4 de raporlanır. Geçmezse `kurt:rl@3+T` ana aday olarak kalır. Sonuç olumsuz da olsa yazılır.
**Başarısız koşu:** bir kez tekrarlanır; yine olmazsa o ağ o karşılaştırmadan çıkar ve sayısı bildirilir. Test başladıktan sonra hiçbir ayar değişmez.
