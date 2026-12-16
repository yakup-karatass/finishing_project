#!/usr/bin/env bash
# Separate ns-3 binary for edge-to-edge routes: 64-node paths, 40 s route age. The other binaries stay untouched.
set -e
NS=~/tools/ns-3.47; D=$NS/scratch/manetlong
rm -rf "$D"; cp -r $NS/scratch/manetlab "$D"; cd "$D"
sed -i 's/MAX_PATH_NODES = 16;/MAX_PATH_NODES = 64;/; s/ORIGIN_TIMEOUT_S = 12.0;/ORIGIN_TIMEOUT_S = 40.0;/' manet-destination-advertisements.h
grep -n 'MAX_PATH_NODES = \|ORIGIN_TIMEOUT_S = ' manet-destination-advertisements.h
sha256sum $NS/build/scratch/manetlab/ns3.47-manet-ipc-default
cd $NS && ./ns3 build > ~/build_long.log 2>&1 || tail -15 ~/build_long.log
ls -la build/scratch/manetlong/; sha256sum build/scratch/manetlab/ns3.47-manet-ipc-default
