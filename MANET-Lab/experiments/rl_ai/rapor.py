"""MANET deneyleri için Türkçe rapor.

python rapor.py --analiz DIR --out RAPOR.pdf [--yorum yorum.json]
                [--tespit DIR] [--aodv STAB.jsonl AODV.jsonl]
                [--dogrulama dogrulama_sonuc.json] [--makale makale2024_sonuc.json]

yorum.json bir nesnedir. Bölüm kimliklerinin değeri, bölümün sonuna
eklenecek kısa bir düz metin paragrafıdır. Bölüm kimlikleri:
sonuc, sistem, dugum, gru, test, stabilite, hareket, tespit, gecikme, uzun,
olcek, sinirlar, aodv, tespit_yeni, hafif, literatur_yorum, dogrulama, kosullar, makale.
literatur ise calisma, yontem, ortam, sonuc ve bizimle_fark alanlarını
içeren nesnelerin listesidir. kosul_tablosu ise basliklar, satirlar ve
not alanlarını içerir ve yayınların test koşullarını gösterir.
"""
import argparse
from base64 import b64encode
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import re
from statistics import fmean
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from .stability import METHODS, NAMES, STYLES, estimate, groups, method, policy_name
else:
    from stability import METHODS, NAMES, STYLES, estimate, groups, method, policy_name


SUITES = dict(stab="Stabilite", gecikme="Yapay gecikme", uzun="Uzun rota", olcek="Ölçek")
LABELS = {m: name.partition(" (")[0] for m, name in NAMES.items()}
LITERATURE = ("calisma", "yontem", "ortam", "sonuc", "bizimle_fark")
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

EXTRA_CSS = """
.attack, .detection, .literature, #hafif table { overflow-wrap: anywhere }
.attack, .literature { table-layout: fixed }
.attack th:first-child, .literature th:first-child { width: 20% }
.attack td, .attack th, .detection td, .detection th { font-size: 8.5pt; padding: 1mm }
.attack td { white-space: pre-line }
.detection td:first-child { width: 20% }
"""

