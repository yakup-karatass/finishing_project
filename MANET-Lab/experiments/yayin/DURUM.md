# Yayın adayı: durum (17 Aralık 2026)

Geliştirme yerleşimleri 601-604, 50 düğüm, 3 koşul (sabit kara delik, sabit gri delik %25, hareketli kara delik), yerleşim ve koşul başına 1 koşu.
Saldırı sırasında teslim ortalaması (%). Küçük örnek; güven aralığı hesaplanmadı. Ayarlar bu yerleşimlerde seçildi, bu yüzden sonuç kanıt sayılmaz.

| Yöntem | Ortalama |
|---|---|
| ai@1 (eğitilmiş Hafızalı Fuzzy-MAPPO) | 74,5 |
| ai@1 + kusursuz saldırgan bilgisi, yerel karar | 79,4 |
| deger: kusursuz bilgi + anlık yol değeri | 96,2 |
| febO: kusursuz bilgi + gecikmeli, gerçekçi yol değeri paylaşımı | 90,8 |
| feb20: elle ayarlı bulanık kurallar, eğitim yok | 76,7 |
| febB10: Beta (bulanık olmayan) tahmin, eğitim yok | 78,1 |

## Bulgular
- Yol değeri paylaşımı eleme testini geçti (febO).
- Bulanık sürüm Beta tahmininden iyi değil: bulanık mantığın katkısı henüz gösterilmedi.
- İlk iki sürüm (p3.jsonl içindeki feb, febB) eski kurallarla koştu: 48,9 ve 48,8.
- Dış inceleme: "güven x yol değeri" tek başına yeni değil (RRP, QFRP, MRTS, semiring güven). Savunulabilir iddia: bulanık mantık "kötü" ile "emin değilim"i ayırır, RL belirsiz yollara verilecek trafiği öğrenir.
- Güç artırarak saldırganı atlamak olmaz: menzil 80 m'de kesiliyor.

