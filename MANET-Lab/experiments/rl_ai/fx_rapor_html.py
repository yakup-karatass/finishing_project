"""Build the 17 Dec 2026 advisor report (HTML, then PDF with headless Chrome) from fx_rapor.py output.

python fx_rapor_html.py DIR   (DIR has veri.json and sekil/)
"""
import json
import subprocess
import sys
from pathlib import Path

D = Path(sys.argv[1]).resolve()
V = json.loads((D / "veri.json").read_text(encoding="utf8"))
B, T, U, E = V["birlesim"], V["tavan"], V["uyelik"], V["egitim"]


def n(x, k=1):
    return f"{x:.{k}f}".replace(".", ",")


def ci(t):
    return f"{'+' if t[0] >= 0 else '−'}{n(abs(t[0]))} [{n(t[1]).replace('-', '−')} / {n(t[2]).replace('-', '−')}]"


def best(k):
    vals = [max(E[f"{k}_{s}"]["val"]) for s in (1, 2, 3) if f"{k}_{s}" in E]
    return vals


rl_best, fx_best = best("rl"), best("fx")
rl_pick = [min(E[f"rl_{s}"]["pick"]) for s in (1, 2, 3) if f"rl_{s}" in E]
fx_pick = [min(E[f"fx_{s}"]["pick"]) for s in (1, 2, 3) if f"fx_{s}" in E]
fx_done = len(fx_best)
Y = B["yontem"]
LAB = {"fz": "Yalnız bulanık mantık (fz)", "rl@3": "Eski Fuzzy-MAPPO (rl)", "af@3": "AF: sabit skor birleştirme",
       "ca@3": "CA: güvene göre politika karışımı", "ov@3": "ÖV: fuzzy önerir, RL itiraz eder"}
CASE = {"sabit_bh": "Sabit · blackhole", "hareketli3_bh": "3 m/s · blackhole", "sabit_gh50": "Sabit · grayhole %50",
        "hareketli3_gh25": "3 m/s · grayhole %25"}
u1 = U.get("1", {}); u2 = U.get("2", {})
trust_lo = " ve ".join(n(U[s]["c1"][0], 2) for s in sorted(U))
dis_lo = " ve ".join(n(U[s]["c1"][3], 2) for s in sorted(U))
bad_lo = " ve ".join(n(U[s]["c1"][2], 2) for s in sorted(U))
gh_low = " ve ".join(n(100 * (1 - 1 / (1 + __import__("math").exp(-(0.70 - U[s]["c1"][0]) / U[s]["slope"][0]))), 0) for s in sorted(U))
stick = " ve ".join(n(U[s]["stick"], 2) for s in sorted(U))

fusion_rows = "".join(
    f"<tr><td>{LAB[p]}</td><td class=r>{n(Y[p]['apdr'])}</td><td class=r>{'–' if p == 'fz' else ci(Y[p]['fark']['fz'])}</td>"
    f"<td class=r>{'–' if p == 'rl@3' else ci(Y[p]['fark']['rl@3'])}</td><td class=r>%{n(Y[p]['agree'], 0)}</td><td class=r>{n(Y[p]['churn'], 2)}</td></tr>"
    for p in Y)
case_rows = "".join(f"<tr><td>{CASE[c]}</td>" + "".join(f"<td class=r>{n(B['kosul'][c][p])}</td>" for p in Y) + "</tr>" for c in B["kosul"])
train_rows = "".join(
    f"<tr><td>{'Eski Fuzzy-MAPPO (rl), Ubuntu' if k == 'rl' else 'Fuzzy-MAPPO v3 (fx), bu çalışma'} · tohum {s}</td>"
    f"<td class=r>{' → '.join(n(x) for x in E[f'{k}_{s}']['val'])}</td><td class=r>{n(max(E[f'{k}_{s}']['val']))}</td>"
    f"<td class=r>{n(min(E[f'{k}_{s}']['pick']))}</td></tr>"
    for k in ("rl", "fx") for s in (1, 2, 3) if f"{k}_{s}" in E)

