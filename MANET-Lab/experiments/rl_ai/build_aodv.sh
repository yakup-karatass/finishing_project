#!/usr/bin/env bash
# Separate program for AODV under blackhole/grayhole. Built OUTSIDE the ns-3 tree, so the binaries used by the running tests stay untouched.
set -e
NS=~/tools/ns-3.47; D=~/tools/manetaodv; OUT=$D/ns3.47-manet-ipc-default
mkdir -p "$D/src"; cp $NS/scratch/manetlab/* "$D/src/"
python3 - "$D/src" <<'PY'
import sys
from pathlib import Path
d = Path(sys.argv[1])

def patch(name, *pairs):
    f = d / name; t = f.read_text()
    for old, new in pairs:
        assert t.count(old) == 1, (name, t.count(old), old)
        t = t.replace(old, new)
    f.write_text(t)

patch("manet-security.h", ('if (m_type != "none" && !customRouting)',
      'if (m_type != "none" && !customRouting && simulation.value("algorithm_id", std::string()) != "aodv")'))
# Sits above AODV in the routing list. Local delivery happens before it; it only swallows transit data at attackers.
(d / "manet-attack-filter.h").write_text('''#pragma once
#include "ns3/internet-module.h"
#include <functional>

class ManetAttackFilter : public ns3::Ipv4RoutingProtocol
{
public:
    std::function<bool(ns3::Ptr<const ns3::Packet>, const ns3::Ipv4Header&)> drop;

    ns3::Ptr<ns3::Ipv4Route> RouteOutput(ns3::Ptr<ns3::Packet>, const ns3::Ipv4Header&, ns3::Ptr<ns3::NetDevice>,
                                         ns3::Socket::SocketErrno& error) override
    {
        error = ns3::Socket::ERROR_NOROUTETOHOST;
        return nullptr;
    }
    bool RouteInput(ns3::Ptr<const ns3::Packet> packet, const ns3::Ipv4Header& header, ns3::Ptr<const ns3::NetDevice> device,
                    const UnicastForwardCallback&, const MulticastForwardCallback&, const LocalDeliverCallback&,
                    const ErrorCallback&) override
    {
        if (m_ipv4->IsDestinationAddress(header.GetDestination(), m_ipv4->GetInterfaceForDevice(device))) return false;
        return drop && drop(packet, header);
    }
    void NotifyInterfaceUp(uint32_t) override {}
    void NotifyInterfaceDown(uint32_t) override {}
    void NotifyAddAddress(uint32_t, ns3::Ipv4InterfaceAddress) override {}
    void NotifyRemoveAddress(uint32_t, ns3::Ipv4InterfaceAddress) override {}
    void SetIpv4(ns3::Ptr<ns3::Ipv4> ipv4) override { m_ipv4 = ipv4; }
    void PrintRoutingTable(ns3::Ptr<ns3::OutputStreamWrapper>, ns3::Time::Unit) const override {}

private:
    ns3::Ptr<ns3::Ipv4> m_ipv4;
};
''')
patch("manet-network.h", ('#include "manet-security.h"\n', '#include "manet-security.h"\n#include "manet-attack-filter.h"\n'),
      ('''            if (!customRouting)
            {
                continue;
            }

            auto stack =''', '''            if (!customRouting)
            {
                auto list = DynamicCast<Ipv4ListRouting>(nodes.Get(i)->GetObject<Ipv4>()->GetRoutingProtocol());
                if (!list) throw std::runtime_error("AODV routing list not found");
                auto filter = CreateObject<ManetAttackFilter>();
                filter->drop = [this, nodeId](Ptr<const Packet> packet, const Ipv4Header& header) {
                    if (!security.ShouldDrop(nodeId, packet, header)) return false;
                    accounting.Record(packet, ManetPacketAccounting::SECURITY_DROP);
                    TraceApplicationPacket(packet, "security_drop");
                    return true;
                };
                list->AddRoutingProtocol(filter, 20);
                continue;
            }

            auto stack ='''))
PY
python3 - "$NS" "$D" "$OUT" <<'PY'
import json, shlex, subprocess, sys
ns, d, out = sys.argv[1:]
entry = next(e for e in json.load(open(f"{ns}/cmake-cache/compile_commands.json")) if e["file"].endswith("/scratch/manetlab/manet-ipc.cc"))
cmd = shlex.split(entry["command"]); cmd[cmd.index("-o") + 1] = f"{d}/manet-ipc.o"
cmd = [f"{d}/src/manet-ipc.cc" if c == entry["file"] else c.replace(f"{ns}/scratch/manetlab", f"{d}/src") for c in cmd]
subprocess.run(["nice", *cmd], cwd=entry["directory"], check=True)
libs = [f"-lns3.47-{m}-default" for m in "antenna aodv applications bridge buildings core energy flow-monitor internet internet-apps mobility network olsr propagation spectrum stats traffic-control wifi".split()]
subprocess.run(["g++", f"{d}/manet-ipc.o", "-o", out, f"-L{ns}/build/lib", f"-Wl,-rpath,{ns}/build/lib", *libs, "-pthread"], check=True)
PY
ls -la "$OUT"
