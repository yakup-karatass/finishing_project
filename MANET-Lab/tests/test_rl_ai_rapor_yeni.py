"""Offline report checks. All inputs and outputs live in the test directory."""
import json
import re

import pytest

from experiments.rl_ai import aodv_attack, rapor, stability


def write(folder, name, data):
    path = folder / name
    if name.endswith(".jsonl"):
        text = "".join(json.dumps(row) + "\n" for row in data)
    else:
        text = json.dumps(data, ensure_ascii=False, allow_nan=False)
    path.write_text(text, encoding="utf-8")
    return path


def inputs(folder):
    rows = [dict(exp="stab", n=50, topo=201, seed=201, policy="fz", pdr=90,
                 case=case, attack=attack, apdr=value)
            for case, attack, value in (("sabit_bh", "blackhole", 62), ("sabit_yok", "none", None))]
    write(folder, "sonuc.json", stability.analyze(rows))
    return ["--analiz", str(folder), "--out", str(folder / "rapor.pdf")]


def attack_files(folder):
    stab, aodv = [], []
    for case in stability.CASES["stab"][50]:
        if case.endswith("_yok"):
            continue
        for t in (201, 202):
            base = dict(case=case, topo=t, seed=t)
            aodv.append(dict(base, policy="aodv", apdr=40 if t == 201 else 50))
            for policy, value in (("fz", 50), ("fm", 56), ("rl@1", 66), ("ai@1", 70),
                                  ("ai@2", 80), ("rl0@1", 99)):
                stab.append(dict(base, policy=policy, apdr=value))
    stab.extend([dict(case="sabit_bh", topo=203, policy="fz", apdr=99),
                 dict(case="sabit_bh", topo=201, policy="ai@3", error="eksik"),
                 dict(case="sabit_yok", topo=201, policy="aodv", apdr=None)])
    return [str(write(folder, "stab.jsonl", stab)), str(write(folder, "aodv.jsonl", aodv))]


def metric(value, n, low=None, high=None):
    return dict(değer=value, n=n, alt=value if low is None else low, üst=value if high is None else high)


def detection_files(folder, k="rl+15", bounds=(-1, 3)):
    data = {}
    for m in stability.METHODS:
        data[m] = {}
        for phase, hit, false in (("Önce", .5, .12), ("Sonra", .75, .04)):
            data[m][phase] = dict(algılayıcı="Eşik" if phase == "Önce" else "Birikim",
                                  tespit=metric(hit, 20), tümü=metric(.3, 50), yanlış=metric(false, 125),
                                  doğruluk=metric(.91, 300), dengeli=metric(.83, 160), saldırısız=metric(.02, 600),
                                  ortanca=metric(1.25, 15), yüzde_90=metric(3.75, 15))
    data["fm"]["Önce"]["ortanca"] = metric(None, 0)
    rates = {}
    for m in (*stability.METHODS, "karma"):
        low, high = bounds if m == "karma" else (0, 0)
        delta = (low + high) / 2
        rates[m] = dict(teslim=metric(72 + delta, 12, 68 + delta, 76 + delta),
                        fark=metric(delta, 12, low, high))
    data["teslim"] = dict.fromkeys(("birlikte", "sabit_gh25", "hareketli3_gh25"), rates)
    write(folder, "tespit_sonuc.json", data)
    write(folder, "tespit_ayar.json", {m: dict(h=.35, name="birikim/0.08") for m in stability.METHODS})
    write(folder, "karma_ayar.json", {"k": k})


@pytest.fixture
def render(tmp_path, monkeypatch):
    args = inputs(tmp_path)
    monkeypatch.setattr(rapor, "print_pdf", lambda html, out: None)

    def run(*extra):
        assert rapor.main([*args, *map(str, extra)]) == 0
        return (tmp_path / "rapor.html").read_text(encoding="utf-8")
    return run


def section(html, key):
    return html.split(f'<section id="{key}">')[1].split("</section>")[0]


