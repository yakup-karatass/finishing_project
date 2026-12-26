# Proje bağlamı (yapay zekâ asistanları ve ekip için)

Bitirme projesi: **Kablosuz ağlarda güvenlik ve dinamik trafik farkındalıklı, bulanık mantık ve pekiştirmeli
öğrenme tabanlı dağıtık yönlendirme ve kaynak tahsisi.** Ekip: Yakup, Tolga, Barış. Yanıtlar Türkçe.

Takvim: rapor 27 Aralık 2026 (pazar), sunum 13-14 Ocak 2027, ikinci dönem ürün.

## Önce bunları oku

1. `MANET-Lab/experiments/yayin/DEVIR_TESTLER.md`: kurulum, yapılacak testler (T2-T4), hazır komutlar, son sonuçlar.
2. `MANET-Lab/experiments/yayin/DURUM.md`: tüm deneylerin tarih sıralı kaydı ve kararların gerekçesi (en alttaki bölümler en yeni).
3. `MANET-Lab/experiments/yayin/BASARI_KURALI.md`: testten önce yazılmış başarı kuralları (1-5).

## Ana algoritma (26.12.2026 itibarıyla)

`kurt:rl@3+s3+l20+d1000+u1+y4` (geliştirme ağlarında seçildi, held-out doğrulaması bekliyor):
- **Fuzzy-MAPPO**: 27 kurallı ANFIS aktör, çok ajanlı PPO ile eğitildi; her düğüm sonraki atlamayı seçer (model `results/stabilite_20261217/models/rl_3`).
- **Kayıp kurtarma** (`experiments/yayin/manet-recovery.h`): düğüm, komşunun paketi ilettiğini dinler; duymazsa ya da bağlantı koparsa başka komşudan yollar. `d1000`: 1000 ms'den eski pakete kurtarma yok.
- **Savunma**: `s3` gözcü + sahte yol duyurusu filtresi, `l20` düğüm başı en çok 20 ek gönderim/s.
- **Gecikme düzeltmesi**: `u1` bağlantı kopunca o komşuya MAC kuyruğunda bekleyen çerçeveler hemen başka yoldan gider; `y4` MAC deneme sınırı 4 (varsayılan 7).

Gecikmenin kök nedeni MAC kuyruğunda head-of-line tıkanmasıydı. Hedef: saldırısız ağda p95 <= 50 ms (sabit ve hareketli), teslimden en çok 3-5 puan feragat.
Geliştirmede (611-616): saldırısız p95 sabit 26 ms, hareketli 49 ms; teslim kaybı 1.2 puan. Flood/jam altında teslim değişmedi, gecikme 166 ms azaldı.

Açık sorunlar: flood ve jam altında teslim düşük (hareketli %59); RL ve bulanık katkısı GRU/bulanık-yalnız karşısında teslimde anlamlı değil (kural 1-3).

## Sıradaki işler

1. T2: held-out (701-712) eski 6 vaka, `DEVIR_TESTLER.md` bölüm 5.
2. T3: held-out (701-706) 12 yeni saldırı.
3. T4: flood ve jam teslimini artırma (önce geliştirme ağlarında kısa testler).
4. 27 Aralık raporu: sonuçları Türkçe PDF rapora işle.

## Çalışma kuralları

- **Ayar yalnız geliştirme ağlarında** (601-620). Seçilen değişken held-out ağlarda (701+) **bir kez** ölçülür; sonuca bakıp yeniden ayar yapılmaz.
- Önce kısa test (1-2 ağ), sonra uzun test. Uzun işler kaldığı yerden devam eder (aynı `OUT` dosyası).
- Teslim ölçüsü: saldırılı vakada `apdr`, saldırısız (`_yok`) vakada `pdr`. `delay` yalnız teslim edilen paketlerin ortalamasıdır; her zaman teslimle birlikte oku. Özet: `experiments/yayin/ozet_gecikme.py`.
- Raporda abartı yok: "makaleyi geçtik" denmez, "benzer koşullarda şu sonucu aldık" denir. Olumsuz sonuçlar da yazılır.
- Raporlarda yapay zekâ aracı adı geçmez; "Hazırlayan:" alanı boş bırakılır.
- Repo herkese açık: kişisel bilgi (öğrenci numarası, e-posta) koyma. `reports/literatur_taramasi_metni.txt` dış araçlara verilmez. İmzalı SDD dosyaları commit edilmez.
- Commit mesajına yapay zekâ ortak yazar satırı eklenmez. Force push yok. Çalışma dalı `rl-olcek-ve-hafif-ai`, ana dal `SRS`.
- Commit öncesi testler: `cd MANET-Lab && python -m pytest -q tests experiments/yayin`.

## Ortam

Deneyler WSL Ubuntu 24.04 içinde, ns-3.47 (`~/tools/ns-3.47`, kaynaklar `experiments/yayin/ns3_manetlab/`), Python venv `~/manet-venv`.
Kurtarmalı simülatör: `KURT_SALDIRI=1 KURT_DIR=$HOME/tools/manetkurtarma13 bash experiments/yayin/build_kurtarma.sh`.
Ayrıntı ve tuzaklar (CRLF, bellek, `pkill` deseni): `DEVIR_TESTLER.md` bölüm 2 ve 8.
