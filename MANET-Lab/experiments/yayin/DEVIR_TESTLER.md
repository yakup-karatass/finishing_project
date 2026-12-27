# Devir: gecikme düzeltmesinin uzun testleri

Bu dosya, 26 Aralık 2026'da başlayan gecikme çalışmasını devralacak ekip arkadaşları için yazıldı.
Kısa testler yapıldı; aşağıdaki uzun testler henüz koşulmadı. Her testin nasıl kurulup çalıştırılacağı,
neyle karşılaştırılacağı ve hangi sonucun "geçti" sayılacağı burada.

Ayrıntılı geçmiş: `DURUM.md` (en alttaki bölümler). Başarı kuralları: `BASARI_KURALI.md`.

## 1. Durum özeti

**Ana algoritma (şu an):** `kurt:rl@3+s3+l20+d1000`
- Fuzzy-MAPPO (27 kurallı ANFIS aktör) yönlendirme kararı,
- pasif onaylı kayıp kurtarma (`manet-recovery.h`),
- savunma: gözcü + sahte duyuru filtresi (`s3`), düğüm başı en çok 20 ek gönderim/s (`l20`),
- 1000 ms'den eski pakete kurtarma yapılmaz (`d1000`).

**Hedef (proje sahibinin kararı):** saldırı yokken, sabit ve hareketli ağda, kurtarılan paketler dahil
**p95 gecikme <= 50 ms**. Bunun için teslimden en çok 3-5 puan feragat edilebilir.
Saldırı altında gecikme saldırı türüne göre tolere edilir; sonraki iş flood ve jam altında teslimi artırmak.

**Gecikmenin kök nedeni (bulundu):** MAC kuyruğunda head-of-line tıkanması.
Ağ 802.11g, 6 Mbps sabit hız, tek DCF kuyruğu, çerçeve başına 7 MAC denemesi. Komşu menzilden çıkınca
kuyrukta ona giden her çerçeve sırayla 7 deneme yapıp düşüyor; arkadaki paketler de bekliyor.
Ölçüm (611 hareketli, saldırısız): kurtarılan %12.3 paketin ort. gecikmesi 231 ms, diğerleri 17.9 ms.

**Yeni seçenekler (`manetkurtarma13` ikilisi):**
- `u1`: bir komşuya MAC deneme sınırı dolunca, kuyrukta aynı komşuya bekleyen çerçeveler kuyruktan alınır
  ve kurtarma katmanına verilir (başka komşudan hemen gönderilir).
- `y<N>`: MAC deneme sınırı N (varsayılan 7). Bağlantı kopması daha erken fark edilir.

**Kısa test sonuçları (tek ağ 611, hareketli, saldırısız, tek koşu):**

| Politika | Teslim | Ort. | p95 | 50 ms içinde |
|---|---|---|---|---|
| `kurt:rl@3+s3+l20+d1000` | 97.3 | 44.3 | 215 | 82.7 |
| `+u1` | 99.6 | 19.7 | 80 | 87.9 |
| `+u1+y3` | 95.7 | 12.1 | 40 | 93.2 |
| `+u1+y2` | 92.2 | 10.3 | 30 | 91.0 |
| `+u1+k2` | 98.6 | 28.0 | 120 | 80.0 |

Geliştirme taraması (gec12, 611-616, 6 vaka) ve flood/jam kısa testi sonuçları: bölüm 7.

## 2. Ortam kurulumu (bir kez)

Deneyler WSL Ubuntu 24.04 içinde koşar. Python 3.12, ns-3.47.

1. ns-3.47'yi `~/tools/ns-3.47` altına kur (resmi kaynaktan, `./ns3 configure` varsayılan profil).
2. Bu deneylerin kullandığı ns-3 kaynaklarının birebir kopyası `experiments/yayin/ns3_manetlab/` içindedir
   (`simulators/ns3/cpp` ile aynı değil: ek ortam ayarları ve 64 MB IPC tamponu var). Kopyala ve derle:
   ```bash
   mkdir -p ~/tools/ns-3.47/scratch/manetlab
   cp REPO/MANET-Lab/experiments/yayin/ns3_manetlab/* ~/tools/ns-3.47/scratch/manetlab/
   cd ~/tools/ns-3.47 && ./ns3 configure && ./ns3 build
   ```
   `cmake-cache/compile_commands.json` içinde `scratch/manetlab/manet-ipc.cc` girdisi olmalı; kurtarma ikilisi bunu kullanır.