def test_optional_pages_and_comments(tmp_path, render):
    original = render()
    for key in ("aodv", "tespit_yeni", "hafif", "literatur_yorum"):
        assert f'id="{key}"' not in original
    clean = "Saldırısız deneylerde karşılaştırma için kullanılır."
    assert clean in original
    detection_files(tmp_path)
    comments = {key: f"<{key}>" for key in ("aodv", "tespit_yeni", "hafif", "literatur_yorum")}
    comments["literatur"] = [dict(calisma="A & B", yontem="D < E", ortam="Sabit", sonuc="Sonuç metni",
                                   bizimle_fark="Ölçüm farkı")]
    review = write(tmp_path, "yorum.json", comments)
    html = render("--tespit", tmp_path, "--aodv", *attack_files(tmp_path), "--yorum", review)
    assert html.count("<article>") == original.count("<article>") + 4 == html.count("Sayfa ")
    assert section(html, "sonuc") == section(original, "sonuc")
    assert clean not in html and "Saldırılı ve saldırısız" in html
    assert "\u2014" not in html
    for key in ("aodv", "tespit_yeni", "hafif", "literatur_yorum"):
        body = section(html, key)
        assert f"&lt;{key}&gt;" in body
        if key != "literatur_yorum":
            for name in ("Yalnız Fuzzy", "Eski Fuzzy-MAPPO", "Fuzzy-MAPPO", "Hafızalı Fuzzy-MAPPO"):
                assert f">{name}<" in body
    lit = section(html, "literatur_yorum")
    assert lit.index("bire bir karşılaştırılamaz") < lit.index("<table")
    assert all(v in lit for v in ("A &amp; B", "D &lt; E", "Sabit", "Sonuç metni", "Ölçüm farkı"))
    assert render("--yorum", write(tmp_path, "yorum.json", {"literatur_yorum": "Yok"})) == original


def test_aodv_uses_paired_intervals(tmp_path, render, monkeypatch):
    paths = attack_files(tmp_path)
    compare = aodv_attack.compare
    calls = []

    def spy(rows, reference):
        calls.append({r["policy"] for r in rows})
        return compare(rows, reference)

    monkeypatch.setattr(aodv_attack, "compare", spy)
    page = section(render("--aodv", *paths), "aodv")
    assert calls == [{"fz", "fm", "rl@1", "ai@1", "ai@2"}]
    assert "AODV saldırı altında" in page and "Sahte rota yanıtı" in page and "seçime girmez" in page
    assert "45,00\n[40,00 / 50,00]" in page and "75,00\n[75,00 / 75,00]" in page
    assert "30,00 (2)\n[25,00 / 35,00]" in page and "99,00" not in page
    assert page.count("3 m/s · gri delik %25") == 2 and "Tümü" in page
    write(tmp_path, "stab.jsonl", [dict(case="sabit_bh", topo=201, policy="fz", apdr=41),
                                  dict(case="sabit_gh25", topo=202, policy="fm", apdr=52)])
    partial = section(render("--aodv", *paths), "aodv")
    assert "1,00 (1)" in partial and "2,00 (1)" in partial


def test_detection_units_counts_and_chart(tmp_path, render):
    detection_files(tmp_path)
    html = render("--tespit", tmp_path)
    page = section(html, "tespit_yeni")
    assert page.count("<figure>") == 1 and page.count("<circle ") == 16
    for text in ("Saldırgan tespiti", "Önce", "Sonra", "50,00 (20)", "75,00 (20)", "30,00 (50)",
                 "12,00 (125)", "4,00 (125)", "91,00 (300)", "83,00 (160)", "1,25 (15)", "3,75 (15)",
                 "– (0)", "Birikim (0,35)", "20000+", "21000+", "301–312", "bir kez", "pasif gözlemle"):
        assert text in page
    assert "Saldırısız deneylerde karşılaştırma" in html


@pytest.mark.parametrize("k, bounds, result, base", [
    ("fz+5", (1, 3), "üstün", "Yalnız Fuzzy"),
    ("rl+15", (-4, -2), "geride", "Fuzzy-MAPPO"),
    ("ai+5", (0, 2), "fark kanıtlanmadı", "Hafızalı Fuzzy-MAPPO"),
    (0, (-2, 0), "fark kanıtlanmadı", None),
    (.85, (-1, 3), "fark kanıtlanmadı", None),
    (1, (.001, .003), "üstün", None),
])
def test_hybrid_follows_settings_and_difference(tmp_path, render, k, bounds, result, base):
    detection_files(tmp_path, k, bounds)
    page = section(render("--tespit", tmp_path), "hafif")
    assert "Hafif grayhole (%25)" in page and "ana seçimi değiştirmez" in page
    assert f"{result}.</strong>" in page
    assert "72,00 [68,00 / 76,00]" in page
    rows = re.findall(r"<tr><td>Karma</td>(.*?)</tr>", page)
    assert len(rows) == 3
    assert all(f"[{rapor.num(bounds[0])} / {rapor.num(bounds[1])}]" in row and result in row for row in rows)
    if base:
        assert f"({k}), {base}" in page and "10 saniye" in page and "Başka bir komşu" in page
    else:
        assert f"k = {rapor.num(k)}" in page and "k = 0" in page and "k = 1" in page and "10 saniye" not in page


