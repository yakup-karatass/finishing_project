#!/usr/bin/env bash
# Separate simulator program with loss recovery. Built outside the ns-3 tree; without a "recovery" field it behaves as before.
set -e
NS=~/tools/ns-3.47; D=${KURT_DIR:-~/tools/manetkurtarma}; OUT=$D/ns3.47-manet-ipc-default; H="$(dirname "$(readlink -f "$0")")"
mkdir -p "$D/src"; cp $NS/scratch/manetlab/* "$D/src/"; cp "$H/manet-recovery.h" "$D/src/"
# KURT_SALDIRI=1: extended attack model (sinkhole, onoff, tamper, flood, jam, mixed); old types unchanged
if [ "${KURT_SALDIRI:-0}" = 1 ]; then cp "$H/manet-security.h" "$D/src/"; fi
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

import re
f = d / "manet-telemetry.h"; t = f.read_text()
t = t.replace("#pragma once\n", '#pragma once\n#include "manet-recovery.h"\n', 1)
a = "    ManetForwardingEvidence forwardingEvidence;\n"; assert t.count(a) == 1
t = t.replace(a, a + "public:\n    ManetRecovery* recovery = nullptr;\nprivate:\n")
t, n = re.subn(r"(void OnAckedMpdu\([^{]*\{)", r"""\1
        if (self->recovery && mpdu && mpdu->GetHeader().IsData() && !mpdu->GetHeader().GetAddr1().IsGroup())
        {
            const auto to = self->addressToNode.find(mpdu->GetHeader().GetAddr1());
            if (to != self->addressToNode.end()) self->recovery->OnAcked(nodeId, to->second, mpdu->GetPacket());
        }""", t); assert n == 1
t, n = re.subn(r"(void OnDroppedMpdu\([^{]*\{)", r"""\1
        if (self->recovery && mpdu && mpdu->GetHeader().IsData() && !mpdu->GetHeader().GetAddr1().IsGroup())
        {
            const auto to = self->addressToNode.find(mpdu->GetHeader().GetAddr1());
            if (to != self->addressToNode.end())
            {
                // The MAC is still inside its own drop handling: continue right after it.
                const uint32_t next = to->second; auto frame = mpdu->GetPacket()->Copy(); auto* r = self->recovery;
                Simulator::ScheduleNow([r, nodeId, next, frame]() { r->OnLinkLoss(nodeId, next, frame); });
                if (reason == WIFI_MAC_DROP_REACHED_RETRY_LIMIT && r->Purge())
                {
                    auto device = self->wifiDevices.at(nodeId); const auto id = WifiMacQueueContainer::GetQueueId(mpdu);
                    Simulator::ScheduleNow([r, nodeId, next, device, id]() {
                        auto q = device->GetMac()->GetTxop()->GetWifiMacQueue();
                        std::vector<Ptr<WifiMpdu>> out;
                        for (auto m = q->PeekByQueueId(id); m; m = q->PeekByQueueId(id, m))
                            if (!m->IsInFlight() && r->Handles(nodeId, m->GetPacket())) out.push_back(m);
                        for (auto& m : out) { auto f = m->GetPacket()->Copy(); q->Remove(m); r->CountPurged(); r->OnLinkLoss(nodeId, next, f); }
                    });
                }
            }
        }""", t); assert n == 1
t, n = re.subn(r"(self->forwardingEvidence\.Overhear\()", r"if (self->recovery) self->recovery->OnOverhear(receiverId, sourceId, tag.packetId);\n            \1", t); assert n == 1
t, n = re.subn(r"(        if \(sourceId != receiverId && !header\.GetAddr1\(\)\.IsGroup\(\) &&)", r"""        if (self->recovery && packet->PeekPacketTag(tag) && header.GetAddr1() == Mac48Address::ConvertFrom(
                self->wifiDevices.at(receiverId)->GetAddress()))
            self->recovery->OnReceive(receiverId, sourceId, tag.packetId);
\1""", t); assert n == 1
f.write_text(t)

patch("manet-network.h",
 ('                if (!security.ShouldDrop(nodeId, packet, header)) return false;\n',
  '                if (!security.ShouldDrop(nodeId, packet, header)) return recovery.OnTransit(nodeId, packet, header);\n'))
f = d / "manet-network.h"; t = f.read_text()
a = "    std::vector<CustomFlow> customFlows;\n"; assert t.count(a) == 1
t = t.replace(a, a + "    ManetRecovery recovery;\n")
a = "    // ROUTING SNAPSHOT\n"; assert t.count(a) == 1
i = t.rindex("\n", 0, t.rindex("// ====", 0, t.index(a)))
t = t[:i] + """
    json SetRecovery(const json& plans)
    {
        if (!recovery.send)
        {
            recovery.send = [this](uint32_t node, uint32_t next, Ptr<Packet> packet, const Ipv4Header& header) {
                if (!nodeIndex.count(next) || !IsActiveNeighbor(node, next)) return false;
                auto stack = nodes.Get(nodeIndex.at(node))->GetObject<Ipv4>();
                const auto index = interfaceIndexes.at(node);
                auto route = Create<Ipv4Route>();
                route->SetDestination(header.GetDestination());
                route->SetSource(header.GetSource());
                route->SetGateway(GetNodeAddress(next));
                route->SetOutputDevice(stack->GetNetDevice(index));
                stack->SendWithHeader(packet, header, route);
                return true;
            };
            telemetry.recovery = &recovery;
        }
        recovery.SetPlans(plans);
        return recovery.Snapshot();
    }
""" + t[i:]
# Delay distribution of delivered packets (5 ms bins, last bin = 2 s or more): on-time delivery and percentiles.
a = "    long double applicationDelayNs = 0;\n"; assert t.count(a) == 1
t = t.replace(a, a + "    std::vector<uint64_t> delayHist = std::vector<uint64_t>(401, 0);\n"
              "    std::vector<uint64_t> delayHistRec = std::vector<uint64_t>(401, 0); // delivered after at least one recovery send\n"
              "    std::vector<uint64_t> recSends = std::vector<uint64_t>(9, 0);       // [0..7]: recovered, budget left on arrival; [8]: never recovered\n")
a = "            applicationDelayNs += Simulator::Now().GetNanoSeconds() - tag.sentNs;\n"; assert t.count(a) == 1
t = t.replace(a, a + "            { const double ms = (Simulator::Now().GetNanoSeconds() - tag.sentNs) / 1e6;\n"
              "              ++delayHist[std::min<size_t>(400, static_cast<size_t>(ms / 5))];\n"
              "              ManetBudgetTag b; const bool rec = packet->PeekPacketTag(b);\n"
              "              if (rec) ++delayHistRec[std::min<size_t>(400, static_cast<size_t>(ms / 5))];\n"
              "              ++recSends[rec ? std::min<size_t>(7, b.left) : 8]; }\n")
a = "        metrics.update(telemetry.GetQueueMetrics());\n"; assert t.count(a) == 1
t, n = re.subn(r'("max_queue_packets",\s*100u\s*\);)', r"""\1
        // dot11ShortRetryLimit: 0 keeps the ns-3 default of 7 attempts
        if (const uint32_t macRetry = network.value("mac_retry", 0u))
            for (uint32_t i = 0; i < devices.GetN(); ++i)
                DynamicCast<WifiNetDevice>(devices.Get(i))->GetMac()->SetFrameRetryLimit(macRetry);""", t); assert n == 1
t = t.replace(a, a + "        metrics[\"delay_hist\"] = delayHist;\n        metrics[\"delay_hist_rec\"] = delayHistRec;\n        metrics[\"rec_sends\"] = recSends;\n")
f.write_text(t)
import os
if os.environ.get("KURT_SALDIRI") == "1":
    patch("manet-discovery.h",
     ("    std::set<uint32_t> advertisedDestinations;\n",
      "    std::set<uint32_t> advertisedDestinations;\npublic:\n    std::function<bool(uint32_t)> lies; // sinkhole attack hook\n"
      "    std::function<bool(uint32_t, uint32_t)> distrust; // defence: (self, neighbour) shown dropping by self's own evidence\n"
      "    bool Distrusts(uint32_t self, const std::vector<uint32_t>& path) const\n"
      "    { return distrust && std::any_of(path.begin(), path.end(), [&](uint32_t x) { return distrust(self, x); }); }\n"
      "    json FilterRoutes(uint32_t self, uint32_t neighbor, const json& routes) const\n"
      "    {\n"
      "        json kept = json::array();\n"
      "        if (distrust && distrust(self, neighbor)) return kept;\n"
      "        for (const auto& r : routes)\n"
      "            if (!r.contains(\"path\") || !Distrusts(self, r.at(\"path\").get<std::vector<uint32_t>>())) kept.push_back(r);\n"
      "        return kept;\n"
      "    }\n"
      "private:\n"),
     ("            if (!IsActive(neighbor)) continue;\n            for (const auto& [destination, route] : neighbor.destinationRoutes)\n            {\n                if (ManetDestinationAdvertisements::Fresh(route, now))\n",
      "            if (!IsActive(neighbor)) continue;\n            if (distrust && distrust(state.nodeId, id)) continue; // do not pass on a suspect's claims\n"
      "            for (const auto& [destination, route] : neighbor.destinationRoutes)\n            {\n"
      "                if (ManetDestinationAdvertisements::Fresh(route, now) && !Distrusts(state.nodeId, route.path))\n"),
     ("            result.push_back(\n                NeighborToJson(neighbor)\n            );\n",
      "            auto entry = NeighborToJson(neighbor);\n"
      "            if (distrust) entry[\"destination_routes\"] = FilterRoutes(nodeId, neighborId, entry[\"destination_routes\"]);\n"
      "            result.push_back(entry);\n"),
     ("        return ManetDestinationAdvertisements::Serialize(best, now);\n",
      "        if (lies && lies(state.nodeId))  // false one-hop route to every destination\n"
      "            for (uint32_t d : advertisedDestinations)\n"
      "                if (d != state.nodeId) best.insert_or_assign(d, ManetDestinationAdvertisements::Route{{state.nodeId, d}, now});\n"
      "        return ManetDestinationAdvertisements::Serialize(best, now);\n"))
    patch("manet-telemetry.h",
     ("            if (self->recovery) self->recovery->OnOverhear(receiverId, sourceId, tag.packetId);\n"
      "            self->forwardingEvidence.Overhear(\n                receiverId, sourceId, tag.packetId, Simulator::Now().GetSeconds());",
      "            // watchdog: a forwarding with a payload other than the kept copy is no proof of honest forwarding\n"
      "            if (!(self->recovery && self->recovery->OnTampered(receiverId, sourceId, packet)))\n"
      "            {\n"
      "            if (self->recovery) self->recovery->OnOverhear(receiverId, sourceId, tag.packetId);\n"
      "            self->forwardingEvidence.Overhear(\n                receiverId, sourceId, tag.packetId, Simulator::Now().GetSeconds());\n"
      "            }"))
    patch("manet-network.h",
     ("                discovery.ConfigureDestinationAdvertisements(std::move(advertised));\n",
      "                discovery.ConfigureDestinationAdvertisements(std::move(advertised));\n"
      "                discovery.lies = [this](uint32_t id) { return security.Lies(id); };\n"
      "                discovery.distrust = [this](uint32_t a, uint32_t n) { return recovery.Suspect(a, n); };\n"),
     ("        monitor = flowHelper.InstallAll();",
      "        security.InstallFlood([this](uint32_t id) { return nodes.Get(nodeIndex.at(id)); });\n        monitor = flowHelper.InstallAll();"),
     ("    void OnApplicationReceive(Ptr<const Packet> packet, const Address&)\n    {\n",
      "    void OnApplicationReceive(Ptr<const Packet> packet, const Address&)\n    {\n"
      "        if (ManetSecurity::Tampered(packet))  // integrity check at the destination\n"
      "        {\n"
      "            if (accounting.Record(packet, ManetPacketAccounting::SECURITY_DROP)) TraceApplicationPacket(packet, \"tampered\");\n"
      "            return;\n"
      "        }\n"))
import os
if os.environ.get("KURT_QOS") == "1":  # 802.11e EDCA: four access categories instead of one DCF queue
    f = d / "manet-network.h"; t = f.read_text()
    t, n = re.subn(r'("QosSupported",\s*)BooleanValue\(false\)', r'\1BooleanValue(true)', t); assert n == 1
    f.write_text(t)
    # With QoS there is no plain Txop: limit all four access-category queues; telemetry reads the best-effort one
    t = f.read_text(); a = "                device->GetMac()->GetTxop();"; assert t.count(a) == 1
    t = t.replace(a, a + """
            for (auto ac : {AC_BE, AC_BK, AC_VI, AC_VO})
                if (auto q = device->GetMac()->GetQosTxop(ac)) q->GetWifiMacQueue()->SetMaxSize(QueueSize(std::to_string(maxQueuePackets) + "p"));""")
    f.write_text(t)
    f = d / "manet-telemetry.h"; t = f.read_text()
    a = "        auto txop = it->second->GetMac()->GetTxop();\n        if (!txop) return nullptr;"; assert t.count(a) == 1
    t = t.replace(a, "        Ptr<Txop> txop = it->second->GetMac()->GetTxop();\n        if (!txop) txop = it->second->GetMac()->GetQosTxop(AC_BE);\n        if (!txop) return nullptr;")
    f.write_text(t)
patch("manet-ipc.cc", ('''    result["routing_tables"] =
        network.GetRoutingSnapshot();
''', '''    result["routing_tables"] =
        network.GetRoutingSnapshot();
    if (payload.contains("recovery")) result["recovery"] = network.SetRecovery(payload.at("recovery"));
'''))
PY
# KURT_OLCU=1: network-wide measurements (manet-olcu.h: airtime, frame classes, MAC retries/drops, per-flow jitter).
# Observation only; results must equal the build without it.
if [ "${KURT_OLCU:-0}" = 1 ]; then
cp "$H/manet-olcu.h" "$D/src/"
python3 - "$D/src" <<'PY'
import sys
from pathlib import Path
f = Path(sys.argv[1]) / "manet-network.h"; t = f.read_text()
for old, new in (
    ('#include "manet-security.h"\n', '#include "manet-security.h"\n#include "manet-olcu.h"\n'),
    ("    ManetRecovery recovery;\n", "    ManetRecovery recovery;\n    ManetOlcu olcu;\n"),
    ("        telemetry.Install(\n            devices,\n            nodeIds\n        );\n",
     "        telemetry.Install(\n            devices,\n            nodeIds\n        );\n        olcu.Install(devices, nodeIds);\n"),
    ("        ledger.Register(packet, flow.destinationId);\n",
     "        ledger.Register(packet, flow.destinationId);\n        if (!flow.background) olcu.OnSent(flow.destinationId);\n"),
    ("            applicationDelayNs += Simulator::Now().GetNanoSeconds() - tag.sentNs;\n",
     "            applicationDelayNs += Simulator::Now().GetNanoSeconds() - tag.sentNs;\n"
     "            olcu.OnDelivered(tag.destinationId, (Simulator::Now().GetNanoSeconds() - tag.sentNs) / 1e6);\n"),
    ('        metrics["rec_sends"] = recSends;\n', '        metrics["rec_sends"] = recSends;\n        metrics["olcu"] = olcu.Snapshot();\n'),
):
    assert t.count(old) == 1, old
    t = t.replace(old, new)
f.write_text(t)
PY
fi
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
