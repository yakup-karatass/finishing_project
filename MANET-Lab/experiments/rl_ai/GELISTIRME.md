# Fuzzy-MAPPO v3 (fx) için geliştirme yönleri (23 Aralık 2026)

Bu not `fx_test` sonuçları görülmeden yazıldı. Buradaki hiçbir fikir `fx_test` kararını değiştirmez (PLAN.md, Değişiklik 6).
Bir fikir denenecekse yeni bir aday (örneğin `fx2`) olur: kuralı önceden PLAN.md'ye yazılır, test hiç kullanılmamış yerleşimlerde koşar. Ekibin ayrımı: 601-620 geliştirme, 701-730 tek seferlik test (701-712 kullanıldı; kalan 713-730).

## 1. Şu ana kadar görülen zayıflık: hareketli koşullar
17 Aralık birleşim pilotunda (6 yerleşim, küçük) öğrenen yöntemlerin hiçbiri hareketli koşullarda bulanık mantığı (fz) geçemedi:

| Koşul | fz | rl@3 | En iyi birleşim |
|---|---|---|---|
| hareketli3_bh | 59,4 | 54,5 | 56,0 (ov) |
| hareketli3_gh25 | 75,6 | 69,5 | 72,3 (ca) |
| sabit_gh50 | 81,2 | 84,8 | 84,6 (af) |

Sabit ağda öğrenme kazandırıyor, hareketli ağda kaybettiriyor. Ayrıca rl, fz'ye göre 3,4 kat daha sık komşu değiştiriyor (değişim 2,70'e karşı 0,79). fx'in histerezis terimi bu sorunu hedefliyor; ne kadar işe yaradığını `fx_test` gösterecek.

## 2. Öneriler (beklenen fayda / iş miktarı sırasıyla)

### 2.1 Bağlantı ömrü özelliği (hareketlilik için, en yüksek öncelik)
Aktörün girdilerinde (`candidates`, 14 özellik) bağlantının ne zaman kopacağını gösteren bir şey yok. `link_stability` var, ama geçmişe bakıyor.
Gözlemde kullanılmayan alanlar zaten mevcut: `distance_m`, `rssi_dbm` / `ewma_rssi_dbm`, `speed_mps`, `link_stability_age_s`.
- Basit tahmin: RSSI eğimi `rssi - ewma_rssi` ya da mesafe değişimi, `(menzil - mesafe) / yaklaşma hızı` → tahmini kalan ömür (LET).
- Literatürde rota kararlılığı en zayıf bağlantının ömrüyle sınırlıdır; LET'i yüksek bağlantı seçmek daha kararlı yol verir (Su ve Gerla'nın LET/RET çizgisi; Alzate ve Baras 2004 çevrimiçi kalan ömür tahmini).
- Bulanık tarafa doğal oturur: 2. aşamaya dördüncü giriş "bağlantı ömrü (kısa/orta/uzun)" ya da uygunluk (`suit`) hesabına katkı. 27 kural 81 kurala çıkar. Bunun yerine ayrı bir 1. aşama bloğu (ömür × kararlılık → "bağlantı riski") kural sayısını düşük tutar.
- Kaynak: PARRoT (Sliwa ve ark.) hareket bilgisini RL yönlendirmesine öngörülü şekilde katıyor.

### 2.2 "Fazla iyi" rota ilanı özelliği (kara delik için)
Kara delik, `advertised_hops` ve `route_progress` değerlerini olduğundan iyi gösterir. Komşunun ilan ettiği atlama sayısı ile düğümün kendi tahmini (`estimated_hops_to_destination`) ve diğer komşuların ilanları arasındaki fark, güven puanı birikmeden önce erken bir işarettir.
- Özellik: `ilan_farkı = (diğer komşuların medyan ilanı - bu komşunun ilanı) / 10`, sıfırın altı sıfıra kırpılır.
- Saldırı başlangıcında (güven henüz düşmemişken) kaybı azaltması beklenir. Etiket kullanmaz, yereldir.