@pytest.mark.parametrize("name", ["tespit_sonuc.json", "tespit_ayar.json", "karma_ayar.json", "aodv.jsonl", "stab.jsonl"])
def test_missing_input_names_file(tmp_path, render, name, capsys):
    detection_files(tmp_path)
    paths = attack_files(tmp_path)
    (tmp_path / name).unlink()
    with pytest.raises(SystemExit):
        render("--tespit", tmp_path, "--aodv", *paths)
    err = capsys.readouterr().err
    assert "Eksik dosya" in err and name in err and not (tmp_path / "rapor.html").exists()


@pytest.mark.parametrize("comments", [{"literatur": "yazı"}, {"literatur": [{}]}, {"hafif": []}])
def test_invalid_review(tmp_path, render, comments, capsys):
    with pytest.raises(SystemExit):
        render("--yorum", write(tmp_path, "yorum.json", comments))
    assert "--yorum" in capsys.readouterr().err


def check_file(folder, low=.8, complete=True):
    def ci(value, low, high):
        return dict(value=value, low=low, high=high)

    block = dict(teslim={"fz": ci(63, 58, 68), "rl@3": ci(64, 59, 69), "ai@1": ci(68, 63, 72)},
                 fark={"ai-rl": ci(3.7, low, 6.4), "ai-fz": ci(-4.5, -8, -1), "rl-fz": ci(.8, -1.6, 3.6)}, onde=17)
    decision = "eksik" if not complete else "ai" if low > 0 else "rl"
    return write(folder, "dogrulama_sonuc.json",
                 dict(yerlesim=24, tam=complete, karar=decision, hepsi=block, sabit_bh=block))


@pytest.mark.parametrize("low, complete, winner", [(.8, True, "ai"), (-.8, True, "rl"), (.8, False, None)])
def test_confirmation_decides_only_when_complete(tmp_path, render, low, complete, winner):
    html = render("--dogrulama", check_file(tmp_path, low, complete))
    page, first = section(html, "dogrulama"), section(html, "sonuc")
    assert "24 yerleşimin 17 tanesinde" in page and "Sabit · kara delik" in page
    assert ("Önde" if low > 0 else "Fark gösterilemedi") in page and "Geride" in page
    assert ("Doğrulama eksik" in page) is not complete
    if winner:
        assert f"Son öneri: {stability.NAMES[winner]}" in first and "İlk seçim: " in first
        assert f"sonucu: <strong>{stability.NAMES[winner]}" in page
    else:
        assert "Son öneri" not in first and "Seçilen yöntem" in first and "Karar değişmedi" in page


def test_paper_conditions(tmp_path, render, capsys):
    data = dict(basliklar=["Koşul", "Biz"], satirlar=[["Menzil", "80 m"]], **{"not": "A < B"})
    page = section(render("--yorum", write(tmp_path, "yorum.json", {"kosul_tablosu": data})), "kosullar")
    assert "Menzil" in page and "80 m" in page and "A &lt; B" in page
    data["satirlar"] = [["Menzil"]]
    with pytest.raises(SystemExit):
        render("--yorum", write(tmp_path, "yorum.json", {"kosul_tablosu": data}))
    assert "kosul_tablosu" in capsys.readouterr().err


def test_fuzzy_contribution_table_names_a_negative_effect(tmp_path):
    inputs(tmp_path); d = json.loads((tmp_path / "sonuc.json").read_text(encoding="utf-8"))
    delta = lambda v, lo, hi: dict(value=v, low=lo, high=hi, topologies=12)
    effects = [dict(effect="Bulanık katkı", case="Tümü", pairs=24, delta=delta(-4.8, -7.9, -1.8)),
               dict(effect="Bulanık katkı", case="sabit_bh", pairs=12, delta=delta(-15.5, -25.2, -4.7)),
               dict(effect="Bulanık katkı", case="sabit_gh25", pairs=12, delta=delta(-0.5, -5.6, 4.7)),
               dict(effect="Bulanık katkı", case="sabit_gh50", pairs=0, delta=None)]
    html = rapor.stability(dict(d, effects=effects))
    assert "Kapalıyken daha iyi" in html and "Fark gösterilemedi" in html and "gri delik %50</" not in html.split("Bulanık katkı (puan)")[1]
