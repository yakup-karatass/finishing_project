"""MANET deneyleri için Türkçe rapor.

python rapor.py --analiz DIR --out RAPOR.pdf [--yorum yorum.json]

yorum.json bir nesnedir. Her değer, bölümün sonuna eklenecek kısa bir
düz metin paragrafıdır. Bölüm kimlikleri:
sonuc, sistem, dugum, gru, test, stabilite, hareket, tespit, gecikme, uzun,
olcek, sinirlar. Örnek: {"sonuc": "Bu çalışma bir ön denemedir."}
"""
import argparse
from base64 import b64encode
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from .stability import METHODS, NAMES, policy_name
else:
    from stability import METHODS, NAMES, policy_name


SUITES = dict(stab="Stabilite", gecikme="Yapay gecikme", uzun="Uzun rota", olcek="Ölçek")
DASH = "–"
BROWSERS = [Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
            Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
            Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe")]

CSS = """
@page { size: A4; margin: 0 }
* { box-sizing: border-box }
body { margin: 0; background: #e7edef; color: #19314a; font: 11pt/1.43 "Segoe UI", sans-serif;
       font-variant-numeric: tabular-nums; print-color-adjust: exact }
article { background: white; width: 210mm; min-height: 296mm; padding: 12mm 16mm 10mm;
          margin: 6mm auto; display: flex; flex-direction: column; break-after: page }
article:last-child { break-after: auto }
@media print { body { background: white } article { margin: 0 } }
header, footer { display: flex; justify-content: space-between; color: #47647a; font-size: 9pt }
header { border-top: 3px solid #087770; padding-top: 2.5mm; margin-bottom: 6mm;
         letter-spacing: .8pt; font-weight: 600 }
footer { border-top: 1px solid #abc2ca; padding-top: 2mm; margin-top: auto }
main { padding-bottom: 4mm; display: flow-root }
h1,h2,h3 { line-height: 1.18; break-after: avoid; margin: 0 0 3mm }
h1 { font-size: 26pt; max-width: 160mm }
h2 { font-size: 19pt; margin-top: 6mm }
h2:first-child { margin-top: 0 }
h3 { color: #096e6b; font-size: 13pt; margin: 5mm 0 2mm }
p { margin: 2mm 0 3mm; orphans: 3; widows: 3 }
small, figcaption, .note { font-size: 9.6pt; color: #425e70 }
strong { color: #086c69 }
.winner { font-weight: 600; color: #086c69; font-size: 16pt }
.stats { display: flex; margin: 4mm 0; background: #eaf5f3; padding: 4mm }
.stats div { flex: 1 }
.stats b { display: block; font-size: 17pt; color: #076c67 }
aside { background: #fff6e4; padding: 3mm 4mm; border-left: 1mm solid #cc862a; margin: 4mm 0 }
.review { border-left: 1mm solid #09807a; padding-left: 3mm; overflow-wrap: anywhere }
table { border-collapse: collapse; width: 100%; margin: 3mm 0; font-size: 9.5pt; line-height: 1.3 }
th,td { padding: 2mm 1.7mm; text-align: right; border-bottom: .2mm solid #d4dfe4 }
th { background: #203f59; color: white; font-weight: 600 }
tr:nth-child(even) { background: #eff5f7 }
td:first-child, th:first-child, .text td, .text th { text-align: left }
td:first-child { font-weight: 600 }
.text td:first-child { width: 29% }
.conditions td:first-child { width: 16% }
.conditions td:nth-child(3) { width: 50% }
.matrix td:first-child { width: 25% }
.compact td, .compact th { padding: 1.5mm 1mm; font-size: 9pt }
tr, figure, aside, .review { break-inside: avoid }
svg { display: block; width: 100%; margin: 4mm 0 }
figure { margin: 3mm 0; text-align: center }
img { display: block; margin: auto; width: 100%; object-fit: contain }
figcaption { margin: 2mm 0; text-align: left }
"""

# Leave the running header and footer at their original size if a review
# paragraph or a wrapped table makes a page taller than the print area.
FIT_PAGES = """<script>
window.addEventListener('load', () => {
  for (const page of document.querySelectorAll('article')) {
    const main = page.querySelector('main');
    const height = main.getBoundingClientRect().height;
    const overflow = page.offsetHeight - parseFloat(getComputedStyle(page).minHeight);
    if (overflow > 1) main.style.zoom = (height - overflow - 4) / height;
  }
});
</script>"""

FLOW = """<svg viewBox="0 0 680 82" role="img" aria-label="Sonraki atlamanın seçimi">
<defs><marker id="ok" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6"
orient="auto"><path d="M0 0L8 4L0 8Z" fill="#087770"/></marker></defs>
<g fill="#e4f1ef"><rect y="4" width="131" height="74" rx="6"/>
<rect x="162" y="4" width="182" height="74" rx="6"/>
<rect x="375" y="4" width="158" height="74" rx="6"/>
<rect x="564" y="4" width="116" height="74" rx="6" fill="#086c69"/></g>
<g stroke="#087770" stroke-width="2" marker-end="url(#ok)">
<path d="M134 41H158"/><path d="M347 41H371"/><path d="M536 41H560"/></g>
<g text-anchor="middle" font-size="15" font-weight="600" fill="#19314a">
<text x="65" y="36">Düğüm<tspan x="65" dy="20">ölçümleri</tspan></text>
<text x="253" y="36">Bulanık güvenlik<tspan x="253" dy="20">ve ağ blokları</tspan></text>
<text x="454" y="36">RL veya hafızalı<tspan x="454" dy="20">RL aktörü</tspan></text>
<text x="622" y="36" fill="white">Sonraki<tspan x="622" dy="20">atlama</tspan></text>
</g></svg>"""


def num(x, digits=2):
    if isinstance(x, dict):
        x = x["value"]
    if x is None:
        return DASH
    if 0 < abs(x) < 10 ** -digits:
        return f"{x:.2g}".replace(".", ",")
    return f"{x:.{digits}f}".replace(".", ",")


def share(x):
    return DASH if x is None else "%" + num(100 * x["value"])


def interval(x):
    return f'[{num(x["low"])} / {num(x["high"])}]' if x else DASH


def includes_zero(x):
    return x["low"] <= 0 <= x["high"]


def table(headers, rows, style=""):
    def cells(tag, values):
        return "<tr>" + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values) + "</tr>"

    body = "".join(cells("td", row) for row in rows)
    if not body:
        return ""
    return (f'<table class="{style}"><thead>{cells("th", headers)}</thead>'
            f"<tbody>{body}</tbody></table>")