html = f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Fuzzy-MAPPO v3 Ara Raporu</title>
<style>
@page {{ size: A4; margin: 18mm 17mm 18mm 17mm; }}
body {{ font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; color: #1f2933; font-size: 10pt; line-height: 1.45; }}
h1 {{ font-size: 19pt; margin: 0 0 4pt; line-height: 1.2; }} h2 {{ font-size: 13pt; margin: 18pt 0 6pt; border-bottom: 1.5pt solid #2f6db5; padding-bottom: 2pt; break-after: avoid; }}
h3 {{ font-size: 10.5pt; margin: 11pt 0 4pt; break-after: avoid; }} p {{ margin: 0 0 6pt; }} ul, ol {{ margin: 0 0 6pt; padding-left: 16pt; }} li {{ margin-bottom: 2pt; }}
.meta {{ color: #6b7785; font-size: 9pt; margin-bottom: 10pt; }}
.box {{ background: #f2f6fb; border-left: 3pt solid #2f6db5; padding: 7pt 10pt; margin: 8pt 0; break-inside: avoid; }}
.warn {{ background: #fbf4ec; border-left-color: #d08a2e; }}
.kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 6pt; margin: 8pt 0 4pt; }}
.kpi {{ border: .6pt solid #d5dbe2; border-radius: 3pt; padding: 6pt 7pt; }} .kpi b {{ display: block; font-size: 15pt; color: #2f6db5; }} .kpi span {{ font-size: 8pt; color: #6b7785; }}
table {{ border-collapse: collapse; width: 100%; margin: 5pt 0 8pt; font-size: 8.8pt; break-inside: avoid; }}
th, td {{ border-bottom: .5pt solid #d5dbe2; padding: 3pt 5pt; text-align: left; vertical-align: top; }} th {{ background: #eef2f6; font-weight: 600; }}
td.r, th.r {{ text-align: right; white-space: nowrap; }}
figure {{ margin: 6pt 0 10pt; break-inside: avoid; }} figure img {{ width: 100%; }} figcaption {{ font-size: 8.5pt; color: #6b7785; margin-top: 2pt; }}
.eq {{ font-family: "Menlo", monospace; font-size: 8.6pt; background: #f7f8fa; padding: 6pt 9pt; margin: 5pt 0 8pt; white-space: pre-wrap; break-inside: avoid; }}
.arch {{ display: grid; grid-template-columns: 1fr; gap: 0; margin: 8pt 0; break-inside: avoid; }}
.row {{ display: grid; gap: 6pt; }} .layer {{ border: .8pt solid #b9c3cf; border-radius: 3pt; padding: 5pt 8pt; font-size: 8.8pt; background: #fff; }}
.layer.new {{ border-color: #2f6db5; background: #eef4fc; }} .layer b {{ display: block; font-size: 9pt; }}
.arrow {{ text-align: center; color: #6b7785; font-size: 10pt; line-height: 1.1; margin: 1pt 0; }}
.tag {{ display: inline-block; font-size: 7pt; background: #2f6db5; color: #fff; border-radius: 2pt; padding: 0 3pt; margin-left: 4pt; vertical-align: 1pt; }}
.pb {{ break-before: page; }} .small {{ font-size: 8.5pt; color: #6b7785; }}
</style></head><body>

<h1>Fuzzy-MAPPO v3: bulanık kuralları pekiştirmeli öğrenmeyle eğitilen, hafızasız güvenli MANET yönlendirmesi</h1>
<div class="meta">BM495 · Danışman ara raporu · 17 Aralık 2026<br>
Barış YAMAN · Tolga SEYMEN · Yakup KARATAŞ — Danışman: Öğr. Gör. Dr. Muhammet ÜNAL</div>

<div class="box warn"><b>Bu bir ara rapordur.</b> Mimari, eğitim ve ön denemeler tamamlandı. Yeni yöntemin kesin testi (24 yeni ağ, 1728 simülasyon)
bugün sürüyor ve karar kuralı sonuçlardan önce yazıldı. Bu rapordaki eğitim sayıları test sonucu değildir.</div>

<div class="kpis">
<div class="kpi"><b>%{n(max(fx_best))}</b><span>fx'in en iyi doğrulama teslim oranı (rl: %{n(min(rl_best))}–{n(max(rl_best))})</span></div>
<div class="kpi"><b>%{n(min(fx_pick))}–{n(max(fx_pick))}</b><span>fx'in saldırganı seçme oranı (rl: %{n(min(rl_pick))}–{n(max(rl_pick))})</span></div>
<div class="kpi"><b>{n(Y['ov@3']['churn'], 2)}</b><span>Öneri-itiraz yapısında komşu değişimi/akış/s (rl: {n(Y['rl@3']['churn'], 2)})</span></div>
<div class="kpi"><b>529</b><span>fx parametre sayısı (rl: 423; hafızasız, GRU yok)</span></div>
</div>

<h2>1. Problem: Fuzzy-MAPPO neden yalnız bulanık mantıktan ayırt edilemiyordu?</h2>
<p>17 Aralık stabilite raporunun bağımsız doğrulamasında (24 yeni ağ, 7 saldırı koşulu) mevcut Fuzzy-MAPPO, yalnız bulanık mantığın
yalnızca {n(T['rl'] - T['fz'])} puan önündeydi; %95 güven aralığı [−1,6 / +3,6] sıfırı içeriyordu. Başarı ölçütlerimizden 10 numaralı ölçüt
(“öğrenme, bulanık mantığa anlamlı katkı sağlar”) bu yüzden hâlâ karşılanmıyor. Kodu inceleyince üç neden bulduk:</p>
<ol>
<li><b>Güven bilgisi çok çabuk unutuluyor.</b> Güven motoru yönlü bağ başına 5 s'lik pencere ve 2 s yarı ömür kullanıyor; 3 etkin gözlemin
altında skor “bilinmiyor” (0,5) sayılıyor. Düğüm saldırgandan kaçınca ona trafik gitmiyor, kanıt sönüyor ve saldırgan birkaç saniye sonra
yeniden nötr görünüyor. Eski modelin akış başına saniyede 2,2 kez komşu değiştirmesi bu gidip gelmeyle uyumlu.</li>
<li><b>Kurallar güveni doğrudan görmüyor.</b> 27 kurallı ANFIS yalnız risk, uygunluk ve ilerlemeye bakıyor. Güven, sabit Mamdani risk bloğunda
tek bir sayıya sıkışıyor; paketlerin yarısını düşüren grayhole saldırganı 0,70 güven alıyor ve bu “yüksek risk” sayılmıyor.</li>
<li><b>Kararlılık yok.</b> Önceki seçim yalnız doğrusal bir terim olarak giriyor; puanlar yakınken karar sürekli değişiyor. Karar 1 s
geciktiğinde eski model 9 puan kaybediyor, yalnız bulanık mantık kaybetmiyor.</li>
</ol>
<p>GRU'lu deneme modeli daha iyi sonuç vermişti, ancak bitirme çalışmamızın kapsamı Fuzzy + MAPPO olduğu için onu karşılaştırmadan çıkardık.
Raporun bundan sonrası yalnız bulanık mantık ve MAPPO üzerine kuruludur.</p>

<h2>2. Önerilen mimari: Fuzzy-MAPPO v3 (fx)</h2>
<div class="arch">
<div class="layer"><b>Yerel ölçümler (ns-3, her düğüm yalnız kendi gözlemi)</b>PRR ve ETX, iletim güveni ve kesinliği, kanıt yaşı ve sayısı, bağ kararlılığı, kuyruk, ilan edilen rota ve hedefe ilerleme</div>
<div class="arrow">▼</div>
<div class="row" style="grid-template-columns: 1fr 1fr">
<div class="layer"><b>Mamdani bulanık bloklar (değişmedi)</b>Güvenlik bloğu → risk · Ağ bloğu → uygunluk</div>
<div class="layer new"><b>Klasik komşu hafızası <span class="tag">YENİ</span></b>Kötü kanıt payı (20 s yarı ömür), kanıt miktarı, sönen en yüksek güvensizlik (15 s). Sinir ağı değil; ek mesaj yok.</div>
</div>
<div class="arrow">▼</div>
<div class="layer new"><b>1. aşama: eğitilebilir bulanık risk, 16 TSK kuralı <span class="tag">YENİ</span></b>Girdiler: anlık güven, kesinlik, kötü kanıt payı, en yüksek güvensizlik. Üyelik fonksiyonları ve kural çıktıları MAPPO ile öğrenilir.</div>
<div class="arrow">▼</div>
<div class="layer"><b>2. aşama: bulanık karar, 27 ANFIS kuralı</b>Öğrenilen risk × Mamdani uygunluğu × hedefe ilerleme; kural sonuçları 17 girdinin doğrusal fonksiyonu.
<b style="display:inline">+ öğrenilen kararlılık terimi</b> <span class="tag">YENİ</span> (iyi durumdaki mevcut komşuyu korur)</div>
<div class="arrow">▼</div>
<div class="layer"><b>Sonraki atlama</b>Test: en yüksek puan. Eğitim: puanlardan softmax örneklemesi. Aday kümesi: hedef ve hedeften uzaklaştırmayan komşular.</div>
</div>

<h3>2.1 Klasik komşu hafızası</h3>
<p>Hafıza hedefe değil (düğüm, komşu) çiftine bağlıdır; komşu menzilden çıksa da silinmez. Yalnız taze kanıt (yaşı ≤ 1 s) güncelleme yapar.
Bu sayaçlar güven yönetiminde standart olan azalan ağırlıklı Beta itibarıdır; karar modelini hafızalı yapmaz, gözleme bilgi ekler.</p>
<div class="eq">w = C · min(Δt, 1)                       C: güven motorunun kesinliği, T: anlık güven
g ← g · 2^(−Δt/20) + w · T                 b ← b · 2^(−Δt/20) + w · (1 − T)
kötü kanıt payı = b / (g + b + 2)          kanıt miktarı = (g + b) / (g + b + 2)
güvensizlik     ← max( güvensizlik · 2^(−Δt/15),  C · (1 − T) )</div>
<p>Kanıt yokken kötü kanıt payı 0'dır; dürüst komşuda küçük, paket düşürende büyük kalır. Bu tasarım, Beta önselinin dürüst ama az gözlenmiş
komşuları da şüpheli göstermesini önlemek için seçildi (ilk denemede bu hata birim testinde yakalandı).</p>

<h3>2.2 Birinci aşama: öğrenilen risk</h3>
<div class="eq">μ_yüksek(u) = σ((u − c) / s),  μ_düşük = 1 − μ_yüksek         (c, s öğrenilir; 4 girdi)
16 kural = bütün (düşük/yüksek) birleşimleri;  ateşleme w_k = Π μ,  normalize edilir
risk = Σ_k w̄_k · σ(q_k)                                    (q_k öğrenilir)
Başlangıç (uzman bilgisi): risk 0,9 eğer (güven düşük VE kesinlik yüksek) VEYA kötü kanıt yüksek VEYA güvensizlik yüksek; aksi halde 0,1</div>

<h3>2.3 İkinci aşama: karar</h3>
<div class="eq">Girdiler: a = (risk, uygunluk, ilerleme), her biri için 3 Gauss üyelik fonksiyonu (merkez ve genişlik öğrenilir)
27 kural, normalize ateşleme w̄_j;  her kuralın sonucu: θ_j · [1, x]   (x: komşunun 17 girdisi)
puan = Σ_j w̄_j · θ_j · [1, x]  +  κ · [önceki seçim mi]               (κ öğrenilir, başlangıç 1,0)</div>
<p>Eğitimsiz model saldırganlar hakkında hiçbir şey bilmeden başlar; ikinci aşamanın başlangıcı yalnız hedefe ilerlemeyi tercih eder. Böylece
öğrenmenin etkisi, eğitimsiz sürümle (fx0) karşılaştırılarak ölçülebilir.</p>

<table><tr><th>Grup</th><th>Komşu başına girdi</th><th>Kaynak</th></tr>
<tr><td>Bağlantı</td><td>PRR (iki yönlü), bağ kararlılığı</td><td>HELLO sayımı, sinyal</td></tr>
<tr><td>Yoğunluk</td><td>Komşunun kuyruğu, düğümün kendi kuyruğu</td><td>HELLO, yerel</td></tr>
<tr><td>Güven</td><td>Güven, kesinlik, kanıt tazeliği, gözlem sayısı</td><td>Pasif dinleme (güven motoru)</td></tr>
<tr><td>Bulanık</td><td>Mamdani risk ve uygunluk</td><td>İki Mamdani bloğu</td></tr>
<tr><td>Rota</td><td>Hedefe ilerleme, komşunun ve düğümün hedefe uzaklığı, önceki seçim</td><td>Rota ilanı</td></tr>
<tr><td><b>Hafıza (yeni)</b></td><td>Kötü kanıt payı, kanıt miktarı, en yüksek güvensizlik</td><td>Klasik sayaçlar</td></tr></table>
<p class="small">Toplam 17 girdi. Saldırgan etiketleri ve konumlar karara girmez; etiketler yalnız merkezi eğitimdeki eleştirmen ve karşı-olgusal terimde kullanılır.</p>

<h2 class="pb">3. Eğitim</h2>
<p>Eski modelle adil karşılaştırma için eğitim düzeni değiştirilmedi; tek fark mimaridir.</p>
<table><tr><th>Ayar</th><th>Değer</th></tr>
<tr><td>Yöntem</td><td>MAPPO: paylaşılan aktör, merkezi eleştirmen, takım ödülü (teslim edilen − gönderilen paket), karşı-olgusal saldırgan terimi</td></tr>
<tr><td>Tur ve tohum</td><td>80 tur × 12 ns-3 bölümü; 3 bağımsız eğitim (tohum 1, 2, 3); 20 turda bir doğrulama, en iyisi saklanır</td></tr>
<tr><td>Eğitim senaryoları</td><td>16 veya 25 düğüm, %12–30 saldırgan, blackhole / grayhole (%20–90 düşürme) / saldırısız, 0–5 m/s, 100–400 kbps, 2–5 atlama</td></tr>
<tr><td>Doğrulama</td><td>36 düğüm, 7 saldırgan, 2 akış; eğitimde hiç kullanılmayan yerleşimler (5000+)</td></tr>
<tr><td>Ortam</td><td>ns-3.47, 802.11g, 80 m menzil. fx bu çalışmada macOS'ta, rl Ubuntu'da eğitildi.</td></tr></table>
<figure><img src="sekil/egitim.png"><figcaption>Şekil 1. Eğitim sırasında doğrulama ağlarında teslim oranı ve saldırganı seçme oranı. Turuncu: eski Fuzzy-MAPPO (3 eğitim, Ubuntu).
Mavi: Fuzzy-MAPPO v3 ({fx_done} eğitim tamamlandı). Ortamlar farklı olduğu için bu yalnız bir işarettir; kesin karşılaştırma Bölüm 5'teki testtedir.</figcaption></figure>
<table><tr><th>Model</th><th class=r>Doğrulama teslim (20 → 80. tur)</th><th class=r>En iyi</th><th class=r>En düşük saldırgan seçimi (%)</th></tr>{train_rows}</table>

<h3>3.1 RL bulanık kurallardan ne öğrendi?</h3>
<figure><img src="sekil/uyelik.png"><figcaption>Şekil 2. Birinci aşamanın “yüksek” üyelik fonksiyonları. Kesikli: başlangıç; mavi: öğrenilen ({len(U)} eğitim).
Sol panelde turuncu çizgi, grayhole saldırganının aldığı 0,70 güven değeridir.</figcaption></figure>
<ul>
<li><b>“Güven düşük” sınırı 0,80'den {trust_lo}'ya indi; RL eşiği gevşetti.</b> 0,73–0,80 arası güven artık düşük sayılmıyor; bu büyük olasılıkla
yoğun trafikte ve harekette güveni geçici düşen dürüst komşulara verilen yanlış alarmı azaltır. Grayhole saldırganının 0,70 güveni hâlâ sınırın
altında (“düşük” üyeliği %{gh_low}), ama başlangıçtakinden (%84) zayıf. Grayhole'u yakalayan şey bu eşik değil, aşağıdaki iki hafıza girdisidir.</li>
<li><b>“Güvensizlik yüksek” eşiği 0,15'ten {dis_lo}'ya indi; RL bu girdiyi hassaslaştırdı.</b> Tek bir güçlü kötü gözlem riski yükseltiyor ve 15 s boyunca hatırlanıyor.</li>
<li><b>“Kötü kanıt yüksek” eşiği 0,20'den {bad_lo}'ya çıktı;</b> uzun dönem kanıt biraz daha temkinli kullanılıyor.</li>
<li><b>Kararlılık gücü κ 1,00'den {stick}'e indi;</b> RL komşuyu koruma eğilimini biraz azalttı.</li>
</ul>
<p>Özetle RL, anlık güvene daha az, sönen güvensizlik hafızasına daha çok güvenmeyi öğrendi; bu da Bölüm 1'deki “güven çabuk unutuluyor”
tespitiyle uyumludur. Bu ayarlar sayılarla okunabildiği için kararlar kurallarla açıklanabilir kalıyor; bulanık mantık RL'in dışında bir ön işlem değil, öğrenilen modelin kendisidir.</p>

<h2>4. Ön deneme: eğitimsiz birleştirme mimarileri</h2>
<p>Ekipte önerilen iki mimari ve bir fikir, eski rl ağırlıkları <b>hiç değiştirilmeden</b> denendi. Hepsi aynı aday kümesinde fuzzy puanı
F = uygunluk × (1 − risk) ile RL olasılıklarını birleştirir:</p>
<table><tr><th>Kısa ad</th><th>Mimari</th><th>Karar</th></tr>
<tr><td>AF</td><td>Adaptive Fuzzy-MAPPO (bu denemede α sabit)</td><td>S = 0,5·F + 0,5·M, M = RL olasılığı / en büyüğü</td></tr>
<tr><td>CA</td><td>Confidence-Aware Fuzzy-MAPPO</td><td>π = α·π<sub>F</sub> + (1−α)·π<sub>RL</sub>; π<sub>F</sub> = softmax(F/0,1); α = C<sub>F</sub>/(C<sub>F</sub>+C<sub>M</sub>);
C<sub>F</sub> = ort(kesinlik × tazelik), C<sub>M</sub> = 1 − H(π<sub>RL</sub>)/log|A|</td></tr>
<tr><td>ÖV</td><td>Öneri ve itiraz (ekip fikri)</td><td>Fuzzy en iyi adayı önerir; RL yalnız kendi seçiminin olasılığı en az 0,2 fazlaysa itiraz eder</td></tr></table>

<h3>4.1 Birleştirmenin kazanç tavanı</h3>
<p>17 Aralık doğrulama verisinde ({T['n']} eşleşmiş koşu) fz ile rl'i birleştiren bir yöntem en fazla ne kazanabilir?</p>
<table><tr><th>Durum</th><th class=r>Saldırı altında teslim (%)</th></tr>
<tr><td>Yalnız bulanık mantık</td><td class=r>{n(T['fz'])}</td></tr><tr><td>Eski Fuzzy-MAPPO</td><td class=r>{n(T['rl'])}</td></tr>
<tr><td>Her koşul türünde daha iyi olanı kusursuz seçen birleştirme</td><td class=r><b>{n(T['kosul'])}</b> (+{n(T['kosul'] - T['rl'])} puan)</td></tr>
<tr><td>Her koşuda sonradan daha iyi olanı seçen birleştirme (gerçekte mümkün değil)</td><td class=r>{n(T['kosu'])}</td></tr></table>
<p>Fuzzy ve RL aynı bilgiyi gördüğü için birleştirme yeni bilgi eklemiyor; gerçekçi tavan yaklaşık +{n(T['kosul'] - T['rl'])} puandır. Saldırı türü düğüm tarafından
görülemediği için gerçek kazanç bundan da azdır.</p>

<h3>4.2 Sonuçlar</h3>
<p>Daha önce hiç kullanılmamış {B['yerlesim']} yerleşim (601–606), 50 düğüm, 10 saldırgan, 4 saldırı koşulu; {B['hucre']} yerleşim × koşul hücresi.
Farklar yerleşim kümeli bootstrap ile %95 güven aralığıyla verilir. Küçük bir ön denemedir; yöntem seçimi için kullanılmaz.</p>
<figure><img src="sekil/birlesim.png"><figcaption>Şekil 3. Saldırı altında teslim oranı ve komşu değiştirme sıklığı (düşük daha kararlı).</figcaption></figure>
<table><tr><th>Yöntem</th><th class=r>Teslim (%)</th><th class=r>fz'ye göre</th><th class=r>rl'e göre</th><th class=r>Fuzzy ile aynı karar</th><th class=r>Değişim/akış/s</th></tr>{fusion_rows}</table>
<table><tr><th>Koşul</th><th class=r>fz</th><th class=r>rl</th><th class=r>AF</th><th class=r>CA</th><th class=r>ÖV</th></tr>{case_rows}</table>
<div class="box"><b>Sonuç.</b> Eğitimsiz birleştirme teslim oranını artırmadı; hiçbir fark anlamlı değil. Bu, 4.1'deki düşük tavanla uyumlu.
Öneri-itiraz yapısı ise ağı belirgin şekilde kararlı yaptı: komşu değişimi eski modele göre yaklaşık {n(Y['rl@3']['churn'] / max(Y['ov@3']['churn'], 1e-9), 0)} kat az.
Bu, “RL kararsız ve geç kalıyor” sorununa cevap veriyor; eğitimle birleştirilmesi sonraki adımlarımızdan biridir.
CA'nın entropi tabanlı güveni, eğitilmiş politikalar zaten kesinleştiği için çoğu kararda ağırlığı fuzzy'ye bıraktı.</div>

<h2>5. Kesin test: düzen ve önceden yazılmış karar kuralı</h2>
<p>Test bugün sürüyor (tahmini bitiş 16:00). Kural, hiçbir fx test sonucu görülmeden <code>PLAN.md</code> dosyasına “Değişiklik 5” olarak yazıldı.</p>
<table><tr><th>Öğe</th><th>Değer</th></tr>
<tr><td>Ağlar</td><td>24 yeni yerleşim (501–524); eğitim, ayar ve önceki testlerde kullanılmadı</td></tr>
<tr><td>Ağ</td><td>50 düğüm, 10 saldırgan (%20), 3 akış, 4–8 atlama; 40 s simülasyon, saldırı 18–34. saniyeler</td></tr>
<tr><td>Saldırı koşulları (7)</td><td>Sabit blackhole; sabit grayhole %50 ve %25; 1, 3 ve 5 m/s blackhole; 3 m/s grayhole %25</td></tr>
<tr><td>Saldırısız koşullar (2)</td><td>Sabit ve 3 m/s; yöntemin ağı bozmadığını gösterir</td></tr>
<tr><td>Yöntemler</td><td>fz; rl (3 eğitim, Ubuntu ağırlıkları); fx (3 eğitim); fx0 (eğitimsiz fx). Hepsi aynı makinede, aynı ağ, saldırgan ve tohumla</td></tr>
<tr><td>Toplam</td><td>24 × 9 × 8 = 1728 ns-3 simülasyonu</td></tr></table>
<ol>
<li><b>Ön koşul:</b> saldırısız ağda fx'in teslim kaybı fz'ye göre en çok 1 puan.</li>
<li>Her öğrenen yöntem bu testte <b>en kötü eğitimiyle</b> temsil edilir.</li>
<li><b>Ana ölçüt:</b> fx − fz eşleşmiş farkının %95 güven aralığının alt sınırı &gt; 0 (öğrenme bulanık mantığa katkı sağlar; başarı ölçütü 10).</li>
<li>fx − rl alt sınırı &gt; −1 ise fx ana yöntem olur; değilse rl kalır.</li>
<li>Destek: fx − fx0 (öğrenmenin etkisi), koşul bazında farklar, komşu değişimi, saldırgandan kaçış süresi.</li>
<li>Sonuç beklenenin tersi çıksa da kural değişmez.</li></ol>

<h2>6. Sınırlar</h2>
<ul>
<li>Bu çalışmadaki simülasyonlar macOS'ta derlenen ns-3.47 ile yapıldı. Sayılar Ubuntu raporuyla bire bir aynı değildir; ancak bütün yöntemler
aynı makinede yeniden koşulduğu için karşılaştırma adildir. Eski modelin eğitim eğrileri Ubuntu'dan geldiği için Şekil 1 yalnız bir işarettir.</li>
<li>Saldırganlar yalnız paket düşürür; sahte rota ilan eden saldırılar (sinkhole) ns-3'te henüz yoktur.</li>
<li>fx için uzun rota (~10 atlama), geç karar ve ölçek (100–200 düğüm) testleri henüz koşulmadı.</li>
<li>Birleştirme denemesi küçüktür ({B['yerlesim']} yerleşim); yalnız yön göstermek içindir.</li>
<li>Klasik hafızanın yarı ömürleri (20 s, 15 s) ilk tasarım değerleridir; duyarlılık analizi yapılmadı.</li>
</ul>

<h2>7. Sonraki adımlar</h2>
<table><tr><th>Ne zaman</th><th>İş</th></tr>
<tr><td>Bugün ~16:15</td><td>Kesin testin sonucu ve karar kuralının uygulanması</td></tr>
<tr><td>Kural geçerse</td><td>Uzun rota, 100–200 düğüm ve geç karar testleri; saldırgandan kaçış süresi analizi</td></tr>
<tr><td>Ardından</td><td><b>fx + fuzzy önerisi:</b> öneri-itiraz yapısını eğitime katmak; RL'in ne sıklıkla itiraz ettiğini ve itirazın ne kazandırdığını raporlamak</td></tr>
<tr><td>Ardından</td><td>Bulanık katkı testi: fx'in bulanık katmanı yerine aynı parametre sayısında küçük bir sinir ağı (özgünlük iddiası için)</td></tr>
<tr><td>Paralel</td><td>Yayınlarla aynı koşullarda karşılaştırma: 1000×1000 m alan, bütün koşu boyunca teslim, AODV ile</td></tr></table>

<h2>Ek. Dosyalar</h2>
<p class="small">Kod: <code>MANET-Lab/experiments/rl_ai/policies.py</code> (fx, NeighborMemory, AF/CA/ÖV), <code>train.py</code>, <code>fx_test.py</code>,
<code>hizli_birlesim.py</code>, <code>fx_rapor.py</code>; testler: <code>tests/test_rl_ai_policies.py</code> (numpy–torch eşitliği ve hafıza testi).
Karar kuralı: <code>experiments/rl_ai/PLAN.md</code>, Değişiklik 5. Dal: <code>fuzzy-mappo-v3</code>.</p>
</body></html>"""

(D / "Fuzzy_MAPPO_v3_Ara_Rapor.html").write_text(html, encoding="utf8")
chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
pdf = D / "Fuzzy_MAPPO_v3_Ara_Rapor_17_Aralik.pdf"
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                (D / "Fuzzy_MAPPO_v3_Ara_Rapor.html").as_uri()], check=True, capture_output=True)
print(pdf)