# Leave the running header and footer at their original size if a review
# paragraph or a wrapped table makes a page taller than the print area.
FIT_PAGES = """<script>
window.addEventListener('load', () => {
  for (const page of document.querySelectorAll('article')) {
    const main = page.querySelector('main');
    const limit = parseFloat(getComputedStyle(page).minHeight);
    for (let zoom = 1; page.offsetHeight > limit + 1 && zoom > .6; main.style.zoom = zoom) zoom -= .01;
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


def confirmed(check):
    """The confirmation may change the first choice only if it is complete."""
    return check["karar"] if check and check["tam"] and check["karar"] in METHODS else None


def conclusion(d, check=None):
    a = d["worst"]
    chosen, ranking, gap = a["choice"], a["ranking"], a["gap"]
    out = ('<h1>Hareketli ağlarda güvenli yönlendirme</h1><p>Hazırlayan:</p><h2>Sonuç</h2>')
    final = confirmed(check)
    if final:
        x = check["hepsi"]["fark"]["ai-rl"]
        out += f'<div class="winner">Son öneri: {NAMES[final]}</div>'
        out += (f"<p>Bu öneri {check['yerlesim']} yeni yerleşimdeki bağımsız doğrulamaya dayanır. "
                f"{LABELS['ai']} ile {LABELS['rl']} arasındaki eşleşmiş fark {num(x)} puan, "
                f"%95 güven aralığı {interval(x)}. ")
        if chosen and chosen != final:
            out += (f"Ana testte önceden yazdığımız kural {LABELS[chosen]} yöntemini seçmişti. "
                    "Doğrulama bu seçimi değiştirdi. Ayrıntı “Bağımsız doğrulama” sayfasındadır.")
        out += "</p><h3>Ana testteki ilk seçim</h3>"
    if chosen:
        winner = a["candidates"][chosen]
        out += (f"<p><strong>İlk seçim: {NAMES[chosen]}</strong></p>" if final else
                f'<div class="winner">Seçilen yöntem: {NAMES[chosen]}</div>')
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


def system(with_aodv=False):
    methods = dict(fz="Bulanık kurallarla uygun ve düşük riskli komşuyu seçer.",
                   fm="Önceden sıralanmış adayları puanlar. Riskli komşuların puanını düşürür.",
                   rl="Hedeften uzaklaşmayan adayları öğrenilmiş bulanık kurallarla doğrudan puanlar.",
                   ai="Her komşunun geçmişini bellekte tutar. Saldırı olasılığını ve rota puanını ayrı hesaplar.",
                   aodv="Gerektiğinde rota arar. Saldırısız deneylerde karşılaştırma için kullanılır.")
    if with_aodv:
        methods["aodv"] = "Gerektiğinde rota arar. Saldırılı ve saldırısız deneylerde karşılaştırma için kullanılır."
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
    cases = [r for r in d["effects"] if r["effect"] == "Bulanık katkı" and r["case"] != "Tümü" and r["delta"]]
    if cases:
        out += table(["Koşul", "Bulanık katkı (puan)", "Güven aralığı", "Yorum"],
                     ([condition(r["case"]), num(r["delta"]), interval(r["delta"]),
                       "Fark gösterilemedi" if includes_zero(r["delta"]) else "Katkı var" if r["delta"]["value"] > 0
                       else "Kapalıyken daha iyi"] for r in cases), "compact")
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


def aodv_page(stab_path, aodv_path):
    if __package__:
        from . import aodv_attack
    else:
        import aodv_attack

    reference = {(r["case"], r["topo"]): r for r in aodv_attack.rows(aodv_path)
                 if r.get("attack") != "none"}
    stab = [r for r in aodv_attack.rows(stab_path) if method(r) in METHODS
            and r.get("attack") != "none" and (r["case"], r["topo"]) in reference]
    if not stab:
        raise ValueError("AODV ile eşleşen saldırı koşusu bulunamadı.")
    by_method = groups(stab, method)
    cases = sorted({r["case"] for r in stab})
    # compare expects every represented method to have data in every case.
    complete = all(len({r["case"] for r in runs}) == len(cases) for runs in by_method.values())
    paired = {}
    for block in ([stab] if complete else by_method.values()):
        paired.update(aodv_attack.compare(block, reference.values()))

    # compare gives intervals for differences only. For delivery, give each
    # topology equal weight regardless of how many training seeds it has.
    delivery = {}
    matched = {(r["case"], r["topo"]) for r in stab}
    by_method["aodv"] = [r for key, r in reference.items() if key in matched]
    for m, rows in by_method.items():
        for case, runs in groups(rows, lambda r: r["case"]).items():
            topologies = groups(runs, lambda r: r["topo"])
            x = estimate((t, fmean(r["apdr"] for r in block), 1) for t, block in topologies.items())
            delivery[m, case] = f'{num(x)}\n{interval(x)}'

    def difference(m, case):
        x = paired.get((m, case))
        if not x:
            return DASH
        return f'{num(x["diff"])} ({x["n"]})\n[{num(x["lo"])} / {num(x["hi"])}]'

    methods = ("aodv", *METHODS)
    return ("<h2>AODV saldırı altında</h2>"
            "<p>Saldırganlar veri paketlerini sessizce düşürür. Sahte rota yanıtı göndermezler. "
            "AODV’nin güven mekanizması yoktur. Bu yüzden AODV bir referanstır ve seçime girmez.</p>"
            "<h3>Saldırı sırasında teslim (%)</h3>"
            '<p class="note">Köşeli parantezler %95 güven aralığını gösterir. '
            'Her yerleşimde eğitim tohumlarının ortalamasını aldık.</p>'
            + table(["Koşul", *[LABELS[m] for m in methods]],
                    ([condition(c), *[delivery.get((m, c), DASH) for m in methods]] for c in cases),
                    "compact attack")
            + "<h3>AODV ile eşleşmiş fark (yüzde puan)</h3>"
            '<p class="note">Aynı koşul ve yerleşimde yöntemin teslim oranından AODV’nin oranını çıkardık. '
            'Yuvarlak parantezde eşleşen yerleşim sayısı var. Eksik koşularda her yöntem için '
            'yalnız AODV ile eşleşen yerleşimleri kullandık.</p>'
            + table(["Koşul", *[LABELS[m] for m in METHODS]],
                    (["Tümü" if c == "hepsi" else condition(c), *[difference(m, c) for m in METHODS]]
                     for c in [*cases, "hepsi"]), "compact attack"))


def confirmation(check):
    def verdict(x):
        return "Önde" if x["low"] > 0 else "Geride" if x["high"] < 0 else "Fark gösterilemedi"

    def cell(x):
        return f"{num(x)}\n{interval(x)}"

    tested = {"fz": "fz", "rl": "rl@3", "ai": "ai@1"}
    total = check["hepsi"]
    out = ("<h2>Bağımsız doğrulama</h2>"
           "<p>Ana testte Hafızalı Fuzzy-MAPPO ile Fuzzy-MAPPO arasındaki farkın güven aralığı sıfırı içeriyordu. "
           "Farkın gerçek olup olmadığını yeni ağlarda bir kez daha ölçtük. Bu testi ana sonucu gördükten sonra "
           "ekledik. Karar kuralını ise yeni koşular başlamadan yazdık.</p>"
           "<p><strong>Kural:</strong> Farkın %95 güven aralığının alt sınırı sıfırın üstündeyse son öneri "
           "Hafızalı Fuzzy-MAPPO olur. Değilse ilk seçim olan Fuzzy-MAPPO kalır.</p>"
           f"<p>Testte {check['yerlesim']} yeni yerleşim ve yedi saldırı koşulu var. Bu yerleşimleri eğitimde, ayarda "
           "ve önceki testlerde kullanmadık. Her öğrenen modelin ana testte en düşük puanı alan eğitimini sınadık.</p>")
    if not check["tam"]:
        out += "<aside>Doğrulama eksik. Planlanan yerleşimler tamamlanmadığı için karar değişmez.</aside>"
    out += table(["Yöntem", "Saldırıda teslim (%)", "Güven aralığı"],
                 ([NAMES[m], num(total["teslim"][p]), interval(total["teslim"][p])] for m, p in tested.items()), "compact")
    out += "<h3>Eşleşmiş farklar (yüzde puan)</h3>"
    out += table(["Karşılaştırma", "Fark", "Güven aralığı", "Yorum"],
                 ([f"{LABELS[a]} – {LABELS[b]}", num(total["fark"][f"{a}-{b}"]), interval(total["fark"][f"{a}-{b}"]),
                   verdict(total["fark"][f"{a}-{b}"])] for a, b in (("ai", "rl"), ("ai", "fz"), ("rl", "fz"))), "compact")
    out += (f"<p>Hafızalı model, {check['yerlesim']} yerleşimin {total['onde']} tanesinde Fuzzy-MAPPO’nun önünde. "
            f"Doğrulamanın sonucu: <strong>{NAMES.get(confirmed(check), 'Karar değişmedi')}</strong>.</p>")
    cases = [c for c in check if isinstance(check[c], dict) and c != "hepsi"]
    out += "<h3>Koşullara göre sonuç</h3>"
    out += table(["Koşul", *[LABELS[m] for m in tested], "Hafızalı – Fuzzy-MAPPO", "Hafızalı – Yalnız Fuzzy"],
                 ([condition(c), *[num(check[c]["teslim"][p], 1) for p in tested.values()],
                   cell(check[c]["fark"]["ai-rl"]), cell(check[c]["fark"]["ai-fz"])] for c in cases), "compact attack")
    return out + ('<p class="note">İlk üç sayı sütunu teslim yüzdesidir. Son iki sütun puan farkını ve %95 güven '
                  "aralığını gösterir. Tek tek koşullar karar kuralına girmez.</p>")


def detection_figure(data):
    caption = "Boş halka ayar öncesini, dolu nokta ayar sonrasını gösterir."
    parts = [f'<figure><svg viewBox="0 0 680 172" role="img" aria-label="{caption}">']
    for start, key, title in ((184, "tespit", "Tespit (≥10 paket, %)"), (450, "yanlış", "Yanlış alarm (%)")):
        parts.append(f'<text x="{start + 105}" y="15" text-anchor="middle" font-weight="600">{title}</text>')
        for tick in range(0, 101, 25):
            x = start + 2.1 * tick
            parts.append(f'<path d="M{x} 25v120" stroke="#d4dfe4"/>'
                         f'<text x="{x}" y="163" text-anchor="middle" font-size="12">{tick}</text>')
        for i, m in enumerate(METHODS):
            y, color = 40 + i * 30, STYLES[m][0]
            if key == "tespit":
                parts.append(f'<text x="0" y="{y + 4}" font-size="14">{LABELS[m]}</text>')
            before, after = (data[m][phase][key]["değer"] for phase in ("Önce", "Sonra"))
            if before is not None and after is not None:
                parts.append(f'<path d="M{start + 210 * before} {y}H{start + 210 * after}" '
                             f'stroke="{color}" stroke-width="2"/>')
            for value, radius, fill in ((before, 7, "white"), (after, 3, color)):
                if value is not None:
                    parts.append(f'<circle cx="{start + 210 * value}" cy="{y}" r="{radius}" '
                                 f'fill="{fill}" stroke="{color}" stroke-width="2"/>')
    return "".join(parts) + f"</svg><figcaption>{caption}</figcaption></figure>"


def tuned_detection(data, settings):
    def cell(x, scale=100):
        value = num(x["değer"] * scale) if x["değer"] is not None else DASH
        return f'{value} ({x["n"]})'

    rows = []
    for m in METHODS:
        for phase in ("Önce", "Sonra"):
            stats = data[m][phase]
            rows.append([LABELS[m], phase, *[cell(stats[k]) for k in ("tespit", "tümü", "yanlış", "doğruluk", "dengeli")],
                         cell(stats["ortanca"], 1), cell(stats["yüzde_90"], 1)])
    quiet = [f'{LABELS[m]} · {cell(data[m]["Önce"]["saldırısız"])} / {cell(data[m]["Sonra"]["saldırısız"])}' for m in METHODS]
    alarms = [f'{LABELS[m]} · {escape(data[m]["Sonra"]["algılayıcı"])} ({num(settings[m]["h"])})'
              for m in METHODS]
    return ("<h2>Saldırgan tespiti</h2>"
            "<p>Bir saldırganı en az bir dürüst düğüm işaretlerse tespit edilmiş saydık. "
            "Saldırıdan önce verilen alarmı saymadık. Bu deneyde alarm rotayı değiştirmedi.</p>"
            "<p>Ana ölçü, en az 10 veri paketi alan saldırganların tespit oranıdır. "
            "Tümü sütunu trafik almayan saldırganları da kapsar.</p>"
            + detection_figure(data)
            + "<h3>Ayar öncesi ve sonrası</h3>"
            '<p class="note">Oranlar yüzde, süreler saniye cinsindendir. Parantezdeki n, düğüm veya süre sayısıdır.</p>'
            + table(["Yöntem", "Ayar", "Tespit ≥10", "Tümü", "Yanlış alarm", "Doğruluk", "Dengeli doğruluk",
                     "Medyan", "P90"], rows, "compact detection")
            + '<p class="note">Doğruluk tüm aracı düğümleri kapsar. Yanlış alarm ve dengeli doğruluk için '
            'yalnız iletim kanıtı olan aracıları kullandık. Süre, saldırı sırasındaki ilk kanıttan alarma kadar geçer. '
            'P90, tespitlerin %90’ının tamamlandığı süredir.</p>'
            "<h3>Saldırı yokken yanlış işaretlenen düğüm (%, önce / sonra)</h3><p>" + " • ".join(quiet) + "</p>"
            "<h3>Seçilen alarm türü ve eşiği</h3><p>" + " • ".join(alarms) + "</p>"
            "<p>Öğrenme için 20000+, eşik seçimi için 21000+ numaralı yerleşimleri kullandık. "
            "Ayarları 301–312 numaralı yerleşimlerde yalnız bir kez sınadık.</p>"
            "<aside>Trafik almayan saldırgan pasif gözlemle bulunamaz.</aside>")


def hybrid_description(k):
    if isinstance(k, str) and "+" in k:
        base, threshold = k.split("+")
        if base not in METHODS or not threshold.isdigit():
            raise ValueError("karma_ayar.json içinde geçersiz alarm ayarı.")
        return (f"Seçilen karma aday ({k}), {LABELS[base]} yöntemine bir alarm ekler. "
                f"Bir komşu hakkında biriken kanıt {threshold} eşiğine ulaşırsa alarm verilir. "
                "Başka bir komşu varsa alarm verilen komşu 10 saniye boyunca kullanılmaz.")
    return (f"Seçilen karma adayda k = {num(float(k))}. Bu sayı, bulanık puan ile yapay zekâ (AI) "
            "puanının nasıl birleştirileceğini belirler. k = 0 yalnız bulanık puanı, k = 1 yalnız AI puanını "
            "kullanır. Ara değerlerde kanıt güçlendikçe AI puanının ağırlığı artar.")


def light_grayhole(delivery, k):
    def metric(x):
        return f'{num(x["değer"])} [{num(x["alt"])} / {num(x["üst"])}]'

    def verdict(x):
        if x["alt"] is None or x["üst"] is None:
            return DASH
        if x["alt"] > 0:
            return "üstün"
        if x["üst"] < 0:
            return "geride"
        return "fark kanıtlanmadı"

    out = ("<h2>Hafif grayhole (%25)</h2>"
           "<p>Saldırgan her veri paketini %25 olasılıkla düşürür. "
           "Teslim oranını saldırı süresince ölçtük.</p>"
           f"<p>{hybrid_description(k)}</p>"
           "<p>Aynı yerleşimde her yöntemin teslim oranından Yalnız Fuzzy’nin oranını çıkardık. "
           "Köşeli parantezler %95 güven aralığını gösterir. Burada n, yerleşim sayısıdır.</p>")
    overall = verdict(delivery["birlikte"]["karma"]["fark"])
    if overall == "fark kanıtlanmadı":
        out += "<p><strong>Karma aday ile Yalnız Fuzzy arasında fark kanıtlanmadı.</strong></p>"
    elif overall != DASH:
        out += f"<p><strong>Genel sonuçta karma aday Yalnız Fuzzy’ye göre {overall}.</strong></p>"
    for case in ("birlikte", "sabit_gh25", "hareketli3_gh25"):
        if case not in delivery:
            continue
        title = "Sabit ve hareketli ağlar birlikte" if case == "birlikte" else condition(case)
        rows = []
        for m in (*METHODS, "karma"):
            row = delivery[case][m]
            value, diff = row["teslim"], row["fark"]
            rows.append([LABELS.get(m, "Karma"), value["n"], metric(value), metric(diff),
                         "Referans" if m == "fz" else verdict(diff)])
        out += f"<h3>{title}</h3>" + table(["Yöntem", "n", "Teslim (%)", "Eşleşmiş fark (puan)", "Yalnız Fuzzy’ye göre"],
                                         rows, "compact")
    return out + "<aside>Bu ek deney ana seçimi değiştirmez.</aside>"


def literature(rows):
    return ("<h2>Yayınlarla karşılaştırma</h2>"
            "<p>Sayılar farklı benzeticilerden ve senaryolardan geldiği için bire bir karşılaştırılamaz.</p>"
            + table(["Çalışma", "Yöntem", "Ortam", "Sonuç", "Bizimle farkı"],
                    ([row[field] for field in LITERATURE] for row in rows), "text compact literature"))


def paper_conditions(data):
    return ("<h2>Yayınların test koşulları</h2>"
            "<p>Teslim oranı; yol uzunluğuna, saldırgan payına, saldırı türüne ve ölçüm süresine bağlıdır. "
            "Aşağıdaki tablo bu koşulları yan yana koyar.</p>"
            + table(data["basliklar"], data["satirlar"], "text compact literature conditions5")
            + f'<p class="note">{escape(data["not"])}</p>')


def paper_setup(data, planned=12):
    """Our delivery under the written conditions of the 2024 paper (makale2024.py analyze)."""
    ours = [("ai", "ai@1"), ("rl", "rl@1"), ("fz", "fz"), ("aodv", "aodv")]
    ours = [(LABELS.get(m, NAMES[m]), p) for m, p in ours if p in data["pdr"]]
    groups, done = ("bh", "gh", "yok"), data["complete"]
    out = ("<h2>2024 makalesinin koşullarında test</h2>"
           "<p>Yazdanypoor ve arkadaşlarının yazdığı koşulları ns-3 ortamımızda kurduk ve yöntemlerimizi orada ölçtük. "
           "Modelleri yeniden eğitmedik ve ayarlamadık. Kuralı koşulardan önce yazdık.</p>")
    if done < planned:
        out += f"<aside>Ara sonuç: planlanan {planned} yerleşimin {done} tanesi tamamlandı.</aside>"
    if not ours:
        return out
    out += table(["Koşul", "Makale", "Bizim kurulum"], [
        ["Düğüm", "50-100, rastgele yerleşim", "50, 75 ve 100, rastgele yerleşim"],
        ["Alan ve hız", "1000x1000 m, 1-20 m/s", "320x320 m, 0,32-6,4 m/s (aynı oranda küçültüldü)"],
        ["Menzil", "Belirtilmemiş", "Varsayım: 250 m (ölçekli 80 m)"],
        ["Trafik", "512 bayt, 0,1 s arayla. Akış sayısı belirtilmemiş", "512 bayt, 0,1 s arayla. Varsayım: 5 akış"],
        ["Saldırgan", "%5, %10 ve %20", "%5, %10 ve %20"],
        ["Gri delik", "İçeriğe göre düşürür, oran belirtilmemiş", "Varsayım: paketlerin %50’si"],
        ["Süre", "1000 s", "60 s trafik, saldırı baştan sona sürer"]], "text compact literature")
    out += "<h3>Paket teslimi (%)</h3>" + table(
        ["Yöntem", "Kara delik", "Gri delik", "Saldırısız"],
        [[f"{name} (bizim ölçüm)", *[f'{num(data["pdr"][p][g], 1)}\n{interval(data["pdr"][p][g])}' for g in groups]] for name, p in ours]
        + [[f"{name} (makaleden)", *[num(data["paper"][g][k], 0) for g in groups]]
           for name, k in (("Makalenin hibrit yöntemi", "hibrit"), ("DSR", "dsr"), ("Watchdog", "watchdog"))], "compact attack")
    out += (f'<p class="note">Bizim sayılar {done} yerleşimin ortalamasıdır; köşeli parantez %95 güven aralığıdır. '
            "Saldırı sütunları üç saldırgan oranının ortalamasıdır. Makale güven aralığı ve oranlara göre sonuç vermiyor.</p>")
    if "aodv" in data["pdr"]:
        same = ", ".join(f'{name} {num(data["small"][p]["bh"], 1)} / {num(data["small"][p]["gh"], 1)} / {num(data["small"][p]["yok"], 1)}'
                         for name, p in ours if p in data["small"])
        out += (f'<p class="note">AODV yalnız 50 ve 75 düğümlü {data["pdr"]["aodv"]["bh"]["layouts"]} yerleşimde koştu; 100 düğümde '
                f"belleğe sığmadı. Aynı yerleşimlerde teslim (kara delik / gri delik / saldırısız, %): {same}.</p>")
    shares = [("bh", "Kara delik"), ("gh", "Gri delik")]
    out += "<h3>Saldırgan oranına göre teslim (%)</h3>" + table(
        ["Yöntem", *[f"{t} %{s}" for _, t in shares for s in (5, 10, 20)]],
        ([name, *[num(data["shares"][p][f"{k}{s}"], 1) for k, _ in shares for s in (5, 10, 20)]] for name, p in ours), "compact")
    return out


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


def build_html(d, folder, comments=None, *, tespit=None, aodv=None, dogrulama=None, makale=None):
    def section(key, body):
        comment = (comments or {}).get(key)
        extra = f'<p class="review">{escape(comment)}</p>' if comment else ""
        return f'<section id="{key}">{body}{extra}</section>'

    missing = [e for e in SUITES if e in d["absent"] or (e != "stab" and not d[e])]
    runs = [r for r in d["coverage"] if r["runs"] and r["exp"] not in missing]
    check = read_json(dogrulama) if dogrulama is not None else None
    pages = [section("sonuc", conclusion(d, check)),
             section("sistem", system(aodv is not None)) + section("dugum", measurements()),
             section("gru", memory_model()),
             section("test", setup(d, runs))]
    routes = [section(exp, f"<h2>{SUITES[exp]} testi</h2><p>Her hücrede teslim yüzdesi ve ortalama atlama sayısı yer alır. "
                      "Teslim, saldırı varsa APDR, yoksa PDR ile ölçülür.</p>" + scenarios(d[exp], routes=True)
                      + figure(folder, exp, "Çizgiler %95 güven aralığını gösterir.", 95))
              for exp in ("uzun", "olcek") if exp not in missing]  # one page each
    if "stab" not in missing:
        if d["stability"]:
            pages.append(section("stabilite", stability(d) + (energy(d) if routes else "")))
    if check is not None:
        pages.append(section("dogrulama", confirmation(check)))
    if "stab" not in missing:
        if d["mobility"]:
            pages.append(section("hareket", mobility(d, folder)))
        if d["escape"] or any(r["flagged"] or r["false_alarm"] for r in d["detection"]):
            pages.append(section("tespit", detection(d, folder)))
    if aodv is not None:
        pages.append(section("aodv", aodv_page(*aodv)))
    if tespit is not None:
        data = read_json(tespit / "tespit_sonuc.json")
        settings = read_json(tespit / "tespit_ayar.json")
        hybrid = read_json(tespit / "karma_ayar.json")
        pages.append(section("tespit_yeni", tuned_detection(data, settings)))
        pages.append(section("hafif", light_grayhole(data["teslim"], hybrid["k"])))
    if "gecikme" not in missing:
        pages.append(section("gecikme", delays(d["gecikme"], folder)))
    has_literature = "literatur" in (comments or {})
    if has_literature:
        pages.append(section("literatur_yorum", literature(comments["literatur"])))
    has_conditions = "kosul_tablosu" in (comments or {})
    if has_conditions:
        pages.append(section("kosullar", paper_conditions(comments["kosul_tablosu"])))
    if makale is not None:
        pages.append(section("makale", paper_setup(read_json(makale))))
    pages += routes
    closing = ""
    if not routes and "stab" not in missing:
        closing = energy(d)
        if any(r["lost"] for r in d["series"]):
            closing += figure(folder, "kayip", "Saldırı başlangıcından sonra saniye başına ortalama paket kaybı.", 77)
    pages.append(closing + section("sinirlar", limits(d, missing)))
    css = CSS + EXTRA_CSS if aodv is not None or tespit is not None or check is not None or makale is not None or has_literature or has_conditions else CSS
    html = ('<!doctype html><html lang="tr"><meta charset="utf-8">'
            '<title>Hareketli ağlarda güvenli yönlendirme</title><style>' + css + '</style><body>')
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


def require_file(path):
    if not path.is_file():
        raise ValueError(f"Eksik dosya: {path}")
    return path


def read_json(path):
    try:
        return json.loads(require_file(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Geçersiz JSON: {path}, satır {exc.lineno}") from exc


def read_comments(path):
    comments = read_json(path)
    if not isinstance(comments, dict) or any(not isinstance(v, str) for k, v in comments.items()
                                             if k not in ("literatur", "kosul_tablosu")):
        raise ValueError("--yorum bölüm kimliklerini metinlere eşlemeli")
    rows = comments.get("literatur", [])
    if not isinstance(rows, list) or not all(isinstance(row, dict) and
            all(isinstance(row.get(k), str) for k in LITERATURE) for row in rows):
        raise ValueError("--yorum literatur bir liste olmalı. Her satırda şu metinler gerekli: " + ", ".join(LITERATURE))
    data = comments.get("kosul_tablosu")
    if data is not None and not (isinstance(data, dict) and isinstance(data.get("not"), str)
                                 and isinstance(data.get("basliklar"), list) and isinstance(data.get("satirlar"), list)
                                 and all(isinstance(row, list) and len(row) == len(data["basliklar"])
                                         for row in data["satirlar"])):
        raise ValueError("--yorum kosul_tablosu için basliklar, satirlar ve not gerekli")
    return comments


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analiz", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--yorum", type=Path)
    parser.add_argument("--tespit", type=Path, metavar="DIR", help="Tespit ve karma sonuçlarının klasörü")
    parser.add_argument("--aodv", type=Path, nargs=2, metavar=("STAB.jsonl", "AODV.jsonl"),
                        help="Saldırı altındaki AODV karşılaştırması")
    parser.add_argument("--dogrulama", type=Path, help="Bağımsız doğrulamanın analiz çıktısı")
    parser.add_argument("--makale", type=Path, help="2024 makalesinin koşullarındaki testin analiz çıktısı")
    args = parser.parse_args(argv)
    if args.out.suffix.lower() != ".pdf":
        parser.error("--out bir PDF yolu olmalı")
    try:
        d = read_json(args.analiz / "sonuc.json")
        comments = read_comments(args.yorum) if args.yorum else {}
        for path in args.aodv or ():
            require_file(path)
        content = build_html(d, args.analiz, comments, tespit=args.tespit, aodv=args.aodv,
                             dogrulama=args.dogrulama, makale=args.makale)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"Rapor verisi okunamadı. {exc}")
    html = args.out.with_suffix(".html")
    html.parent.mkdir(parents=True, exist_ok=True)
    html.write_text(content, encoding="utf-8")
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