def figure(folder, stem, caption, height):
    for ext, mime in (("png", "png"), ("svg", "svg+xml")):
        path = folder / f"{stem}.{ext}"
        if path.is_file():
            data = b64encode(path.read_bytes()).decode("ascii")
            return (f'<figure><img src="data:image/{mime};base64,{data}" alt="{escape(caption)}" '
                    f'style="max-height:{height}mm"><figcaption>{escape(caption)}</figcaption></figure>')
    return ""


def condition(case):
    mode, _, kind = case.partition("_")
    if mode.startswith("gecikme"):
        return mode.removeprefix("gecikme") + " s"
    speed = re.fullmatch(r"hareketli(\d+)", mode)
    motion = speed[1] + " m/s" if speed else {"sabit": "Sabit", "uzun": "Köşegen"}.get(mode, mode)
    attack = {"bh": "kara delik", "yok": "saldırısız"}.get(kind, kind.replace("gh", "gri delik %"))
    return f"{motion} · {attack}"


def conclusion(d):
    a = d["worst"]
    chosen, ranking, gap = a["choice"], a["ranking"], a["gap"]
    out = ('<h1>Hareketli ağlarda güvenli yönlendirme</h1><p>Hazırlayan:</p><h2>Sonuç</h2>')
    if chosen:
        winner = a["candidates"][chosen]
        out += f'<div class="winner">Seçilen yöntem: {NAMES[chosen]}</div>'
        stats = [("Saldırıda teslim", "%" + num(winner["score"])),
                 ("Saldırısız kayıp", num(winner["loss"]) + " puan"),
                 ("Yerleşim sayısı", winner["score"]["topologies"])]
        out += '<div class="stats">' + "".join(f"<div><small>{label}</small><b>{v}</b></div>"
                                              for label, v in stats) + "</div>"
        if len(ranking) == 1:
            out += "<p>Yalnız bu aday için ön koşul doğrulandı. Yöntemler arasında fark gösterilemedi.</p>"
        elif gap:
            first, second = map(NAMES.get, ranking[:2])
            out += (f"<p>Ön koşulu geçen ilk iki adayın ({first} ve {second}) eşleşmiş APDR farkı "
                    f"{num(gap)} puan. Güven aralığı {interval(gap)} puan. ")
            if includes_zero(gap):
                out += "Aralık sıfırı içeriyor. Fark gösterilemedi. Bu yüzden daha basit yöntem seçildi.</p>"
            else:
                out += "Aralık sıfırı dışlıyor. Bu yüzden en yüksek puanı alan yöntem seçildi.</p>"
        if winner["score"]["topologies"] == 1:
            out += ("<aside>Bu bir ön denemedir. Tek yerleşimde güven aralığı bir noktaya iner. "
                    "Sonuç başka ağlara genellenemez.</aside>")
    else:
        out += "<p>Seçim yapılamadı. Ön koşulu doğrulanan eşleşmiş aday yok.</p>"
    if a["candidates"]:
        out += ("<h3>Seçim kuralı</h3><p>Saldırısız ağda paket teslim oranı (PDR), Yalnız Fuzzy’ye "
                "göre en fazla bir puan düşebilir. Bu koşulu geçenleri saldırı sırasındaki teslim "
                "oranına (APDR) göre sıraladık. Birden çok eğitim tohumu varsa en düşük ortalamayı kullandık.</p>")
        out += table(["Aday", "APDR (%)", "PDR kaybı (puan)", "Ön koşul"],
                     ([NAMES[m], num(r["score"]), num(r["loss"]),
                       "Geçti" if r["passed"] else "Geçmedi" if r["loss"] else "Ölçülemedi"]
                      for m, r in a["candidates"].items()))
        out += '<p class="note">Negatif kayıp, saldırısız ağda referanstan yüksek PDR anlamına gelir. Ön koşulu doğrulanmayan adaylar sıralamaya girmez.</p>'
        other = d["average"]["choice"]
        if other and any(len(r["seed_means"]) > 1 for r in a["candidates"].values()):
            out += f"<p>Tohum ortalamasına göre seçim sonucu <strong>{NAMES[other]}</strong> oldu.</p>"
    return out


