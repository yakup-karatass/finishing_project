cd /mnt/c/Users/krtsy/Desktop/bitirme_test/MANET-Lab
export KURT_EXE=$HOME/tools/manetkurtarma3/ns3.47-manet-ipc-default
for i in 1 2 3; do bash experiments/yayin/kos.sh 2600 tavan.py --models ~/yayin/hepsi --out ~/yayin/gec.jsonl --first 611 --layouts 4 --workers 1 \
  --policies kurt:rl@3+t10+f20+k2,kurt:rl@3+g40,kurt:rl@3+t10+f20+k2+g40,kurt:rl@3+k2,kurt:rl@3+f30+k2 \
  --cases hareketli3_bh,hareketli3_gh25,hareketli3_yok,sabit_bh > ~/yayin/gec.log 2>&1; grep -v "IPC ERROR" ~/yayin/gec.log | tail -3; done
echo BITTI; wc -l ~/yayin/gec.jsonl
