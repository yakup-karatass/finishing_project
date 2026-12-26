#pragma once
// Network-wide measurements for the full metric study (build flag KURT_OLCU=1). Observation only: trace sinks count,
// they never send, drop, delay or draw random numbers, so results with and without this file must be identical.
//
//   channel   per node: seconds the radio spent transmitting, receiving and sensing a busy medium (WifiPhyStateHelper "State")
//   frames    every transmitted frame, by class: application data (carries ManetApplicationTag), other data
//             (HELLO, route discovery, ARP: untagged data frames), MAC control (ACK) and management; count and bytes
//   mac       failed data attempts (retries) and MPDU drops by reason
//   flows     per destination (each flow has its own destination): sent, delivered, delay sum and square sum,
//             jitter = mean |D_i - D_(i-1)| over arrival order (RFC 3550 style, without smoothing)
#include "manet-packet-accounting.h"
#include "ns3/wifi-module.h"
#include <nlohmann/json.hpp>
#include <cmath>
#include <map>
#include <vector>

namespace ns3
{
class ManetOlcu
{
public:
    void Install(const NetDeviceContainer& devices, const std::vector<uint32_t>& nodeIds)
    {
        m_nodes.assign(nodeIds.size(), Node{});
        for (uint32_t i = 0; i < devices.GetN(); ++i)
        {
            auto device = DynamicCast<WifiNetDevice>(devices.Get(i));
            if (!device) continue;
            Node* n = &m_nodes[i];
            n->id = nodeIds[i];
            device->GetPhy()->GetState()->TraceConnectWithoutContext("State", MakeBoundCallback(&ManetOlcu::OnState, n));
            device->GetPhy()->TraceConnectWithoutContext("PhyTxBegin", MakeBoundCallback(&ManetOlcu::OnTx, this));
            device->GetMac()->TraceConnectWithoutContext("DroppedMpdu", MakeBoundCallback(&ManetOlcu::OnDrop, this));
            device->GetRemoteStationManager()->TraceConnectWithoutContext("MacTxDataFailed", MakeBoundCallback(&ManetOlcu::OnRetry, this));
        }
    }

    void OnSent(uint32_t destination) { ++m_flows[destination].sent; }

    void OnDelivered(uint32_t destination, double delayMs)
    {
        auto& f = m_flows[destination];
        if (f.recv > 0) { f.jitterSum += std::fabs(delayMs - f.last); ++f.jitterN; }
        f.last = delayMs; ++f.recv; f.delaySum += delayMs; f.delaySq += delayMs * delayMs;
    }

    nlohmann::json Snapshot() const
    {
        nlohmann::json tx = nlohmann::json::array(), rx = nlohmann::json::array(), busy = nlohmann::json::array();
        for (const auto& n : m_nodes) { tx.push_back(n.tx); rx.push_back(n.rx); busy.push_back(n.busy); }
        nlohmann::json flows = nlohmann::json::array();
        for (const auto& [d, f] : m_flows)
            flows.push_back({{"dst", d}, {"sent", f.sent}, {"recv", f.recv}, {"delay_sum_ms", f.delaySum},
                             {"delay_sq_ms", f.delaySq}, {"jitter_sum_ms", f.jitterSum}, {"jitter_n", f.jitterN}});
        nlohmann::json frames = nlohmann::json::object();
        const char* names[] = {"app_data", "other_data", "mac_ctl", "mgt"};
        for (int c = 0; c < 4; ++c) frames[names[c]] = {{"frames", m_frames[c]}, {"bytes", m_bytes[c]}};
        nlohmann::json drops = nlohmann::json::object();
        for (const auto& [reason, count] : m_drops) drops[std::to_string(reason)] = count;
        return {{"tx_s", tx}, {"rx_s", rx}, {"busy_s", busy}, {"frames", frames}, {"mac_retries", m_retries},
                {"mac_drops", drops}, {"flows", flows}};
    }

private:
    struct Node { uint32_t id = 0; double tx = 0, rx = 0, busy = 0; };
    struct Flow { uint64_t sent = 0, recv = 0, jitterN = 0; double last = 0, delaySum = 0, delaySq = 0, jitterSum = 0; };

    static void OnState(Node* n, Time, Time duration, WifiPhyState state)
    {
        const double s = duration.GetSeconds();
        if (state == WifiPhyState::TX) n->tx += s;
        else if (state == WifiPhyState::RX) n->rx += s;
        else if (state == WifiPhyState::CCA_BUSY) n->busy += s;
    }

    static void OnTx(ManetOlcu* self, Ptr<const Packet> packet, double)
    {
        int c = 1;
        WifiMacHeader h;
        ManetApplicationTag tag;
        if (packet->GetSize() >= 10 && packet->PeekHeader(h))
        {
            if (h.IsCtl()) c = 2;
            else if (h.IsMgt()) c = 3;
            else c = packet->PeekPacketTag(tag) && !tag.IsBackground() ? 0 : 1;
        }
        ++self->m_frames[c]; self->m_bytes[c] += packet->GetSize();
    }

    static void OnDrop(ManetOlcu* self, WifiMacDropReason reason, Ptr<const WifiMpdu>) { ++self->m_drops[static_cast<int>(reason)]; }
    static void OnRetry(ManetOlcu* self, Mac48Address) { ++self->m_retries; }

    std::vector<Node> m_nodes;
    std::map<uint32_t, Flow> m_flows;
    uint64_t m_frames[4] = {0, 0, 0, 0}, m_bytes[4] = {0, 0, 0, 0}, m_retries = 0;
    std::map<int, uint64_t> m_drops;
};
} // namespace ns3