def system():
    methods = dict(fz="Bulanık kurallarla uygun ve düşük riskli komşuyu seçer.",
                   fm="Önceden sıralanmış adayları puanlar. Riskli komşuların puanını düşürür.",
                   rl="Hedeften uzaklaşmayan adayları öğrenilmiş bulanık kurallarla doğrudan puanlar.",
                   ai="Her komşunun geçmişini bellekte tutar. Saldırı olasılığını ve rota puanını ayrı hesaplar.",
                   aodv="Gerektiğinde rota arar. Saldırısız deneylerde karşılaştırma için kullanılır.")
    return ("<h2>Sistem nasıl çalışır</h2><p>Her düğüm paketi hangi komşuya ileteceğine yerel "
            "ölçümlerle karar verir. Güvenlik bloğu risk, ağ bloğu ise uygunluk puanı üretir.</p>"
            + FLOW + "<p>RL, pekiştirmeli öğrenmedir. MAPPO, düğümlerin birlikte eğitildiği yöntemdir. "
            "Aktör, eğitimden sonra komşuyu seçen modeldir.</p>"
            + table(["Yöntem", "Şekil kodu", "Karar biçimi"],
                    ([NAMES[m], m, v] for m, v in methods.items()), "text compact"))


def measurements():
    rows = [
        ("Bağlantı kalitesi", "Komşu duyurularının iki yönde alınma oranı (PRR) ve beklenen iletim sayısı (ETX)", "Risk ve uygunluk"),
        ("İletim güveni", "Komşunun paketi ilettiğine dair yerel dinleme kayıtları, gözlem sayısı ve yaşı", "Risk ve aktör"),
        ("Bağ kararlılığı", "Bağın süresi, duyurular ve güncel sinyal kalitesi", "Uygunluk ve aktör"),
        ("Kuyruk yükü", "Düğümde ve komşuda bekleyen paketler", "Uygunluk ve aktör"),
        ("Hedefe ilerleme", "İlan edilen rota, kalan atlama sayısı ve önceki komşu", "Aday seçimi ve aktör")]
    return ("<h2>Düğümden alınan veriler</h2>" + table(["Ölçüm", "Kaynak", "Kullanım"], rows, "text compact")
            + "<p><strong>PDR ve enerji değerlendirme çıktılarıdır. Karar girdisi değildir.</strong> "
            "PRR tek bağlantıyı, PDR uçtan uca teslimi ölçer. Aktör gerçek saldırgan kimliklerini görmez.</p>")


