#!/usr/bin/env bash
# Held-out test. Layouts 701+ are opened only after the models are final. son_test.sh FIRST COUNT POLICIES [CASES]; continues after an interruption.
Y="$(dirname "$(readlink -f "$0")")"
mkdir -p ~/yayin/hepsi; ln -sfn ~/stab/models/* ~/yayin/model/*_[0-9] ~/yayin/hepsi/
for i in 1 2; do bash "$Y/kos.sh" 6200 tavan.py --models ~/yayin/hepsi --out ~/yayin/son.jsonl --first $1 --layouts $2 --workers ${WORKERS:-8} --policies $3 \
  --cases ${4:-sabit_bh,sabit_gh25,hareketli3_bh,hareketli3_gh25,sabit_yok,hareketli3_yok} 2>&1 | grep -v "IPC ERROR" | tail -5; done