### 2.3 Belirsizliği açıkça modellemek (Beta / öznel mantık)
`NeighborMemory` zaten `b / (g + b + 2)` ile bir Beta itibarı tutuyor. Bunu öznel mantık üçlüsüne (inanç, inançsızlık, belirsizlik) çevirmek kolay: `u = 2 / (g + b + 2)`.
- Böylece 1. aşamadaki "güven × kesinlik" çifti tek ve kuramsal temeli olan bir girdiye dönüşür. Tezde "neden bu formül" sorusuna kaynakla cevap verilir (Jøsang'ın Beta itibar sistemi; Twigg 2003 öznel mantıkla yönlendirme).
- Yeni ve az denenmiş komşuya karşı "keşfet / sakın" dengesi açık hale gelir.

### 2.4 Açma-kapama ve akıllı gri delik dayanıklılığı
Literatür, unutma katsayısının iki yönlü bir ödünleşim olduğunu söylüyor. Hızlı unutma kötü davranışı siler, yavaş unutma iyileşen düğümü geç affeder. Çözüm olarak "kötü davranış sıklığı" bileşeni öneriliyor.
- fx'te 20 s yarı ömür sabit. İyi ve kötü kanıt için farklı yarı ömür (kötüyü daha yavaş unutmak) tek satırlık bir değişiklik.
- Kötü dönemlerin kaç kez başladığını sayan bir "dönüşüm sayacı" açma-kapama saldırganını yakalar.
- Bunun için yeni bir saldırı koşulu gerekir: belirli aralıklarla açılıp kapanan gri delik (suites.py'ye `hareketli3_onoff`). Bu, tezde "uyarlanabilir saldırgan" başlığı olarak da güçlü durur.

### 2.5 Kısıtlı eğitim: saldırısız PDR tabanı (Lagrange PPO)
Ön koşul "saldırısız PDR kaybı ≤ 1 puan" şu an yalnız testte kontrol ediliyor, eğitimde ödülün içinde yok.
- PPO-Lagrange ile bu kural eğitime kısıt olarak girer: ödül = APDR − λ·max(0, PDR_fz − PDR − 1), λ otomatik ayarlanır. Salınımı azaltmak için PID-Lagrange önerilir.
- Kazanç: eğitimin hedefi ile karar kuralı aynı şeyi ölçer. Bu tutarlılık savunmada iyi bir argüman olur.

### 2.6 Eğitim dağılımı: hareketli koşulları ağırlıklandırmak
DRL yönlendirme politikaları genelde eğitim senaryosuna benzeyen ortamlarda test ediliyor; genelleme ayrı bir sorun (DeepCQ+, 2021; sürekli öğrenmeyle yönlendirme genellemesi, 2025).
- Basit: eğitim senaryolarında hareketli oranını artırmak.
- İleri: "aktif alan rastgeleleştirme", yani politikanın en kötü olduğu koşulu daha sık örneklemek. Karar kuralı en kötü tohuma baktığı için en kötü duruma göre eğitmek tutarlı.

### 2.7 Yorumlanabilirlik çıktısı (tez için, deney gerektirmez)
fx'in en güçlü yanı kurallarının okunabilmesi; bu şu an raporda yalnız üyelik grafiğiyle gösteriliyor.
- Eğitilmiş `q1` (16 kural) ve `theta` (27 kural) değerlerinden "EĞER güven düşük VE kesinlik yüksek İSE risk 0,93" türünden bir kural tablosu üretmek.
- Etkisi küçük kuralları budayıp performansın değişmediğini göstermek (budanmış fx ile tam fx karşılaştırması).
- Bu, karşılaştırmadaki "sinir ağı rl"ye karşı fx'in nitel üstünlüğüdür. Sonuçlar eşit çıksa bile tezin katkısı olarak durur.

## 3. Önerilen sıra
1. `fx_test` sonucunu bekle ve kurala göre karar ver (bu gece).
2. 2.7: sonuç ne olursa olsun teze girer, simülasyon gerektirmez.
3. Hareketlide fz önde kalırsa: 2.1 + 2.2'yi birlikte `fx2` olarak ekle, 2.6 ile eğit. Bu pakette yalnız iki yeni özellik ve bir eğitim ayarı var, yani küçük bir değişiklik.
4. Zaman kalırsa 2.4 (yeni saldırı koşuluyla) ve 2.5.

## Kaynaklar
- PARRoT, RL tabanlı öngörülü yönlendirme: https://arxiv.org/pdf/2012.05490
- Alzate ve Baras 2004, kalan bağlantı ömrü tahmini: https://terpconnect.umd.edu/~baras/publications/papers/2004/AlzateB_2004.pdf
- Bağlantı ömrünün tahmin edilebilirliği: https://www.eecis.udel.edu/~bohacek/Papers/LinkPredictability.pdf
- DeepCQ+, MANET için dayanıklı çok ajanlı DRL yönlendirme: https://arxiv.org/pdf/2101.03273
- Farklı hareketli ağlara genelleme: https://arxiv.org/html/2509.23913v1
- Aktif alan rastgeleleştirme: https://arxiv.org/pdf/1904.04762
- Unutma katsayısı ve açma-kapama saldırısı (ns-3): https://www.ijert.org/initial-trust-of-newcomers-and-forgetting-factor-in-trust-based-gateway-discovery-for-an-integrated-internet-manet-under-on-off-attacks-an-ns-3-study-ijertv15is100496
- Öznel mantıkla yönlendirme (Twigg 2003): https://www.cs.ox.ac.uk/people/andy.twigg/pubs/2003-trustrouting.pdf
- Paket düşüren düğüm tespiti için güven çerçevesi: https://arxiv.org/pdf/1010.5176.pdf
- Lagrange yöntemleri ve maliyet sınırı seçimi: https://arxiv.org/pdf/2510.17564v2
- Kablosuz ağda kısıtlı PPO: https://arxiv.org/html/2602.13207
- Derin RL politikalarını TSK bulanık kurallara damıtma: https://arxiv.org/pdf/2603.13257v1