GRU_PARAMS, ANFIS_PARAMS = 2045, 423  # checked against policies.py by the tests


def memory_model():
    """Explain the recurrent actor. Every statement mirrors policies.py and train.py."""
    def box(x, y, w, lines, dark=False):
        fill, ink = ("#086a5d", "#fff") if dark else ("#e2f1ee", "#17324d")
        first = y + 25 - 8 * (len(lines) - 1)
        text = "".join(f'<text x="{x + w / 2}" y="{first + 16 * i + 4}" text-anchor="middle" font-size="12.5" '
                       f'font-weight="{600 if i == 0 else 400}" fill="{ink}">{t}</text>' for i, t in enumerate(lines))
        return f'<rect x="{x}" y="{y}" width="{w}" height="50" rx="5" fill="{fill}"/>{text}'

    def arrow(d):
        return f'<path d="{d}" fill="none" stroke="#086a5d" stroke-width="2" marker-end="url(#gruok)"/>'

    flow = ('<svg viewBox="0 0 680 168" role="img" aria-label="Hafızalı modelin yapısı" style="width:100%">'
            '<defs><marker id="gruok" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
            '<path d="M0,0 L6,3 L0,6 z" fill="#086a5d"/></marker></defs>'
            + box(0, 64, 150, ["14 girdi", "ölçüm + bulanık puan"]) + box(205, 64, 165, ["GRU hafızası", "komşu başına 16 sayı"])
            + box(430, 14, 250, ["Yönlendirme puanı", "en yüksek puanlı komşu seçilir"], True)
            + box(430, 114, 250, ["Saldırı olasılığı", "0,5 ve üstü: saldırgan işareti"])
            + arrow("M150,89 H200") + arrow("M370,82 L425,42") + arrow("M370,96 L425,136")
            + arrow("M320,64 C320,22 255,22 255,59") + '<text x="287" y="24" text-anchor="middle" font-size="11.5" '
            'fill="#4b6072">önceki hafıza (0,5 s)</text></svg>')
    inputs = [("Bağlantı", "Paket alma oranı (PRR), bağ kararlılığı"),
              ("Yoğunluk", "Komşunun kuyruğu, düğümün kendi kuyruğu"),
              ("Güven", "İletim güveni, kanıtın gücü, tazeliği ve sayısı"),
              ("Bulanık mantık", "Risk ve uygunluk puanları"),
              ("Rota", "Hedefe ilerleme, komşunun ve düğümün hedefe uzaklığı, önceki seçim")]
    return ("<h2>Hafızalı model: GRU sinir ağı</h2>"
            "<p>Yapay sinir ağı, girdileri öğrenilmiş ağırlıklarla çarpıp birleştiren bir hesaplama modelidir. "
            "GRU (Gated Recurrent Unit, kapılı yinelemeli birim), geçmişi de hatırlayan bir sinir ağı türüdür. "
            f"Bu projedeki model küçüktür; iki çıkışıyla birlikte toplam {GRU_PARAMS} parametresi vardır. Dil modeli, graf ağı veya attention katmanı içermez.</p>"
            + flow + "<h3>Girdiler</h3>" + table(["Grup", "Değerler"], inputs, "text compact")
            + "<h3>Hafıza nasıl çalışır</h3>"
            "<p>Her düğüm, her komşusu için ayrı bir özet (h) tutar. Yeni ölçüm (x) 0,5 saniyede bir gelir. İki kapı, geçmişin ne kadar kullanılacağını belirler:</p>"
            '<p style="text-align:center">z = σ(W<sub>z</sub>x + U<sub>z</sub>h + b<sub>z</sub>) &nbsp;&nbsp; r = σ(W<sub>r</sub>x + U<sub>r</sub>h + b<sub>r</sub>)<br>'
            "h′ = tanh(W<sub>h</sub>x + U<sub>h</sub>(r ⊙ h) + b<sub>h</sub>) &nbsp;&nbsp; <strong>h<sub>yeni</sub> = (1 − z) ⊙ h + z ⊙ h′</strong></p>"
            "<p>Güncelleme kapısı (z) sıfıra yakınsa eski bilgi korunur, bire yakınsa yeni bilgi yazılır. Sıfırlama kapısı (r), "
            "yeni özet hesaplanırken geçmişin ne kadar dikkate alınacağını ayarlar. Böylece model, tek ölçüme değil komşunun son davranışlarına bakar.</p>"
            "<h3>Nasıl eğitilir</h3>"
            "<p>Yönlendirme kararı pekiştirmeli öğrenmeyle (MAPPO) eğitilir; paket kaybı azaldıkça ödül artar. "
            "Saldırı olasılığı ise eğitimde gerçek saldırgan etiketleriyle öğretilir. Testte model bu etiketleri görmez. "
            "Ağırlıklar bütün düğümlerde ortaktır ve testte sabittir. Çalışma sırasında yalnız hafıza değişir.</p>"
            "<p>İki çıkış aynı hafızayı kullanır, fakat saldırgan işareti yönlendirme puanına doğrudan girmez. "
            "Bu yüzden model, işaretlemediği bir komşudan da uzaklaşabilir.</p>"
            f'<p class="note">Karşılaştırma: Fuzzy-MAPPO (RL etkin) hafıza tutmaz. 27 öğrenilmiş bulanık kural ve {ANFIS_PARAMS} parametre kullanır.</p>')