## Sıradaki adımlar
1. Bulanık çıktıyı ikiye ayır: risk ve belirsizlik. Gecikmeli bildirimde hızlı iyileşmeyi dene.
2. RL: belirsizlik bedeli, yoklama payı, sıcaklık ve kuyruk ağırlığını MAPPO ile 16-25 düğümde eğit (train.py'ye dokunma, burada yeni dosya).
3. Başarı kuralını test yerleşimlerinden (701-730, hiç kullanılmadı) önce yaz. Öneri: en iyi yönteme göre en az +3 puan, alt sınır > 0; Beta ve MLP sürümlerine ve RL'siz sürüme göre en az +2 puan.
4. Yalan söyleyen saldırgan (febL) testi; ek bildirim yükünü ölç (hellos, triggered). Bildirimler şimdilik Python'da benzetiliyor, hava süresi sayılmıyor.
5. Karar ve ayrı rapor.

Çalıştırma: `kos.sh BELLEK_MB tavan.py --models ~/stab/models --out ~/yayin/X.jsonl --layouts 4 --workers 10 --policies ... --cases ...`; özet: `python3 ozet.py a.jsonl,b.jsonl yontem1,yontem2`.

## 17.12 öğleden sonra: kurtarma eklendi, eğitim başladı

- **Kurtarma** (`manet-recovery.h`, ayrı program `~/tools/manetkurtarma`, `build_kurtarma.sh`): düğüm verdiği paketin kopyasını tutar,
  sonraki düğümün ilettiğini duymazsa başka komşudan yeniden gönderir. Zamanlayıcı ölçülen gecikmeye uyar, kopya derinliği sınırlıdır.
- Geliştirme yerleşimleri 601-604, 3 durum, saldırı altında teslim: `ai@1` 74,5; aynı kurtarmayla `kurt:ai@1` 89,7; eğitimsiz yeni yöntem
  `feb10` 89,8; gerçek düşürme oranlarıyla `febO` 95,6 (v4); kusursuz bilgi `deger` 96,2. **Asıl sıçrama kurtarmadan geliyor; yeni yönlendirme henüz fark yaratmadı.**
- İlk sürüm (v3) hareketli ağda fırtına yaptı (50 bin yeniden gönderim). v4 derinlik sınırı getirdi. v4'teki 92,4, v5'te 89,8 oldu: 4 yerleşimde oynama bu kadar.
- Bağımsız kod incelemesi eğitimden önce zamanlayıcı, maliyet hizalama ve RL kontrolü hatalarını buldu; hepsi v5'te düzeltildi. Eski yarım eğitim kullanılmadı.
- 16-36 düğümlü eski eğitim koşulları elle yazılmış kurallarla zaten %100 çözülüyor (`zorluk.py` ile zor koşullar seçildi).
- Literatür raporları: (işe yarayanlar), `035` (kaçınılacaklar). Kurallar: `BASARI_KURALI.md`.

**Sürdürme:** `egit_hepsi.sh 1 30` (kaldığı yerden devam eder) -> `son_test.sh 701 12 ...` -> `sonuc.py`.

## 17.12 akşam: ilk eğitim bitti, test seti açılmadı

- 4 model, 30 tur. En iyi doğrulama (32 küçük ağ, saldırı altında teslim %): bulanık 89,4; MLP 89,9; Beta 88,8; RL'siz etiket ayarı 89,1. Farklar tur içi oynamadan (1-4 puan) küçük: **RL katkısı ve bulanık mantık katkısı görünmüyor.**
- Ağırlıklar başlangıçtan çok az oynadı; kopya kararı bulanık modelde 27 kuralın hepsinde "duyulmazsa yeniden gönder" kaldı, doğrulamada hiç kopya yok.
- 601 / hareketli gri delik (1 koşu): yeni yöntemler 89-92, `kurt:ai@1` 99,7, `kurt:fz` 99,7, `kurt:rl@3` 97,4. Yeni yöntemin yolları 4,4-4,8 adım, `kurt:ai@1` 3,2.
- Olası neden (sınanıyor): yeni yöntem bağlantı kararlılığını ve hedefe ilerlemeyi görmüyor, eskiler görüyor. `feb2.py` bunları ekler.
- Karar: **701-730 hâlâ kullanılmadı.** Önce 605-610'da karşılaştırma (`~/yayin/gel.jsonl`), 605-608'de sürüm seçimi (`~/yayin/feb2.jsonl`).
  Seçilen sürüm 611-620'de doğrulanmadan ve RL'ye gerçek etki alanı verilmeden test setine geçilmeyecek.

## 24.12: ikinci sürüm denemesi (605-608, saldırı altında teslim %, eşleşen yerleşim n=2-4)

| Yöntem | Ortalama |
|---|---|
| feb10 (ilk sürüm) | 94,4 |
| feb2 sürümleri (ilerleme, kararlılık, MAC tekrarı, ileri süzgeç) | 89,8-94,4 |
| kurt:ai@1 | 94,6 |
| kurt:rl@3 | 97,5 |
| kurt:fz | 97,4 |

- Hiçbir sürüm eski yöntemleri (aynı kurtarmayla) geçmedi; en iyisi eşit. 3 koşu zaman aşımı. Örnek küçük, kanıt değil ama yön açık.
- Sonuç: yol değeri paylaşan bulanık+RL yöntemi bu haliyle eskilerden iyi değil. Asıl kazanç kayıp paket kurtarmadan geliyor.
- 701-730 kullanılmadı. Dosyalar: ~/yayin/gel.jsonl, ~/yayin/feb2.jsonl.

## 24.12 öğle: yön değişikliği, kurtarmalı Fuzzy-MAPPO eğitimi

- Veri: en iyi sonuç eski Fuzzy-MAPPO'dan (rl@3, 27 kurallı ANFIS aktör) ve kurtarmadan geliyor (605-608, 97,5).
- Yeni yol: aynı aktör kurtarma açıkken, ek gönderim bedeliyle, zor 25 düğümlü sahnelerde ince ayarlanıyor (`egit_rl.py`, rl@3'ten başlar).
  Yedek komşu sırası aktörün kendi puanından geldiği için RL hem sonraki düğümü hem kurtarma sırasını belirliyor.
- Koşular: `~/yayin/model/rlk_1`, `rlk_2` (kurtarmalı), `rlkyok_1` (aynı ince ayar kurtarmasız; "daha uzun eğitim" etkisini ayırır). 80 tur, ~145 s/tur.
- Doğrulama (egit.scene, 18 ağ): rl@3 + kurtarma, eğitimden önce 90,9.
- Sıradaki: bitince 605-620'de kurt:rl@3, kurt:fz, kurt:ai@1 ile karşılaştırma; iyi ise bulanık kurallardan kurtarma kararı (yeniden gönder / kopyala) ikinci aşama. 701-730 en sonda.
- 24.12 14.20: kullanıcı isteğiyle durduruldu. rlk_1 38/80 (doğrulama it30 91,9), rlk_2 38/80 (it30 91,1), rlkyok_1 52/80 (it50 63,6). Sürdürme: `egit_rl_hepsi.sh` (WSL'de, arka planda).

## 25.12 gece: kurtarmalı ince ayar sonucu (611-620, ilk 228/360 koşu)

- Hareketli ağ, saldırı altında teslim (n=6 yerleşim): kurt:rl@11 94,9/97,3; kurt:rl@12 95,0/97,5; kurt:rl@21 (kurtarmasız eğitilmiş) 96,2/99,2; kurt:rl@3 96,8/98,9; kurt:fz 93,1/98,4; kurt:ai@1 94,5/97,6 (bh/gh25).
- Kurtarmalı ince ayar eski modeli geçmedi; kurtarmasız ince ayar daha iyi çıktı. Saldırısız durumda yeni modeller 1,4-4 puan geride.
- Doğrulamadaki artış (90,9 -> 92,3/94,2) 25 düğümlü eğitim ağlarına özgü kaldı; 50 düğüme taşınmadı.
- Yorum: en iyi aday değişmedi: rl@3 (Fuzzy-MAPPO) + kurtarma. Kalan 132 koşu (sabit ağlar) sürüyor.
- Tam tablo (228/360 koşu; sabit ağlarda 7, hareketlide 6 yerleşim; ikinci geçiş yeni satır eklemedi), saldırı ortalaması: kurt:rl@21 96,2; kurt:rl@3 95,6; kurt:fz 94,0; kurt:rl@11 93,8; kurt:ai@1 93,7; kurt:rl@12 93,2.
  kurt:rl@3 - kurt:fz +1,55 [-0,01, +3,28]; - kurt:ai@1 +1,83 [-0,61, +5,08]. Saldırısız kayıp yok. Gecikme kurt:rl@3 50 ms, ek gönderim 1911.

## 25.12 sabah: son test + gecikme çalışması
- Son test (701-712, 7 yöntem) başladı: `~/yayin/son.jsonl`, `WORKERS=6 son_test.sh 701 12 ...`.
  Ara sonuç (5 ağ): kurtarmalı yöntemlerin hepsi saldırı altında ~%99,1; kurtarmasız 80-84.
  Gecikme: kurt:rl@3 49 ms (hareketli 73-93), kurt:ai@1 30, kurt:fz 59; kurtarmasız 11-14.
- Gecikmenin kaynağı kurtarma beklemesi: zamanlayıcı en az 40 ms (ilk seferde 60, tavan 300), mean+4·sapma.
  rl@3 hareketli ağda rota değiştirme 3,12 (ai@1 0,64), yeniden gönderim 1483 (ai@1 983).
- Kurtarmaya yeni ayarlar (verilmezse eski davranış, birebir doğrulandı 611 sabit_bh: 79,55 / 13,06 ms):
  `deadline_s`, `first_s`, `cap_s`, `k`, Python'da `gate` (bulanık risk ≥ gate ise 2 kopya).
  tavan.py adı: `kurt:rl@3+t10+f20+k2+g40+d100`. İkili: `KURT_EXE=~/tools/manetkurtarma3/...` (ayrı derleme; asıl ikili değişmedi).
- İlk işaretler (1 ağ): d100 gecikme 85→21 ama teslim −12 puan (kabul edilmez). g40+k2 sabit ağda kötü (13→49 ms, ek iletim ×3,7).
- Literatür (dış inceleme: sıra 1 kısa zamanlayıcı, 2 riske bağlı kopya, 3 EDCA önceliği, 4 gecikme cezalı Fuzzy-MAPPO, 5 fırsatçı yönlendirme, 6 FEC.
  agy (038) boş döndü.
- Tarama `~/yayin/gec.jsonl` (611-614, 5 kol) ve gecikme cezalı eğitim `dg2_1` (λ=0,2, `egit_gecikme.sh`) koşuyor.
  Ceza: adım başı λ·(teslim/beklenen)·min(4, gecikme/25 ms); en fazla 0,8 < kayıp paketin 1'i.
- 09:45 tarama iki kez bellek sınırında öldü (oom-kill, 1900 MB, 2 işçi; hareketli ağ işçi başı >600 MB). 1 işçi, 2600 MB ile yeniden başladı.
- Kapatma sonrası devam (hepsi kaldığı yerden; biten koşular/turlar korunur):
  `bash experiments/yayin/devam_son.sh`, `bash experiments/yayin/devam_gec.sh`, `bash experiments/yayin/egit_gecikme.sh dg2_1 0.2 1 3`.

## 25.12 11:10 devam
- Kapatma sonrası üçü de kaldığı yerden sürdü (son 291/504, eğitim dg2_1 8/40).
- Tarama sonucu (611 hareketli3_bh, tek ağ): kısa zamanlayıcı ve önden kopya hareketli ağda yıkıcı:
  t10+f20+k2 %85,8 / 456 ms / ek 14591; +g40 %80,8 / 703 ms / 18307; g40 %93,2 / 123 ms / 8146; t20 %97,2 / 126 ms / 3529.
  Erken zaman aşımı → gereksiz yeniden gönderim fırtınası → kanal tıkanıyor. dış inceleme sıra 1-2 elendi; tarama durduruldu.
- Kalan yol: gecikme cezalı Fuzzy-MAPPO. dg2_1 (λ=0,2) ve dg1_1 (λ=0,1, `egit_gecikme.sh dg1_1 0.1 1 3`) koşuyor.
  Sırada: EDCA önceliği (dış inceleme sıra 3), eğitimler sonuç vermezse.

## 25.12 13:00 701-712 son test bitti (504/504, başarısız koşu yok)

Saldırı altında teslim (4 saldırı durumu, yerleşim ortalaması): kurt:rl@21 96,8; kurt:rl@3 96,5; kurt:ai@1 95,5; kurt:fz 95,2; ai@1 72,4; fz 70,5; rl@3 68,0.
- Kural 1 (eski yöntemlere aynı kurtarma, +3 ve alt sınır > 0): kurt:fz +1,30 [-0,21, +3,37], kurt:ai@1 +0,99 [-0,65, +2,98], kurt:rl@21 -0,33. **GEÇMEDİ.**
  Kurtarmasız yöntemlere göre +24 ile +28 puan, geçti.
- Kural 4 (saldırısız kayıp en çok 1 puan): hepsine karşı geçti.
- Gecikme (saldırı ortalaması): kurt:rl@3 57,7 ms, kurt:ai@1 40,3, kurt:fz 58,1, kurtarmasız 11-13. Ek gönderim kurt:rl@3 1983, kurt:ai@1 1502 (1,32 kat, kural 5 geçti).
- Yorum: kazancın asıl kaynağı kurtarma katmanı. Fuzzy-MAPPO kurtarmalı haliyle eski yöntemlerden 1-1,3 puan önde ama aralık sıfırı içeriyor.
- Dosya: `results/yayin_20261217/son.jsonl`.
- Sıradaki: `dev_gecikme.sh` eğitimler bitince 611-620'de kurt:rl@31 (dg2_1), kurt:rl@32 (dg1_1), kurt:rl@3 karşılaştırır, `~/yayin/dg.jsonl`.

## 25.12 ~15:30 gecikme cezalı eğitim sonucu (611-620, 180/180 koşu)

| Model | Saldırı teslimi | Gecikme (saldırı ort.) | Hareketli gecikme | Ek gönderim |
|---|---|---|---|---|
| kurt:rl@3 | 95,6 | 59,5 ms | 77-106 ms | 1997 |
| kurt:rl@31 (dg2_1, λ=0,2) | 95,4 | 71,2 ms | 84-121 ms | 2053 |
| kurt:rl@32 (dg1_1, λ=0,1) | 95,1 | 64,2 ms | 75-123 ms | 1995 |

- Gecikme cezası gecikmeyi düşürmedi, artırdı. Teslim farkı anlamsız (+0,2/+0,5, aralık sıfırı içeriyor).
- Yorum: gecikme yönlendirme kararından değil, kurtarma bekleme süresi ve hareketli ağdaki yeniden gönderimden geliyor. Ana seçim (kurt:rl@3) değişmedi.
- Sıradaki aday: kurtarılan paketlere 802.11e EDCA AC_VO önceliği (dış inceleme #3). Kullanıcı onayı bekleniyor.
- Dosya: `~/yayin/dg.jsonl`.

## 25.12 14:30 EDCA önceliği (dış inceleme #3)

- Kod: `manet-recovery.h` plan alanı `tos` (kurtarılan pakete IP TOS; QoS açıkken TOS>>5 802.11e önceliği). `tavan.py` eki `p5` (video), `p7` (ses).
- `build_kurtarma.sh` `KURT_QOS=1` ile QoS açık ayrı ikili: `~/tools/manetkurtarma4`. QoS'suz ikili + p7 asıl sonucu birebir verdi (611 sabit_bh 79,5478).
- Duman (611, 1 yerleşim): hareketli3_bh asıl 95,6/63,8 ms; QoS işaretsiz 89,5/126 ms; p7 91,5/52 ms; p5 95,5/52 ms. sabit_bh asıl 79,5/13,1; p5 87,8/22,7.
- Koşu: `dev_edca.sh` -> `~/yayin/edca.jsonl` (kurt:rl@3+p5, +p7, kurt:ai@1+p5, kurt:fz+p5; 611-620, 6 durum). Kaldığı yerden sürer.

## 25.12 15:40 Yeni saldırılar (hocanın isteği)

- `manet-security.h` (yayin) genişletilmiş saldırı modeli; `KURT_SALDIRI=1` ile ayrı ikili `~/tools/manetkurtarma6`. Türler: sinkhole (sahte 1 adım rota ilanı + düşürme), onoff (2 sn aç/2 sn kapa kara delik), tamper (iletir ama bozar; hedef atar), flood (içeriden 50 pps x 512 B yayın seli), jam (2 yabancı radyo, 400 pps x 1000 B, CSMA'ya uyar), mixed.
- Python: `core/models/attack.py`, `core/models/security.py`, `simulators/ns3/simulator.py` yeni türleri kabul eder. `tavan.py` durumları `sabit_/hareketli3_` + `sh, oo, tm, fl, jm, mx`. Saldırısız ikili için `BASE_EXE`.
- Uyum: yeni ikilide sabit_bh 79,5478 ve sabit_gh25 99,6845 eskisiyle birebir. Dış inceleme karar hatası bulmadı.
- Duman (611 sabit, saldırı penceresi teslimi apdr / gecikme ms): kurt:rl@3 | rl@3
  sh 2,4/24 | 1,2/248; oo 99,7/23 | 82,8/8; tm 14,0/11 | 62,3/8; fl 80,2/882 | 90,5/31; jm 73,4/1085 | 25,5/92; mx 20,8/293 | 5,6/81.
- Yorum: sinkhole yöntemi çökertiyor (ilan edilen adım sayısına güveniyor). Değiştirme pasif onayı kandırıyor, kurtarma işe yaramıyor. Sel ve tıkamada kurtarma yeniden gönderim fırtınası yapıyor (gecikme ~1 s).

## 25.12 16:00 EDCA sonucu (611-620, 240/240)

Saldırı teslimi / gecikme (saldırı ort.) / ek gönderim: kurt:rl@3 (QoS yok) 95,6 / 59,5 ms / 1997; +p7 93,9 / 42,5 / 2422; +p5 92,3 / 57,2 / 2732; kurt:fz+p5 92,6 / 50,5; kurt:ai@1+p5 91,5 / 33,4.
- p7 hareketli gecikmeyi 106 -> 56 ms indiriyor (toplam -%29) ama teslim 1,6 puan düşüyor (aralık [-3,9, +1,0]); sabit_bh 91,9 -> 89,0.
- QoS açmak (BE kuyruğunun AIFSN'i 3) tüm trafiği yavaşlatıyor; p5 kötü. Karar: "teslimi düşürmeden" şartını sağlamadı, ana yönteme alınmadı. Raporda "gecikme modu" seçeneği olarak yazılabilir.

## 25.12 16:00 Ölç ve savunma kur (kullanıcı kararı)

- Ölçüm: `olc_saldiri.sh` (701-706, 12 yeni durum, kurt:rl@3, kurt:ai@1, kurt:fz, rl@3, ai@1, fz; `manetkurtarma6`) -> `~/yayin/saldiri.jsonl`. Kaldığı yerden sürer.
- Savunmalar (`manet-recovery.h`, ikili `~/tools/manetkurtarma7`, varsayılan kapalı):
  - `s1` watchdog: sonraki düğümün ilettiği yük saklanan kopyadan farklıysa kanıt sayılmaz, temiz kopya hemen başka komşuya gider (Marti vd. 2000).
  - `s2` ilan filtresi: kendi kanıtına göre düşüren komşunun (en az 3 kaçırma ve kaçırma > başarı) ve yolunda böyle düğüm olan ilanlar kullanılmaz, yayılmaz.
  - `l10` hız sınırı: düğüm başına saniyede en çok 10 ek gönderim.
- Deneme: `dev_savunma.sh` (611, sabit) -> `~/yayin/savunma.jsonl`.
- 611 sabit sonuç (apdr / gecikme ms / ek): savunmasız -> s3+l10: sh 2,4/24/5343 -> 60,5/13/613; tm 14,0/11/774 -> 72,2/12/1141; fl 80,2/882/13381 -> 93,6/132/2769;
  mx 20,8/293/6975 -> 87,0/19/1151; jm 73,4/1085/15948 -> 45,3/201/2490 (hız sınırı tıkamada kurtarmayı kesiyor); bh 66,4/13 -> 66,5/10; yok 100/10 -> 100/10.
- İkinci deneme: 612, sabit + hareketli, l10 ve l20 -> `~/yayin/savunma2.jsonl`.

## 25.12 yeniden başlatma öncesi durdurma

- Durum: `saldiri.jsonl` 109/432, `savunma2.jsonl` 15/39 satır (hepsi sağlam; kopyası `results/yayin_20261217/`).
- Sürdürme (WSL, iki ayrı arka plan işi; ikisi de yazılmış satırları atlar):
  1. `bash experiments/yayin/olc_saldiri.sh`
  2. `FIRST=612 N=1 OUT=~/yayin/savunma2.jsonl POL=kurt:rl@3,kurt:rl@3+s3+l10,kurt:rl@3+s3+l20 CASES=sabit_sh,sabit_tm,sabit_fl,sabit_jm,sabit_mx,sabit_bh,hareketli3_sh,hareketli3_tm,hareketli3_fl,hareketli3_jm,hareketli3_mx,hareketli3_bh,hareketli3_yok bash experiments/yayin/dev_savunma.sh`
- 612 sonucu (apdr): s3+l20 en iyi genel (sh 68,5/88,2; tm 95,6/96,1; mx 89,4/96,4; bh 97,9/94,3; jm ~100); sel zayıf (71,6/59,8). Seçim: `s3+l20`.
- Savunmalı görülmemiş test: `olc_savunma.sh` (olc_saldiri bitince başlar) -> `~/yayin/savunmali.jsonl`; kurt:rl@3/ai@1/fz + s3+l20, 701-706, 18 durum.
- Güç modu kullanıcı isteğiyle "En iyi performans" (AC overlay ded574b5...). Ölçüm 8 işçi, MEM 7000.
- 18:35 hızlandırma: savunmalı kurt:rl@3 hemen başladı (`WAIT=0 WORKERS=3 MEM=3200 POL=kurt:rl@3+s3+l20 OUT=~/yayin/savunmali_rl.jsonl olc_savunma.sh`);
  eski yöntemlerin savunmalısı `olc_saldiri.sh` bitince (`WAIT=1 WORKERS=7 MEM=5200 POL=kurt:ai@1+s3+l20,kurt:fz+s3+l20 OUT=~/yayin/savunmali.jsonl`). Sonra gecikmeye dönülecek (kullanıcı).

## Savunmalı held-out sonucu (25 Aralık 2026, ~20:50)

Tüm ölçümler bitti, 0 hata: saldiri.jsonl 432, savunmali_rl.jsonl 108, savunmali.jsonl 216 koşu (701-706, 18 vaka).
Özet: `results/yayin_20261217/ozet_saldiri.txt` (`python3 ozet_saldiri.py saldiri.jsonl savunmali_rl.jsonl savunmali.jsonl son.jsonl`).

Saldırı vakalarında ortalama (apdr / gecikme / ekstra iletim):
- kurt:rl@3+s3+l20 84.3 / 148 ms / 2326; kurt:ai@1+s3+l20 84.4 / 137 ms; kurt:fz+s3+l20 84.1 / 157 ms
- savunmasız: kurt:rl@3 73.0 / 282 ms / 4446; kurt:ai@1 74.0; kurt:fz 72.2; rl@3 49.7; ai@1 56.2; fz 52.5

Eşlesik farklar:
- Savunma katkısı: rl@3 +11.4 [+6.8, +16.3], ai@1 +10.4, fz +12.0. Sinkhole +28..+37, tamper +39..+49, mixed +18..+34; jam -9.5 (kötüleşti); bh/gh/onoff/flood ≈ 0.
- Savunmalı yöntemler arası: rl@3 - ai@1 -0.02 [-1.7, +1.6]; rl@3 - fz +0.19 [-1.3, +1.6]. Kural 1 yeni saldırılarda GEÇMİYOR.
- Kurtarmasız yöntemlere karşı +28..+35 puan.
- Saldırısız kayıp: savunmalı - savunmasız rl@3 -1.70 [-5.0, +0.1] (sabit_yok 99.9 -> 96.4). Kural 4 (≤1) sınırda geçmiyor.
- Gecikme savunmayla yarıya indi (282 -> 148 ms) ama flood/jam altında 300-650 ms.

Yorum: savunma katmanı yöntemden bağımsız çalışıyor; fark yaratan savunma, öğrenen yönlendirici değil. Açıklar: jam ve sabit_yok'ta yanlış şüphe (muhtemelen çarpışma kaynaklı kaçırılan dinlemeler), flood'da düşük teslim.

## Sıradaki plan (25 Aralık 2026 akşamı; kullanıcı "devam et" diyene kadar bekle)

Hiçbir iş çalışmıyor; tüm ölçümler bitti ve kaydedildi. Hiçbir şey commit edilmedi.

1. Gecikmeyi teslim oranını düşürmeden en iyi şekilde azalt (öncelik).
   - Bilinen: kurtarma gecikme ekliyor (hareketli 80-107 ms; flood/jam 300-1100 ms).
   - Reddedilenler: kısa zamanlayıcı, proaktif kopya, gecikme cezalı eğitim (rl@31/32), EDCA (PDR -1.6; "düşük gecikme modu" seçeneği olarak yazılabilir).
   - Denenecek fikirler: fırsatçı iletim (opportunistic forwarding), FEC, savunmanın rate limit'inin gecikmeye etkisi.
   - Ayar sadece geliştirme ağlarında (601-620); seçilen değişken held-out'ta bir kez ölçülür.
2. Sonra savunma açığı: jam altında -9.5 puan, saldırısız -1.7 puan (sabit_yok 99.9 -> 96.4), flood'da düşük teslim. Şüphe kuralı (missed >= 3) çarpışma kaynaklı yanlış şüphe üretiyor olabilir; doğrulanmadı.
3. Yeni saldırılarda Kural 1 geçmiyor (savunmalı rl@3 ≈ ai@1 ≈ fz). Rapora dürüst yazılacak ya da RL'in savunmayla birlikte katkı sağlayacağı bir yol aranacak.
4. Sonra: 27 Aralık rapor (Türkçe PDF), /verify + commit, 2024 makale testi, hoca geri bildirimi, çevrimiçi öğrenme.

Not: Windows güç kaplaması "En iyi performans" olarak bırakıldı (eski değer: varsayılan/boş).

## 26.12 gecikme dağılımı (gec2, 611-616, 6 eski vaka, 216 koşu, 0 hata)

Yeni ölçüm: `~/tools/manetkurtarma8` paket başı gecikme histogramı (5 ms kutu) verir; `env.py` saldırı penceresinde d50, d95,
ot50/ot100/ot150 (gönderilenin yüzde kaçı 50/100/150 ms içinde geldi) yazar. Uyum: 611 sabit_gh25 pdr 99.6845 aynı.
Özet: `python3 ozet_gecikme.py kurt:rl@3 gec2.jsonl`.

- kurt:rl@3: ort 50.5 ms, medyan 15, p95 265, ot100 85.7 (hareketli: ort 81, p95 433, ot100 80.4).
- Ortalamayı kurtarılan geç paketler şişiriyor; medyan kurtarmasızla benzer (15 vs 10 ms).
- kurt:ai@1 - kurt:rl@3: ot100 +3.2 [+0.6, +5.8], ort gecikme -16.7, apdr -1.2 [-2.7, +0.0].
- +d150 (150 ms'den eski paketi kurtarma): ort -26.5, p95 -163, ot100 +2.3 [+0.8, +3.8] ama apdr -3.3 [-5.8, -1.1].
- +f100 (bekleme tavanı 100 ms) kötü: yeniden gönderim fırtınası, ot100 -4.5, ort +20.
- Sırada: gec3 (`manetkurtarma9`, `+a1000`/`+a500` komşu başı bekleme, dış inceleme önerisi, gec4 (`+d300`, `+d500`).

## 26.12 gece: gecikme seçenekleri (611-616, 6 eski vaka; fark kurt:rl@3'e göre, eşlesik)

- gec3 (`manetkurtarma9`, OOM ile 63/108'de kesildi): `+a1000`/`+a500` komşu başı bekleme: apdr -0.3, ot100 -1.2/-1.8, gecikme +5..+8. Bırakıldı.
- gec5 (`manetkurtarma10`, 180/180):
  - `+d500`: ort -14.2 ms [-22.9, -7.2] (50.5 -> 36.2), p95 -99, ot100 +1.6 [+0.5, +2.9], apdr -0.6 [-1.4, +0.04]. EN İYİ ADAY.
  - `+d300`: ort -17.6, ama apdr -3.2 [-5.0, -1.6]. Red.
  - `+h50` (yaşlı paket yarım bekleme), `+o1000` (yeni duyulan yedek önce): etkisiz/kötü. Red.
- Sırada: gec6 (`+q20`, `+q40` MAC kuyruğu, `rl@3+q20`), gec7 (`+d400`, `+d750`), gec8 (`manetkurtarma11` QoS: `+p7`, `+d500+p7`).
- gec6 (108/108): MAC kuyruğu `+q20`/`+q40` etkisiz (sabit ağda sonuç birebir aynı: kuyruk dolmuyor). Kuyruk şişmesi kaynak değil; kuyruk kurtarma bekleme zincirinden. Red.
- Sırada ek: gec9 (`+m150` bekleme tavanı 150 ms, `+k2`, `+d500+m150`).
- gec7/gec8 (72+72, 0 hata; fark kurt:rl@3'e göre):
  - `+d400`: ort -12.0, apdr -1.4 [-2.7, -0.3]; `+d750`: ort -0.9, ot100 -2.1. Etki tekdüze değil (gürültü ±1 puan).
  - `+p7` (QoS `manetkurtarma11`): ort -14.2, apdr -1.2 [-2.1, -0.4]; `+d500+p7`: apdr -1.8. Red.
  - `+d500` hâlâ en iyi; held-out belirleyici olacak.
- Sırada: gec9, sonra gec10 (`kurt:rl@3+s3+l20` vs `+s3+l20+d500`, savunmayla birleşim).
- gec9 (108, 0 hata): `+m150` (tavan 150 ms) ot100 -5.5, ort +33; `+k2` ort +16; `+d500+m150` apdr -1.0. Bekleme kısalınca erken yeniden gönderim fırtınası. Red.
- SEÇİM: `d500` (kurtarma 500 ms'den eski pakete uğraşmaz). Held-out kuyrukta (gec10 bitince, `sira_g.sh`):
  `olc_gec.jsonl` 701-712, 6 eski vaka: kurt:rl@3+s3+l20+d500 (aday final), kurt:rl@3+s3+l20, kurt:ai@1+s3+l20+d500, kurt:fz+s3+l20+d500;
  `olc_gec_saldiri.jsonl` 701-706, 12 yeni saldırı vakası: kurt:rl@3+s3+l20+d500 (savunmali_rl.jsonl ile kıyas).
- gec10 (72, 0 hata): savunmayla birlikte `+d500` - `kurt:rl@3+s3+l20`: apdr +0.46 [-0.39, +1.44], ot100 +2.1 [+0.6, +3.7], ort -10.2 ms [-16.7, -4.4]. Uyumlu.

## 26.12 gecikme held-out sonucu (olc_gec 288 + olc_gec_saldiri 72, 0 hata)
- Not: `_yok` vakalarında apdr 0 yazılı (saldırı penceresi yok); teslim için pdr kullanılmalı. `ozet_gecikme.py` "hepsi apdr" ortalaması bu yüzden düşük görünür.
- 6 eski vaka, 701-712, fark `kurt:rl@3+s3+l20+d500`'e göre:
  - `+d500` etkisi (`kurt:rl@3+s3+l20` - d500): ort +4.6 ms [+0.95, +8.35], d95 +39.5 [+8.7, +73.8]; saldırılı teslim -0.06 [-1.23, +0.96]; saldırısız teslim +0.89 [+0.25, +1.72] (d500 saldırısızda 0.9 puan kaybettiriyor).
  - GRU (`kurt:ai@1+s3+l20+d500`): teslim -1.21 [-3.57, +0.70], ort -7.5 ms [-10.9, -4.4], d95 -37.4. GRU daha hızlı, teslimde fark anlamlı değil.
  - Bulanık (`kurt:fz+s3+l20+d500`): teslim -0.26 [-1.66, +1.13], ort +2.4 [-1.1, +5.8], d95 +28.7 [+5.1, +54.1]. RL katkısı kuyruk gecikmesinde.
- Yeni saldırılar 701-706 (savunmali_rl.jsonl, build 7 ile eşleşik): `+d500` apdr -3.38 [-5.65, -1.38], ort -97.7 ms. Kayıp flood/jam'de: hareketli fl 50.6 -> 39.2, hareketli jm 36.2 -> 23.2, sabit jm 57.2 -> 50.0. Diğer saldırılarda ±2.
- Sonuç: d500 tıkanık ağda 500 ms'yi aşan paketleri bırakıyor. Dev'de (611-616, fl/jm) `d750`/`d1000` deneniyor: gec11.
- gec11 (dev 611-616, fl/jm 4 vaka, 96 koşu, 0 hata; fark `kurt:rl@3+s3+l20`'ye göre):
  - `+d500`: apdr -4.56 [-11.2, +1.8], ort -193 ms. Hareketli 58.9 -> 51.6. Tıkanıkta kayıp.
  - `+d750`: apdr -0.52, ort -132 ms.
  - `+d1000`: apdr +0.73 [-3.75, +5.42], ort -115 ms [-163, -69], d95 -490. Tıkanıkta en güvenli.
  - Held-out'ta tek sefer `+d1000`: olc_gec.jsonl (701-712, 6 eski vaka) ve olc_gec_saldiri.jsonl (701-706, fl/jm).

## 26.12 KARAR: `kurt:rl@3+s3+l20+d1000` (held-out, 0 hata)
- 6 eski vaka 701-712 (fark d1000 - karşılaştırılan): `kurt:rl@3+s3+l20`'ye göre saldırılı teslim +0.04 (fark yok), saldırısız -0.20 [-0.52, +0.01], ort -2.4 ms, d95 -19 ms [-38.6, -0.4].
  Mutlak: sabit ort 14.3 ms, medyan 11.7, d95 65, 100 ms içinde %95.8; hareketli ort 56.4, medyan 17.5, d95 308, 100 ms içinde %81.8.
- `d500` saldırısızda -0.69 [-1.28, -0.21] kaybettiriyor, fl/jm'de apdr -7.5 [-13.4, -1.5]. Red.
- fl/jm 701-706 (savunmali_rl.jsonl ile eşlesik): d1000 apdr -2.16 [-6.47, +2.28] (anlamlı değil), ort -138 ms [-182, -95].
- Açık kalanlar: GRU (`ai@1+d500`) d1000'den 9.7 ms hızlı, teslim -1.1 (anlamlı değil). Kural 1 (+3 puan) ai/fz'ye karşı geçmiyor. RL katkısı teslimde değil, gecikme kuyruğunda zayıf.

## 26.12 gecikme kök nedeni: MAC kuyruğunda head-of-line (manetkurtarma12/13)
- Hedef (kullanıcı): saldırısız ağda, sabit ve hareketli, tüm paketler dahil p95 <= 50 ms; teslimden %3-5 feragat kabul.
- Yeni ölçüler: `rec_share`/`rec_ms`/`clean_ms` (kurtarılan pay ve gecikmesi), `late`/`late_wait_s`/`link_loss`/`purged` sayaçları.
- 611 hareketli3_yok, `kurt:rl@3+s3+l20+d1000`: kurtarılan %12.3, ort 231 ms; kurtarılmayan 17.9 ms; zamanlayıcı ort 87 ms bekliyor.
  Geri kalan süre: kopan komşuya kuyrukta sırayla bekleyen çerçeveler, her biri 7 MAC denemesi (802.11g 6 Mbps, tek DCF kuyruğu).
- Yeni seçenekler: `u1` (bağlantı kopunca aynı komşuya kuyruktaki çerçeveler kuyruktan alınıp kurtarmaya verilir), `y<N>` (MAC deneme sınırı, `network.mac_retry`).
- 611 tek koşu: `+u1` pdr 99.6, ort 19.7, d95 80 (önce 97.3 / 44.3 / 215). `+u1+y3` 95.7 / 12.1 / 40, ot50 93.2. `+u1+y2` 92.2 / 10.3 / 30. `+u1+k2` 98.6 / 28.0 / 120.
- gec12: dev 611-616, 6 eski vaka: d1000, +u1, +u1+y3, +u1+y4, +u1+y3+r5+b6.
- gec12 (180, 0 hata): seçim `kurt:rl@3+s3+l20+d1000+u1+y4`. Saldırısız p95 sabit 25.8, hareketli 49.2 ms (önce 30.8 / 298); ort 10.3 / 13.6 ms.
  Fark d1000'e göre (36): teslim -1.17 [-2.12, -0.33], ort -26.7 ms, ot50 +5.3. `y3` teslim -3.2; `+u1` tek başına teslim +0.2 ama hareketli p95 108.
  Held-out yapılmadı; komutlar `DEVIR_TESTLER.md` T2/T3.
- gec13 (flood/jam, 611-616, 64 koşu): `+u1+y4` - `d1000`: apdr -0.21 [-4.27, +3.53], ort -166 ms, p95 -565, ot50 +18. Teslim hâlâ düşük (hareketli fl/jm %59).

## 26.12 gece: tüm ağ ölçütleri (Barış, macOS)
- Amaç: yeni algoritma ve eski yöntemler yalnız teslim ve gecikmeyle değil, bant genişliği, ek yük, güvenilirlik, güvenlik ve adaletle de karşılaştırılacak.
- macOS'ta `manetkurtarma13` derlendi. Kendi içinde belirlenimci (aynı koşu iki kez birebir aynı). Ubuntu'yla birebir değil
  (611 sabit_bh kurt:rl@3: Ubuntu pdr 79.55 / 13.1 ms, macOS 78.18 / 19.1 ms; derleyici farkı). Karşılaştırmalar aynı makinede yapılmalı.
- Yeni derleme seçeneği `KURT_OLCU=1` (`manet-olcu.h`, ikili `~/tools/manetkurtarma14`): yalnız gözlem. 611'de 3 koşu, 13 ile birebir aynı sonuç.
- Yeni alanlar (`env.network_stats`): chan_mean/chan_max (radyonun meşgul olduğu süre, %), airtime_s, tx_kbps, ctrl_kbps ve nrl (HELLO/keşif yükü),
  app_tx (teslim başına uygulama paketi iletimi, MAC tekrarları dahil), mac_retries, mac_drops, jitter, delay_sd, jain, flow_pdr_min, d99,
  outage_s (teslimi %50'nin altında kalan saniye), det_s ve det_found (saldırganı ilk işaretleme süresi ve oranı).
- İlk değerler (611, kurt:rl@3, sabit_bh): kanal ort. %10, en meşgul düğüm %19; kontrol yükü 259 kbit/s; jitter 6 ms; Jain 0,89 (bir akış %39).

## 27.12: fx kurtarma yığınında, tüm ölçütler (Barış, macOS, geliştirme 611-616)

- Politikalar: kurt:{rl@3, ai@1, fz, fx@1, fx@2, fx@3}+s3+l20+d1000+u1+y4; eski 6 vaka; 216 koşu, 0 hata.
  Ham veri ve özet: `results/fxk_dev_20261227/` (`ozet_tum.py`, referans kurt:rl@3+T, yerleşim kümeli bootstrap).
- fx@1 (rl@3'e göre fark, %95 GA): saldırılı sabit teslim +1,9 [0,2; 4,2]; saldırılı hareketli teslim +3,8 [1,1; 7,0],
  p95 -15 ms, p99 -23 ms, jitter -2,1 ms; saldırısız teslim +0,7 [-0,1; 2,0]. Kanal kullanımı sabitte -0,55 puan.
  Kurtarma ek gönderimi sabitte -300. Rota değişimi 2,7 yerine 0,2/s. Yanlış alarm değişmedi.
- fx@2 ve fx@3 saldırganı daha çok ve daha hızlı işaretliyor (%38-52, 2-4 s), ancak yanlış alarm %3-12'ye çıkıyor. Seçim: fx@1.
- Kontrol yükü (HELLO, ~257-300 kbit/s) bütün politikalarda aynı; yönlendirme kararı bunu değiştirmiyor.
- Not: bu ölçüm fx@1'i seçmek için yapıldı; doğrulama değeri yok. Doğrulama held-out ağlarda bir kez yapılacak.
- `manetkurtarma15` (kanal katmanı kancaları: plan alanları distrust, node_rate) kb kapalıyken 14 ile birebir aynı sonucu verdi (611'de 4 koşu).

## 27.12: kb kısa test (611, 12 vaka)

- kb v1, gözcü sayım kuralının yerine geçiyordu. Sinkhole'da saldırganı akladı: sabitte teslim 61'den 42'ye, hareketlide 79'dan 59'a düştü.
  Neden: düğüm bütün trafiğini sinkhole komşusuna veriyor, elinde kanıt olan tek komşu o. Kayıp "her yerde" görünüyor, kb de bunu kanal tıkanması saydı.
- kb v2 (`manetkurtarma16`): "her yerde kayıp" için en az 2 komşudan kanıt gerekiyor. Sayım kuralı yerinde kalıyor. kb yalnız şüpheli ekleyebiliyor (distrust)
  ya da kanal birden çok komşuda tıkalı görünürken bir komşuyu aklayabiliyor (trust).
  611'de rl@3+T ile: bh +5, tm +9 (sabit), sh ±2, jm ±1. fx@1+T ile: bh +4, sh -17 (hareketli), jm -13 (sabit). Tek ağın sonucu.
  Uzun test: 611-616, `~/yayin/kb_dev.jsonl`.
- `egit_rl.py`: yeni seçenekler `--kind fx`, `--genis` (sinkhole/tamper/flood/jam/onoff sahneleri; doğrulama hepsini dolaşıyor) ve `--kb`.

## 27.12 01:55: kb uzun test (611-616, 288 koşu, 0 hata) ve Kural 6 kararı

- Kural 6'daki kb kuralı (`karar_kb.py`): fx@1+T+kb ile fx@1+T karşılaştırıldı. Saldırılı ortalamada -4,8 [-9,8; -1,2] puan. Sinkhole'da -19 (hareketli) ve -13 (sabit), jam'de -3 ile -6 puan;
  yalnız hareketli flood'da +3,7. Kural (a) ve (b) koşullarında kaldı. **Aday kurt:fx@1+T; kb teste girmiyor.**
- kb gecikmeyi düşürüyor (hareketli saldırılı ortalama -10 ms), ama teslim kaybı daha büyük. rl@3 ile de saldırılı teslim -4 puan.
  Olası neden: güvensizlik listesi ve "kanal tıkalı" kararı sinkhole ve jam'de yeterince isabetli değil. Bu sonuçla kb'nin yeniden ayarı yapılmadı.
- Aynı 12 vakada kb'siz fx@1+T, rl@3+T'ye göre: saldırılı sabit +2,1 [-1,2; 5,2], saldırılı hareketli +3,6 [2,4; 5,7] puan.
- Veri: `results/kb_dev_20261227/`. Held-out test başladı: 801-818, 4 politika, 16 vaka, `~/yayin/kural6_801.jsonl`.

## 27.12 05:40: Kural 6 held-out sonucu (801-818, 1152 koşu, 0 hata, macOS)

`karar_k6.py` (sonuçtan önce commit edildi). Aday kurt:fx@1+T, referans kurt:rl@3+T; T = s3+l20+d1000+u1+y4.

| Kural | Sonuç | |
|---|---|---|
| K1 teslim (14 saldırılı vaka) | +1,28 [0,07; 2,54] | geçti |
| K2 gecikme | saldırısız p95: sabit 23,1 ms, hareketli **56,9 ms** (>50); saldırılı p95 farkı -8,9 [-20,4; +3,1] | **kaldı** |
| K3 bant/yük | kanal kullanımı 0,98×, havadaki trafik 0,96×, ek gönderim 0,91× | geçti |
| K4 güvenilirlik | yanlış alarm +0,12 puan, en kötü akış +1,3 puan, kesinti -0,02 s | geçti |
| K5 saldırısız zarar | +0,10 [-0,62; 0,84] | geçti |
| K6 katkı | aday - fz: **-0,56 [-1,59; 0,37]**; aday - ai@1: +1,68 [0,44; 2,96] | **kaldı** |

**Karar (kurala göre): kurt:rl@3+T ana aday olarak kalır.** fx@1 ekibe ana algoritma olarak önerilmez.

- K2: hareketli saldırısız p95 değeri dört yöntemin hiçbirinde 50 ms'nin altında değil (fz 55, fx 57, rl@3 59, ai 63). Bu ağlarda 50 ms hedefini referans da tutturamıyor.
- K6: fx'in, yalnız bulanık olan fz'ye karşı teslimde üstünlüğü yok. Bu yüzden "RL katkısı" iddiası yazılmaz.
- Ek bulgu (kuralın parçası değil): **fz - rl@3 = +1,85 [0,69; 3,09]**, ai@1 - rl@3 = -0,39 [-1,37; 0,57].
  Bu ağlarda ve kurtarma yığınıyla yalnız bulanık politika ekibin adayından iyi. fx bölünmesi: sabit +2,0 [0,2; 3,9], hareketli +0,5 [-1,3; 2,4] (rl@3'e göre).
- fx'in diğer ölçütlerde rl@3'e göre farkı: gecikme ve kuyruk daha düşük (saldırılı sabit p95 143 / 162 ms), havadaki trafik %3-4 daha az,
  rota değişimi 2,5 yerine 0,4/s, saldırganı daha çok işaretliyor (%13 / %5). Bunlar destekleyici bulgular, karar ölçütü değil.
- Flood ve jam altında bütün yöntemler zayıf: hareketli teslim %50-55, p95 yaklaşık 1 s. Açık sorun sürüyor.
- Veri: `results/kural6_801_20261227/` (`karar.txt`, `ozet.txt`).

## 27.12: fr, bulanığa bağlı artık RL (Barış, macOS)

Gerekçe (801-818 analizi, bkz. test raporu): RL'li yöntemler bulanıktan ayrıldıkça kaybediyor. fx'in bulanıkla uyuşması %65'in altındayken −1,3 puan, %75'in üstündeyken fark yok.
fz ile fx arasında kusursuz bir anahtarla bile en çok +1,9 puan kazanılabiliyor. Karar mekanizmasının kurtarabileceği en büyük kayıp sinkhole'da.
- `fr` (policies.py): puan = fz tabanı (aynı aday havuzu, uygunluk × (1 − risk) / 0,05) + öğrenilen artık. Artık, fx yapısında bir bulanık ağ.
  Birinci aşamada 5 girdi ve 32 kural var; yeni girdi "fazla iyi ilan" (diğer adayların medyan ilanı − bu adayın ilanı). Sinkhole her hedefe tek atlamalık yol ilan ettiği için bunu yakalamalı.
  Sonuç katsayıları sıfırdan başlıyor, yani eğitimden önce fr = fz. Eğitimde artığın karesine ceza var (`train.py --res-l2`, varsayılan 0,05).
- Kimlik kontrolü (611, 6 vaka): eğitilmemiş fr, kararların %98-100'ünde fz ile aynı. Saldırı süresindeki teslim farkı −1,5 ile +0,7 puan;
  farkın kaynağı yedek sırası (fr yedekleri de önce ilerleyen komşulardan seçiyor) ve simülasyonun küçük değişikliklere duyarlılığı.
- `egit_rl.py`: başlangıç modeli verilmediğinde sonsuz özyineleme hatası vardı (`P.init_params` kendi yerine geçen fonksiyonu çağırıyordu), düzeltildi.
- Eğitim: `egit_rl.py --kind fr --genis` (kurtarma açık, 8 saldırı türü), tohumlar 1-3, en çok 240 iterasyon. Ardından 611-616'da 14 vakalık değerlendirme.