3. Python ortamı: `python3 -m venv ~/manet-venv && source ~/manet-venv/bin/activate && pip install -r REPO/MANET-Lab/requirements.txt`
   ve CPU torch (`pip install torch --index-url https://download.pytorch.org/whl/cpu`). Kullanılan sürümler: numpy 2.5.5, pydantic 2.14.4, torch 2.15.0+cpu.
4. Eğitilmiş modeller repoda: `results/stabilite_20261217/models/` (`rl_3` = Fuzzy-MAPPO, `ai_1` = GRU).
   ```bash
   mkdir -p ~/yayin/hepsi && ln -s REPO/MANET-Lab/results/stabilite_20261217/models/* ~/yayin/hepsi/
   ```
5. Kurtarmalı simülatörü derle (5-10 dk):
   ```bash
   cd REPO/MANET-Lab/experiments/yayin
   KURT_SALDIRI=1 KURT_DIR=$HOME/tools/manetkurtarma13 bash build_kurtarma.sh
   ```
   Sonda `~/tools/manetkurtarma13/ns3.47-manet-ipc-default` listelenmeli.
6. `kos.sh`, işi `systemd-run --user --scope` ile bellek sınırlı koşar; WSL'de systemd açık olmalı (`/etc/wsl.conf`: `[boot] systemd=true`).

**Doğrulama (2 dk):** tek koşu, sonuç `pdr` yaklaşık 99.6, `delay` yaklaşık 19.7 olmalı (bölüm 1 tablosu):
```bash
cd REPO/MANET-Lab
BUILD=manetkurtarma13 FIRST=611 N=1 WORKERS=1 MEM=2600 OUT=~/yayin/dogrula.jsonl \
  POL=kurt:rl@3+s3+l20+d1000+u1 CASES=hareketli3_yok bash experiments/yayin/dev_gec2.sh
```

## 3. Politika adı dilbilgisi

`kurt:` = kurtarmalı. `rl@3` = Fuzzy-MAPPO modeli `rl_3`, `ai@1` = GRU `ai_1`, `fz` = yalnız bulanık.
Ekler `+` ile: `s3` savunma, `l20` hız sınırı, `d1000` kurtarma süre sınırı (ms), `u1` kuyruk boşaltma,
`y3` MAC deneme sınırı, `r5` kurtarma deneme sayısı (varsayılan 3), `b6` bütçe (varsayılan 4),
`k2` bekleme = ort. + 2 sapma (varsayılan 4). Tam liste: `tavan.py` içindeki `for o in opts` bloğu.

Vakalar: `sabit_*`, `hareketli3_*`; `_yok` saldırısız, `_bh` blackhole, `_gh25` grayhole;
yeni saldırılar `_fl` flood, `_jm` jam, `_sh` sinkhole, `_oo` on-off, `_tm` tamper, `_mx` karışık.

## 4. Kurallar

- **Ayar yalnız geliştirme ağlarında** (601-620; biz 611-616 kullandık). Seçilen değişken
  **held-out ağlarda (701-712) bir kez** ölçülür. Held-out sonucuna bakıp yeniden ayar yapma.
- Teslim ölçüsü: saldırılı vakada `apdr`, `_yok` vakasında `pdr` (`_yok` satırlarında `apdr` 0 yazar).
  `ozet_gecikme.py` bunu kendisi yapar.
- Karşılaştırma eşleşik: aynı vaka + aynı ağ. Fark güven aralığı sıfırı kapsamıyorsa anlamlı.

## 5. Yapılacak uzun testler (sırayla)

Her betik kaldığı yerden devam eder: aynı `OUT` ile yeniden çalıştırınca bitmiş satırları atlar.
Uzun işi bağlı bir `wsl.exe` oturumunda başlat (WSL son oturum kapanınca durur).
Bellek: 8 işçi için `MEM=6800`; OOM olursa işçiyi azalt (7 işçi / 6200 güvenli).

### T1. Geliştirme onayı (gec12 eksik kaldıysa) — yaklaşık 1 saat
Bölüm 7'de gec12 sonucu varsa atla. Yoksa:
```bash
cd REPO/MANET-Lab; B=kurt:rl@3+s3+l20+d1000
BUILD=manetkurtarma13 FIRST=611 N=6 WORKERS=8 MEM=6800 OUT=~/yayin/gec12.jsonl \
  POL=$B,$B+u1,$B+u1+y3,$B+u1+y4,$B+u1+y3+r5+b6 bash experiments/yayin/dev_gec2.sh
python3 experiments/yayin/ozet_gecikme.py kurt:rl@3+s3+l20+d1000 ~/yayin/gec12.jsonl
```
Seçim: saldırısız sabit ve hareketli p95 <= 50 ms olan, teslim kaybı en küçük değişken.
Kayıp 5 puandan büyükse seçme; bölüm 6'daki fikirlere geç.