def setup(d, runs):
    grouped = defaultdict(list)
    for r in runs:
        grouped[r["exp"], r["n"]].append(r)
    rows = []
    for (exp, n), block in sorted(grouped.items()):
        cases = sorted({condition(r["case"]) for r in block})
        counts = [r["topologies"] for r in block]
        span = str(min(counts)) if min(counts) == max(counts) else f"{min(counts)}–{max(counts)}"
        rows.append([SUITES[exp], n, ", ".join(cases), span, sum(r["runs"] for r in block)])
    out = ("<h2>Test düzeni</h2><p>Her yerleşimde saldırganlar rastgele yeniden seçilir. Kaynak ve hedefler "
           "seçim dışında kalır. Başlangıçta her akış için saldırgansız bir yol bulunması gerekir. "
           "Aynı yerleşimde yöntemler aynı saldırganlar, akışlar ve simülasyon tohumu ile sınanır.</p>")
    if rows:
        out += table(["Deney", "Düğüm", "Gözlenen koşullar", "Yerleşim", "Koşu"], rows, "text compact conditions")
        out += ('<p class="note">Yerleşim sütunu, koşul ve yöntem başına gözlenen aralığı gösterir. '
                'Hızlar üst sınırdır. Koşu sayısına kontroller de dahildir.</p>'
                '<p>Kara delik aldığı tüm paketleri düşürür. Gri delikte her paket belirtilen olasılıkla düşer.</p>')
    out += "<h3>Tohumlar ve eşleştirme</h3>"
    seeds = defaultdict(set)
    for r in runs:
        m, _, s = r["policy"].partition("@")
        if s:
            seeds[m].add(s)
    out += table(["Model", "Gözlenen tohumlar"], ([NAMES[m], ", ".join(sorted(ids))]
                                                  for m, ids in sorted(seeds.items())), "text compact")
    out += ("<p>Yerleşim, ağ büyüklüğü, deney, koşul ve simülasyon tohumu aynı olan koşular eşleştirildi. "
            "Simülasyon tohumlarının tek tek değerleri analiz özetinde yer almıyor.</p>"
            f'<p>Güven aralığı için her yerleşimin koşuları bir küme olarak yeniden örneklendi. '
            f'Örnekleme sayısı {d["draws"]}, rastgele sayı üretecinin tohumu {d["seed"]}. '
            'Köşeli parantezde alt ve üst sınırlar gösterilir.</p>')
    return out


