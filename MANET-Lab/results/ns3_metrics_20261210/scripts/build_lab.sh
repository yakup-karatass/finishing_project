#!/usr/bin/env bash
# Builds a SEPARATE instrumented copy (scratch/manetlab); the project's own binary is untouched.
set -e
NS=~/tools/ns-3.47; D=$NS/scratch/manetlab
mkdir -p $D; cp ~/projects/MANET-Lab/simulators/ns3/cpp/*.h ~/projects/MANET-Lab/simulators/ns3/cpp/manet-ipc.cc $D/
cd $D
sed -i "s/1024 \* 1024;/64 * 1024 * 1024;/" manet-ipc.cc
python3 - <<'P'
p='manet-discovery.h'; s=open(p).read()
def rep(a,b):
    global s
    assert a in s,a
    s=s.replace(a,b,1)
rep('static constexpr double HELLO_INTERVAL = 1.0;','static double LabEnv(const char* k,double d){const char* v=std::getenv(k);return v?std::atof(v):d;}\n    inline static const double HELLO_INTERVAL = LabEnv("LAB_HELLO_INTERVAL",1.0);')
rep('static constexpr double NEIGHBOR_TIMEOUT = 3.5;','inline static const double NEIGHBOR_TIMEOUT = 3.5*std::max(1.0,HELLO_INTERVAL);')
rep('std::string serialized = message.dump();','{const int pad=(int)LabEnv("LAB_HELLO_PAD",0); if(pad>0) message["pad"]=std::string(pad,\'x\');}\n        std::string serialized = message.dump();')
s='#include <cstdlib>\n'+s if '#pragma once' not in s else s.replace('#pragma once','#pragma once\n#include <cstdlib>\n#include <string>\n#include <algorithm>',1)
open(p,'w').write(s)
p='manet-resources.h'; s=open(p).read()
rep('m_radios.emplace(id, radio);','m_radios.emplace(id, radio);\n            {const char* v=std::getenv(("LAB_ENERGY_"+std::to_string(id)).c_str()); if(v) m_sources.at(id)->SetInitialEnergy(std::atof(v));}')
s=s.replace('#pragma once','#pragma once\n#include <cstdlib>\n#include <string>',1)
open(p,'w').write(s)
P
cd $NS && ./ns3 build 2>&1 | tail -8; ls build/scratch build/scratch/manetlab 2>/dev/null