### T2. Held-out, eski 6 vaka — yaklaşık 1.5 saat (288 koşu)
`ADAY` = `kurt:rl@3+s3+l20+d1000+u1+y4` (gec12 seçimi, bölüm 7). Komutlarda ADAY yerine bunu yaz.
```bash
cd REPO/MANET-Lab/experiments/yayin
BUILD=manetkurtarma13 OUT=~/yayin/olc_u.jsonl \
  POL=ADAY,kurt:rl@3+s3+l20+d1000,kurt:ai@1+s3+l20+d1000+u1+y4,kurt:fz+s3+l20+d1000+u1+y4 bash olc_gec.sh
python3 ozet_gecikme.py ADAY ~/yayin/olc_u.jsonl
```
Geçme koşulu: saldırısız sabit ve hareketli p95 <= 50 ms; teslim kaybı `d1000`'e göre <= 5 puan
(saldırısızda `BASARI_KURALI.md` kural 4: <= 1 puan isteniyordu; yeni hedefte 3-5 puan kabul edildi, raporda açıkça yaz).
GRU ve bulanık satırları kural 1-3 (RL ve bulanık katkısı) için.

### T3. Held-out, 12 yeni saldırı — yaklaşık 1.5 saat (72 koşu, saldırılar ağır)
```bash
cd REPO/MANET-Lab/experiments/yayin
BUILD=manetkurtarma13 OUT=~/yayin/olc_u_saldiri.jsonl N=6 POL=ADAY,kurt:rl@3+s3+l20+d1000 \
  CASES=sabit_fl,sabit_jm,sabit_mx,sabit_oo,sabit_sh,sabit_tm,hareketli3_fl,hareketli3_jm,hareketli3_mx,hareketli3_oo,hareketli3_sh,hareketli3_tm \
  bash olc_gec.sh
python3 ozet_gecikme.py kurt:rl@3+s3+l20+d1000 ~/yayin/olc_u_saldiri.jsonl
```
Bakılacak: saldırı başına teslim ve gecikme; özellikle flood ve jam.

### T4. Flood ve jam teslimi (sonraki iş)
Mevcut değerler (held-out, `d1000`): hareketli jam teslim %26, hareketli flood %56, sabit jam %55, sabit flood %76.
Önce geliştirme ağlarında (611-616) `_fl`, `_jm` vakalarıyla kısa testler (bölüm 6, fikir 3-5).

## 6. Denenmemiş fikirler

1. `y4`/`y5` ile `u1`: teslim kaybını azaltırken p95'i 50 ms altında tutmak.
2. `y3` ile daha çok kurtarma denemesi (`r5`, `b6`): erken kopma kararlarının kaybını geri almak.
3. Flood: kurtarma kopyalarına ve normal trafiğe komşu başı kuyruk adaleti; flood kaynağını tanıyıp ondan gelen
   çerçeveleri iletmeme (savunma `s` bitlerine yeni bit).
4. Jam: jam bölgesindeki komşuları (ardışık MAC kaybı) yönlendirme sırasında geriye almak (`o` seçeneği buna yakın).
5. Gerçek zamanlı trafik için kısa süre sınırı (`d50`-`d100`), `u1` ile birlikte: geç paket yerine kayıp.

## 7. Son sonuçlar

### gec12: geliştirme, 611-616, eski 6 vaka, 180 koşu, 0 hata (`results/yayin_20261217/gec12.jsonl`)

Ortalamalar (teslim %, gecikme ms):

| Politika | Saldırısız sabit: teslim / ort / p95 | Saldırısız hareketli: teslim / ort / p95 | Saldırılı hareketli: teslim / ort / p95 |
|---|---|---|---|
| `d1000` (eski ana) | 100.0 / 11.5 / 30.8 | 98.5 / 62.2 / 298 | 95.9 / 71.0 / 338 |
| `+u1` | 100.0 / 11.3 / 30.8 | 98.7 / 26.3 / 108 | 97.2 / 29.3 / 131 |
| `+u1+y3` | 99.2 / 10.4 / 25.8 | 96.6 / 12.5 / 41.7 | 91.0 / 18.1 / 79.6 |
| `+u1+y3+r5+b6` | 99.4 / 10.3 / 25.8 | 96.8 / 13.0 / 45.0 | 93.1 / 20.0 / 91.2 |
| **`+u1+y4`** | **99.8 / 10.3 / 25.8** | **97.5 / 13.6 / 49.2** | **94.3 / 19.1 / 85.8** |