def stability(d):
    out = ("<h2>Stabilite</h2><p>Bu tablo tüm eğitim tohumlarını kapsar. Seçimde kullanılan en kötü "
           "tohumun puanı ile genel ortalama farklı olabilir.</p>")
    out += table(["Yöntem", "APDR (%)", "SS", "P10", "Çöküş", "En düşük koşul", "APDR (%)"],
                 ([NAMES[r["method"]], num(r["apdr"]), num(r["sd"]), num(r["p10"]),
                   share(r["collapse"]), condition(r["case"]), num(r["minimum"])] for r in d["stability"]), "compact")
    out += ('<p class="note">SS, tohum ortalamalarının standart sapmasıdır. Tek tohumda hesaplanmaz. '
            'P10 alt onda birlik dilimin sınırıdır. Çöküş, APDR’nin yüzde yirminin altında kaldığı koşuların payıdır.</p>')
    seeds = []
    for m, candidate in d["worst"]["candidates"].items():
        means = [f"{p.split('@')[1]} → %{num(v)}" for p, v in candidate["seed_means"].items() if "@" in p]
        if means:
            seeds.append([NAMES[m], " · ".join(means), candidate["policies"][0].split("@")[-1]])
    if seeds:
        out += "<h3>Eğitim tohumları</h3>" + table(["Model", "Tohum → ortalama APDR", "Seçimdeki tohum"], seeds, "compact")
    out += "<h3>Kontrol deneyleri</h3>"
    effects = [r for r in d["effects"] if r["case"] == "Tümü" and r["delta"]]
    if not effects:
        return out + "<p>Öğrenme etkisi için eşleşmiş kontrol yok.</p>"
    for r in effects:
        if r["effect"] == "Öğrenme":
            detail = "RL etkin modelin APDR değerinden eğitimsiz sürümün değeri çıkarıldı."
        else:
            detail = "Hafızalı modelde bulanık girdiler açıkken ölçülen APDR’den kapalıyken ölçülen değer çıkarıldı."
        x = r["delta"]
        evidence = "Fark gösterilemedi." if includes_zero(x) else "Aralık sıfırı dışlıyor."
        out += (f'<p><strong>{escape(r["effect"])}</strong> · {detail} {r["pairs"]} eşleşmede '
                f'fark {num(x)} puan, güven aralığı {interval(x)}. {evidence}</p>')
    return out


def energy(d):
    rows = [r for r in d["energy"] if r["condition"] == "Saldırı"]
    if not rows:
        return ""
    churn = {r["method"]: r["churn"] for r in d["stability"]}
    return ("<h3>Saldırılı koşularda kaynak kullanımı</h3>"
            + table(["Yöntem", "Enerji (µJ/teslim edilen bit)", "Gecikme (ms)", "Değişim/akış/s"],
                    ([NAMES[r["method"]], num(r["energy"]["value"] * 1e6 if r["energy"] else None),
                      num(r["delay"]), num(churn.get(r["method"]))] for r in rows), "compact")
            + '<p class="note">Son sütun, akış başına bir saniyedeki ortalama komşu değişimini gösterir.</p>')


def scenarios(rows, routes=False):
    methods = [m for m in (*METHODS, "aodv") if any(r["method"] == m for r in rows)]
    grid = defaultdict(dict)
    for r in rows:
        value = num(r["apdr"] or r["pdr"], 1)
        if routes:
            value += " / " + num(r["path_len"], 1)
        grid[r["n"], r["case"]][r["method"]] = value
    return table(["Düğüm ve koşul"] + [NAMES[m] for m in methods],
                 ([f"{n} · {condition(case)}"] + [block.get(m, DASH) for m in methods]
                  for (n, case), block in sorted(grid.items())), "compact matrix")


def mobility(d, folder):
    out = ("<h2>Hareketli ağ ve hafif grayhole</h2><p>Tablo saldırılı koşullarda APDR’yi, saldırısız "
           "koşullarda PDR’yi yüzde olarak gösterir. Gri delik (grayhole) yanındaki yüzde, paket düşürme olasılığıdır.</p>")
    out += scenarios(d["mobility"])
    out += figure(folder, "hareket", "Hız ile teslim oranı arasındaki ilişki. Tek hız ölçüldüyse hızın etkisi ayrılamaz.", 130)
    return out


def fastest(rows, label):
    timed = {NAMES[r["method"]]: r["median"] for r in rows if r["median"] is not None}
    if len(timed) < 2:
        return f"<p>{label} için süreleri karşılaştırmaya yeterli medyan yok.</p>"
    best = min(timed.values())
    names = ", ".join(name for name, v in timed.items() if v == best)
    return f"<p>{label} için gözlenen en kısa medyan <strong>{num(best)} s</strong> ({names}).</p>"


