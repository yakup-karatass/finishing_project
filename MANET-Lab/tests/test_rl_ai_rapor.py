"""Report tests use analysis output only. Browser processes are simulated."""
import json
from pathlib import Path
import subprocess

import pytest

from experiments.rl_ai import rapor as r, stability as s


SAMPLE = Path(__file__).resolve().parent / "fixtures" / "rl_ai"


def trial(scores, losses=None):
    rows = []
    for policy, values in scores.items():
        for t, value in enumerate(values):
            base = dict(exp="stab", n=50, topo=t, seed=t, policy=policy)
            rows.append(dict(base, case="sabit_bh", attack="blackhole", apdr=value, pdr=value))
            rows.append(dict(base, case="sabit_yok", attack="none", apdr=None,
                             pdr=90 - (losses or {}).get(policy, 0)))
    return s.analyze(rows)


@pytest.mark.parametrize("winner", s.METHODS)
def test_reports_actual_selection(winner, tmp_path):
    d = trial({p: [80, 84] if p.split("@")[0] == winner else [65, 66]
               for p in ("fz", "fm", "rl@2", "ai@3")})
    html = r.build_html(d, tmp_path)
    assert f"Seçilen yöntem: {s.NAMES[winner]}" in html
    assert "%82,00" in html and "sıfırı dışlıyor" in html
    assert 'id="uzun"' not in html and 'id="olcek"' not in html and 'id="gecikme"' not in html
    assert "Yapay gecikme, Uzun rota, Ölçek" in html
    assert "Bulanık girdilerin katkısı için eşleşmiş kontrol yok" in html


def test_zero_endpoint_and_failed_precondition(tmp_path):
    d = trial({"fz": [50, 50], "fm": [50, 60], "ai@1": [99, 99]}, {"ai@1": 2})
    html = r.build_html(d, tmp_path)
    assert "Seçilen yöntem: Yalnız Fuzzy" in html
    assert "Fark gösterilemedi" in html and "daha basit" in html and "daha iyi" not in html
    assert "Geçmedi" in html and "99,00" in html
    single = trial({"fz": [50], "ai@1": [80]}, {"ai@1": 2})
    assert "Yalnız bu aday" in r.build_html(single, tmp_path)
    assert "Seçim yapılamadı" in r.build_html(trial({"fm": [50]}), tmp_path)


def test_no_stab_or_other_suites(tmp_path):
    html = r.build_html(s.analyze([]), tmp_path)
    for section in ("stabilite", "hareket", "tespit", "gecikme", "uzun", "olcek"):
        assert f'id="{section}"' not in html
    assert "Stabilite, Yapay gecikme, Uzun rota, Ölçek" in html
    assert "Seçim yapılamadı" in html


def test_sample_cli_and_review(tmp_path, monkeypatch):
    output = tmp_path / "alt dizin" / "rapor.pdf"
    review = tmp_path / "yorum.json"
    review.write_text(json.dumps({"sonuc": "Ön kontrol <script>", "uzun": "olmamalı"}), encoding="utf-8")
    monkeypatch.setattr(r, "BROWSERS", [])
    assert r.main(["--analiz", str(SAMPLE), "--out", str(output), "--yorum", str(review)]) == 1
    html = output.with_suffix(".html").read_text(encoding="utf-8")
    assert "Seçilen yöntem: Hafızalı Fuzzy-MAPPO (AI)" in html and "%57,46" in html
    assert "Tek yerleşim" in html and "Ön kontrol &lt;script&gt;" in html and "olmamalı" not in html
    assert "Hazırlayan:</p>" in html and "PDR ve enerji değerlendirme çıktılarıdır" in html
    assert "Öğrenme" in html and "Bulanık katkı" in html and "26,34" in html
    assert "1,30 s" in html and "1,40 s" in html and "4,35" in html
    assert "data:image/png;base64," in html and "file:" not in html and "<svg" in html
    assert "Uzun rota, Ölçek" in html and 'id="uzun"' not in html
    assert 6 <= html.count("<article>") == html.count("Sayfa ") <= 9
    assert "size: A4" in html and "@" not in html.split("<body>")[1]


def test_full_suites_missing_median_and_zero_effect(tmp_path):
    d = json.loads((SAMPLE / "sonuc.json").read_text(encoding="utf-8"))
    d["absent"] = []
    d["escape"][0]["median"] = None
    for e in d["effects"]:
        e["delta"]["low"] = 0
    for exp in ("uzun", "olcek"):
        d[exp] = [dict(n=100, case=exp + "_bh", method="fz", apdr={"value": 72.1},
                       path_len={"value": 11.3})]
    html = r.build_html(d, SAMPLE, {"uzun": "Köşeden köşeye ölçüm."})
    assert "Ulaşılmadı" in html and "Fark gösterilemedi" in html
    assert "Köşeden köşeye ölçüm." in html and "72,1 / 11,3" in html
    assert 'id="uzun"' in html and 'id="olcek"' in html and "Sonucu olmayan" not in html
    assert 6 <= html.count("<article>") <= 11  # long routes and scale have their own pages


def test_print_falls_back_to_edge(tmp_path, monkeypatch):
    browsers = [tmp_path / name for name in ("chrome.exe", "msedge.exe")]
    for browser in browsers:
        browser.touch()
    calls = []

    def run(cmd, **kwargs):
        calls.append(Path(cmd[0]))
        assert "--headless" in cmd and "--no-pdf-header-footer" in cmd
        if len(calls) == 1:
            raise subprocess.CalledProcessError(1, cmd)
        pdf = next(arg.split("=", 1)[1] for arg in cmd if arg.startswith("--print-to-pdf="))
        Path(pdf).write_bytes(b"%PDF-test")

    monkeypatch.setattr(r, "BROWSERS", browsers)
    monkeypatch.setattr(r.subprocess, "run", run)
    output = tmp_path / "test.pdf"
    r.print_pdf(tmp_path / "test.html", output)
    assert calls == browsers and output.read_bytes() == b"%PDF-test"


def test_memory_model_section_matches_the_code():
    from experiments.rl_ai import policies, rapor
    assert rapor.GRU_PARAMS == policies.n_params(policies.init_params("ai", 0))
    assert rapor.ANFIS_PARAMS == policies.n_params(policies.init_params("rl", 0))
    text = rapor.memory_model()
    assert f"{policies.F} girdi" in text and f"{policies.H} sayı" in text
    assert str(policies.TICK_S).replace(".", ",") + " s" in text