Eşleşik fark, `+u1+y4` - `d1000`, 36 koşu: teslim -1.17 [-2.12, -0.33], ort -26.7 ms [-36.1, -17.8],
p95 -136 ms, 50 ms içinde teslim +5.3 [+2.3, +8.4]. Saldırısız hareketli: ort -48.6 ms, p95 -249 ms, teslim -1.03 [-2.66, +0.28].

**Seçim (geliştirme): `kurt:rl@3+s3+l20+d1000+u1+y4`.** Hedef saldırısız p95 <= 50 ms her iki ağda tutuyor
(hareketlide 49.2 ms, sınırda), teslim kaybı 1 puan civarı. `y3` daha hızlı ama 3.2 puan kaybettiriyor.
`+u1` tek başına teslimi korur, gecikmeyi yarıya indirir ama hareketlide p95 108 ms.

**T2/T3 için ADAY = `kurt:rl@3+s3+l20+d1000+u1+y4`.** T1 gerekmez.
T2'de GRU ve bulanık için de `+u1+y4` kullan: `kurt:ai@1+s3+l20+d1000+u1+y4`, `kurt:fz+s3+l20+d1000+u1+y4`.

### gec13: flood ve jam, geliştirme 611-616, 64 koşu, 0 hata (`results/yayin_20261217/gec13.jsonl`)

`+u1+y4` - `d1000` (24 eşleşik koşu): teslim (apdr) -0.21 [-4.27, +3.53] (fark yok), ort. gecikme -166 ms [-203, -126],
p95 -565 ms, 50 ms içinde teslim +18.0 [+11.7, +25.0].

| Vaka | `d1000` apdr / ort / p95 | `+u1+y4` apdr / ort / p95 |
|---|---|---|
| sabit flood | 79.6 / 305 / 1209 | 82.1 / 69 / 393 |
| sabit jam | 85.5 / 138 / 748 | 80.6 / 29 / 157 |
| hareketli flood | 62.2 / 355 / 1386 | 59.2 / 158 / 893 |
| hareketli jam | 54.6 / 229 / 1080 | 59.2 / 108 / 720 |

Sonuç: aday flood/jam altında teslimi bozmuyor, gecikmeyi 2-5 kat düşürüyor. Teslim hâlâ düşük
(hareketli flood/jam %59): T4 işi bu. Sabit jam'de -4.9 puan var; T3'te held-out ile kontrol et.

## 8. Bilinen tuzaklar

- Windows'ta Python ile dosya yazarken `newline=""` kullan; CRLF olan `.sh` dosyası WSL'de çalışmaz (`set: usage` hatası).
- `pkill -f` desenini kendi komut satırını eşleştirmeyecek biçimde yaz (ör. `gec4[.]jsonl`).
- `delay` ortalaması yalnız teslim edilen paketlerin ortalamasıdır; kayıplar görünmez. Her zaman teslimle birlikte oku.
- `y` seçeneği `core/models/network.py` içindeki `mac_retry` alanını kullanır; eski ikililer bu alanı yok sayar.

## 9. Held-out sonuçları (27.12, T2 ve T3 tamamlandı)

`results/yayin_20261217/olc_u.jsonl` (T2) ve `olc_u_saldiri.jsonl` (T3). Ayrıntı: `DURUM.md` "27.12 held-out sonucu".

| Durum | Eski `d1000` teslim / ort / p95 | Yeni `+u1+y4` teslim / ort / p95 |
|---|---|---|
| Saldırısız sabit | 98.2 / 10.1 / 26.7 | 99.9 / 9.0 / 22.1 |
| Saldırısız hareketli | 98.8 / 52.5 / 273 | 96.5 / 15.0 / 57.9 |
| Saldırılı sabit (bh, gh) | 97.2 / 16.4 / 84 | 96.6 / 16.0 / 76 |
| Saldırılı hareketli (bh, gh) | 95.0 / 58.4 / 325 | 91.4 / 18.7 / 90 |
| 12 yeni saldırı (ortalama fark) | | teslim -3.0, ort -80 ms, p95 -332 ms |

Açık işler: tamper ve sinkhole altında 5-9 puan kayıp (geliştirme ağlarında incelenmeli); bulanık-yalnız aynı eklerle
Fuzzy-MAPPO'dan 1.4 puan iyi (kural 2 geçmiyor); hareketli saldırısız p95 58 ms (hedef 50).