def detection(d, folder):
    out = "<h2>Saldırganı fark etme</h2>"
    det, esc = d["detection"], d["escape"]
    if det:
        out += ("<p>İşaretleme oranı, trafik alan saldırgan ile onu kullanan düğüm çiftleri üzerinden "
                "hesaplanır. Süre ilk kullanımdan ilk işarete kadardır. Yalnız işaretlenen çiftler süre hesabına girer.</p>")
        out += table(["Yöntem", "İşaretlenen", "Medyan (s)", "P90 (s)", "Yanlış alarm"],
                     ([NAMES[r["method"]], share(r["flagged"]), num(r["median"]), num(r["p90"]),
                       share(r["false_alarm"])] for r in det), "compact")
        out += ('<p class="note">Hafızalı model saldırı olasılığına, diğer adaylar bulanık risk puanına bakar. '
                'P90, işaretlenen çiftlerin onda dokuzunun işaretlendiği süreyi gösterir.</p>')
        out += fastest(det, "İşaretleme")
    if esc:
        out += ("<h3>Saldırganı rotadan çıkarma</h3><p>Kaçış süresi, ilk temastan başlayıp hedefe ulaşan "
                "saldırgansız bir yolun kesintisiz bir saniye sürdüğü dönemin başında biter.</p>")
        out += table(["Yöntem", "Temas eden akış", "Kaçış gözlenmedi", "Medyan (s)"],
                     ([NAMES[r["method"]], r["flows"], r["censored"],
                       num(r["median"]) if r["median"] is not None else "Ulaşılmadı"] for r in esc), "compact")
        out += fastest(esc, "Kaçış")
        out += figure(folder, "kacis", "Kaçış eğrisi, henüz kaçmamış akışların tahmini payını gösterir. "
                      "Kaçış görülmeden izlem biterse akış o ana kadar hesaba katılır.", 80)
    return out + ('<p class="note">Medyan farkları için güven aralığı yok. Hız farkı istatistiksel olarak gösterilemedi.</p>')


def delays(rows, folder):
    out = ("<h2>Yavaş kararın bedeli</h2><p>Yapay gecikme deneyinde önceki karar, seçilen komşu hâlâ "
           "kullanılabiliyorsa uygulanır. Kayıp, gecikmesiz APDR’den gecikmeli APDR çıkarılarak hesaplanır.</p>")
    lag = max(r["lag"] for r in rows)
    out += figure(folder, "gecikme", "Yatay eksen, kararın uygulanmasına eklenen bekleme süresidir.", 132)
    out += f"<h3>{lag} s gecikmede ölçülen değerler</h3>"
    out += table(["Model", "APDR (%)", "Kayıp (puan)", "Güven aralığı", "Yorum"],
                 ([policy_name(r["policy"]), num(r["apdr"]), num(r["loss"]), interval(r["loss"]),
                   "Eşleşme yok" if not r["loss"] else "Fark gösterilemedi" if includes_zero(r["loss"])
                   else "Kayıp" if r["loss"]["value"] > 0 else "Artış"] for r in rows if r["lag"] == lag), "compact")
    return out + "<p>Bu deney kararın geç uygulanmasını ölçer. Modelin işlem süresini ölçmez.</p>"

def limits(d, missing):
    out = "<h2>Sınırlar ve dürüst notlar</h2>"
    if missing:
        out += "<aside>Sonucu olmayan deneyler: " + ", ".join(SUITES[e] for e in missing) + ".</aside>"
    if "stab" not in missing:
        out += (f'<p>Stabilite seçiminde {d["matched"]} saldırılı kayıt eşleşti. '
                f'{d["unmatched"]} kayıt eşleşmedi. Sonuçlar yalnız gözlenen aday ve tohumları kapsar.</p>')
        if not any(r["effect"] == "Bulanık katkı" and r["delta"] for r in d["effects"]):
            out += "<p>Bulanık girdilerin katkısı için eşleşmiş kontrol yok.</p>"
    failed = sum(r["failed"] for r in d["coverage"])
    holes = sum(r["missing"] for r in d["coverage"])
    out += (f'<p>Analiz {d["skipped"]} bozuk satırı atladı. Hatalı deneme sayısı {failed}. '
            f'Analizin beklediği koşul ve tohum birleşimlerinde {holes} eksik kayıt var. '
            'Tekrarlar hata sayısına dahildir. Eksikler yalnız gözlenen yerleşimlerden hesaplanır.</p>'
            '<p>Sonuçlar benzetimden gelir. Gerçek ağda hareket, parazit ve trafik farklı olabilir. '
            'Tablolardaki çizgi, ölçüm olmadığını gösterir.</p>')
    return out


