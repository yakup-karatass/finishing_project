# BM495 dönem sonu raporu taslağı: üretim betikleri

- `veri.py`: Kural 6 ham verisinden (801-818) vaka ortalamalarını `k6.json` olarak çıkarır.
- `yap.py`: raporu HTML olarak üretir. Kapakta öğrenci numarası yoktur; teslim sürümünde elle eklenir.
- `r.swift`: PDF sayfalarını PNG olarak çizer (görsel kontrol için).

```
python3 veri.py ../../MANET-Lab/results/kural6_801_20261227/kural6_801.jsonl k6.json
python3 yap.py k6.json ../../MANET-Lab/results/kural6_801_20261227/ozet.txt ../BM495_Donem_Sonu_Raporu_Taslak.html
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --no-pdf-header-footer \
  --print-to-pdf=../BM495_Donem_Sonu_Raporu_Taslak.pdf ../BM495_Donem_Sonu_Raporu_Taslak.html
```

Sarı işaretli alanlar doldurulmayı ya da doğrulanmayı bekler. Sayfa numarası yoktur; son sürüm Word üzerinden çıkarılır.