def build_html(d, folder, comments=None):
    def section(key, body):
        comment = (comments or {}).get(key)
        extra = f'<p class="review">{escape(comment)}</p>' if comment else ""
        return f'<section id="{key}">{body}{extra}</section>'

    missing = [e for e in SUITES if e in d["absent"] or (e != "stab" and not d[e])]
    runs = [r for r in d["coverage"] if r["runs"] and r["exp"] not in missing]
    pages = [section("sonuc", conclusion(d)),
             section("sistem", system()) + section("dugum", measurements()),
             section("gru", memory_model()),
             section("test", setup(d, runs))]
    routes = ""
    for exp in ("uzun", "olcek"):
        if exp not in missing:
            routes += section(exp, f"<h3>{SUITES[exp]}</h3>" + scenarios(d[exp], routes=True))
    if routes:
        title = "Uzun rota ve ölçek" if "uzun" not in missing and "olcek" not in missing else "Rota ölçümleri"
        routes = (f"<h2>{title}</h2><p>Her hücrede teslim yüzdesi ve ortalama atlama sayısı yer alır. "
                  "Teslim, saldırı varsa APDR, yoksa PDR ile ölçülür.</p>" + routes)
    if "stab" not in missing:
        if d["stability"]:
            pages.append(section("stabilite", stability(d) + (energy(d) if routes else "")))
        if d["mobility"]:
            pages.append(section("hareket", mobility(d, folder)))
        if d["escape"] or any(r["flagged"] or r["false_alarm"] for r in d["detection"]):
            pages.append(section("tespit", detection(d, folder)))
    if "gecikme" not in missing:
        pages.append(section("gecikme", delays(d["gecikme"], folder)))
    if not routes and "stab" not in missing:
        routes = energy(d)
        if any(r["lost"] for r in d["series"]):
            routes += figure(folder, "kayip", "Saldırı başlangıcından sonra saniye başına ortalama paket kaybı.", 77)
    pages.append(routes + section("sinirlar", limits(d, missing)))
    html = ('<!doctype html><html lang="tr"><meta charset="utf-8">'
            '<title>Hareketli ağlarda güvenli yönlendirme</title><style>' + CSS + '</style><body>')
    for i, body in enumerate(pages, 1):
        html += ('<article><header><span>MANET</span><span>YÖNLENDİRME DENEYLERİ</span></header>'
                 f'<main>{body}</main><footer><span>Hareketli ağlarda güvenli yönlendirme</span>'
                 f'<span>Sayfa {i} / {len(pages)}</span></footer></article>\n')
    return html + FIT_PAGES + "</body></html>"


def print_pdf(html, output):
    errors = []
    for browser in BROWSERS:
        if not browser.is_file():
            continue
        try:
            with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
                pdf = Path(temp) / "print.pdf"
                cmd = [str(browser), "--headless", "--disable-gpu", "--no-first-run",
                       "--no-default-browser-check", "--no-pdf-header-footer",
                       f"--user-data-dir={temp}", f"--print-to-pdf={pdf}", html.resolve().as_uri()]
                subprocess.run(cmd, capture_output=True, timeout=90, check=True)
                data = pdf.read_bytes()
                if not data.startswith(b"%PDF-"):
                    raise ValueError("Geçersiz PDF")
                output.write_bytes(data)
                return
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            detail = f"çıkış kodu {exc.returncode}" if isinstance(exc, subprocess.CalledProcessError) else str(exc)
            errors.append(f"{browser.name} ({detail})")
    raise RuntimeError(", ".join(errors) or "Chrome ve Edge bulunamadı")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analiz", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--yorum", type=Path)
    args = parser.parse_args(argv)
    if args.out.suffix.lower() != ".pdf":
        parser.error("--out bir PDF yolu olmalı")
    d = json.loads((args.analiz / "sonuc.json").read_text(encoding="utf-8-sig"))
    comments = json.loads(args.yorum.read_text(encoding="utf-8-sig")) if args.yorum else {}
    if not isinstance(comments, dict) or not all(isinstance(v, str) for v in comments.values()):
        parser.error("--yorum bölüm kimliklerini metinlere eşlemeli")
    html = args.out.with_suffix(".html")
    html.parent.mkdir(parents=True, exist_ok=True)
    html.write_text(build_html(d, args.analiz, comments), encoding="utf-8")
    print("HTML:", html)
    try:
        print_pdf(html, args.out)
    except RuntimeError as exc:
        print("PDF oluşturulamadı:", exc, file=sys.stderr)
        return 1
    print("PDF:", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
