#pragma once

#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "manet-packet-accounting.h"
#include "manet-recovery.h"
#include <cmath>
#include <functional>
#include <random>
#include <set>

// Extended attack model for the publication study (replaces simulators/ns3/cpp/manet-security.h only in the
// separate recovery build). With the original attack types it behaves exactly like the original file.
//
//   blackhole  drops every transit data packet            grayhole  drops with packet_drop_probability
//   sinkhole   advertises a one-hop route to every destination while active, then drops what it attracts
//   onoff      blackhole that switches on and off (period onoff_period_s, half on), per-node random phase
//   tamper     forwards, but modifies the payload; the destination's integrity check discards it.
//              Upstream nodes overhear a normal forwarding, so passive acknowledgement is fooled.
//   flood      insider sends junk broadcast packets (flood_rate_pps x flood_size_bytes); forwards honestly
//   jam        same mechanism at a jamming rate (default 400 pps x 1000 B); stands for a foreign radio.
//              It still obeys CSMA, so a reactive jammer that ignores carrier sense is not modelled.
//   mixed      every attacker draws one of blackhole, grayhole, sinkhole, onoff, tamper, flood
// ManetTamperTag lives in manet-recovery.h, which the watchdog also reads.

class ManetSecurity
{
    using json = nlohmann::json;
    struct NodeState
    {
        std::mt19937_64 random;
        std::string type;
        double phase = 0;
        uint64_t eligible = 0;
        uint64_t dropped = 0;
        uint64_t tampered = 0;
        uint64_t flooded = 0;
        ns3::Ptr<ns3::Socket> socket;
    };
    std::map<uint32_t, NodeState> m_nodes;
    std::string m_type = "none";
    double m_start = 0;
    double m_end = 0;
    double m_probability = 0;
    double m_period = 4.0;
    double m_floodRate = 50, m_jamRate = 400;
    uint32_t m_floodSize = 512, m_jamSize = 1000;
    uint32_t m_seed = 1;
    uint64_t m_lies = 0;

    static uint32_t ReadId(const json& value)
    {
        if (!value.is_number_integer() || value.get<int64_t>() < 0 ||
            value.get<uint64_t>() > UINT32_MAX)
            throw std::runtime_error("Invalid malicious node ID");
        return value.get<uint32_t>();
    }

    double Uniform(NodeState& s) { return static_cast<double>(s.random() >> 11) * 0x1.0p-53; }

    void Flood(uint32_t id)
    {
        auto& s = m_nodes.at(id);
        const double now = ns3::Simulator::Now().GetSeconds();
        if (now >= m_end || !s.socket) return;
        const bool jam = s.type == "jam";
        s.socket->SendTo(ns3::Create<ns3::Packet>(jam ? m_jamSize : m_floodSize), 0,
                         ns3::InetSocketAddress(ns3::Ipv4Address::GetBroadcast(), 6999));
        ++s.flooded;
        const double gap = 1.0 / (jam ? m_jamRate : m_floodRate);
        ns3::Simulator::Schedule(ns3::Seconds(gap * (0.5 + Uniform(s))), &ManetSecurity::Flood, this, id);
    }

public:
    static constexpr uint32_t MAX_ATTACK_PAYLOAD_BYTES = 1400;
    static inline const std::set<std::string> TYPES{"none", "blackhole", "grayhole", "sinkhole", "onoff", "tamper", "flood", "jam", "mixed"};

    void Configure(const json& scenario, bool customRouting)
    {
        const auto& simulation = scenario.at("simulation");
        const double duration = simulation.at("duration_s").get<double>();
        const auto attack = scenario.value("attack", json::object());
        m_type = attack.value("attack_type", std::string("none"));
        if (!TYPES.count(m_type))
            throw std::runtime_error("Unsupported ns-3 attack type: " + m_type);
        if (m_type != "none" && !customRouting)
            throw std::runtime_error("Security attacks require custom routing; AODV/OLSR attacks unsupported");

        m_start = attack.value("start_time_s", 0.0);
        m_end = !attack.contains("end_time_s") || attack.at("end_time_s").is_null()
            ? duration : attack.at("end_time_s").get<double>();
        const double probability = attack.value("packet_drop_probability", 0.5);
        if (!std::isfinite(duration) || duration <= 0 ||
            !std::isfinite(m_start) || m_start < 0 ||
            !std::isfinite(m_end) || m_end < 0 ||
            !std::isfinite(probability) || probability < 0 || probability > 1 ||
            (m_type != "none" && (m_end <= m_start || m_start >= duration || m_end > duration)))
            throw std::runtime_error("Invalid security interval or probability");
        m_probability = m_type == "blackhole" ? 1.0 : probability;
        m_period = std::clamp(attack.value("onoff_period_s", 4.0), 0.2, 60.0);
        m_floodRate = std::clamp(attack.value("flood_rate_pps", 50.0), 1.0, 2000.0);
        m_jamRate = std::clamp(attack.value("jam_rate_pps", 400.0), 1.0, 2000.0);
        m_floodSize = std::clamp<uint32_t>(attack.value("flood_size_bytes", 512u), 16u, MAX_ATTACK_PAYLOAD_BYTES);
        m_jamSize = std::clamp<uint32_t>(attack.value("jam_size_bytes", 1000u), 16u, MAX_ATTACK_PAYLOAD_BYTES);

        const auto seedValue = attack.contains("random_seed") && !attack.at("random_seed").is_null()
            ? attack.at("random_seed") : simulation.at("seed");
        if (!seedValue.is_number_integer() || seedValue.get<int64_t>() < 1 ||
            seedValue.get<uint64_t>() > 2147483647)
            throw std::runtime_error("Invalid security random seed");
        m_seed = seedValue.get<uint32_t>();

        std::set<uint32_t> enabled, roles, attackers;
        for (const auto& node : scenario.at("nodes"))
        {
            const uint32_t id = ReadId(node.at("node_id"));
            if (node.value("enabled", true)) enabled.insert(id);
            if (node.value("role", std::string("normal")) == "malicious") roles.insert(id);
        }
        for (const auto& idValue : attack.value("malicious_node_ids", json::array()))
        {
            const auto id = ReadId(idValue);
            if (!enabled.count(id) || !attackers.insert(id).second)
                throw std::runtime_error("Invalid, disabled or duplicate malicious node ID");
        }
        if (attackers != roles || (m_type == "none" ? !attackers.empty() : attackers.empty()))
            throw std::runtime_error("Attack type, malicious IDs and node roles must agree");

        for (const auto& flow : scenario.at("traffic").at("flows"))
        {
            if (attackers.count(ReadId(flow.at("source_id"))) ||
                attackers.count(ReadId(flow.at("destination_id"))))
                throw std::runtime_error("Security experiments require honest traffic endpoints");
            if (m_type != "none" &&
                (flow.value("protocol", std::string("udp")) != "udp" ||
                 flow.at("packet_size_bytes").get<int64_t>() <= 0 ||
                 flow.at("packet_size_bytes").get<uint64_t>() > MAX_ATTACK_PAYLOAD_BYTES))
                throw std::runtime_error("Security experiments require UDP payloads of 1..1400 bytes (no IP fragmentation)");
        }

        m_nodes.clear(); m_lies = 0;
        static const char* MIX[] = {"blackhole", "grayhole", "sinkhole", "onoff", "tamper", "flood"};
        for (uint32_t id : attackers)
        {
            // Independent per-node stream; creating/changing an attack never
            // consumes ns-3's channel, discovery or mobility random streams.
            std::seed_seq seed{m_seed, id, 0x53454355u};
            auto& s = m_nodes[id];
            s.random.seed(seed);
            s.type = m_type;
            // Draws only for the new types, so blackhole and grayhole keep their original random sequence.
            if (m_type == "mixed") s.type = MIX[s.random() % 6];
            if (s.type == "onoff") s.phase = Uniform(s) * m_period;
        }
    }

    bool IsActive(double now) const
    {
        return m_type != "none" && now >= m_start && now < m_end;
    }

    // Sinkhole: the discovery layer asks before it builds this node's destination advertisements.
    bool Lies(uint32_t nodeId)
    {
        auto it = m_nodes.find(nodeId);
        if (it == m_nodes.end() || it->second.type != "sinkhole" || !IsActive(ns3::Simulator::Now().GetSeconds())) return false;
        ++m_lies;
        return true;
    }

    // Flooding and jamming attackers get a broadcast socket; sending starts with the attack.
    void InstallFlood(const std::function<ns3::Ptr<ns3::Node>(uint32_t)>& nodeOf)
    {
        for (auto& [id, s] : m_nodes)
        {
            if (s.type != "flood" && s.type != "jam") continue;
            s.socket = ns3::Socket::CreateSocket(nodeOf(id), ns3::UdpSocketFactory::GetTypeId());
            s.socket->SetAllowBroadcast(true);
            s.socket->Bind();
            ns3::Simulator::Schedule(ns3::Seconds(m_start + 0.01 * Uniform(s)), &ManetSecurity::Flood, this, id);
        }
    }

    // A tampered packet reaching its destination fails the integrity check.
    static bool Tampered(ns3::Ptr<const ns3::Packet> packet)
    {
        ManetTamperTag t;
        return packet && packet->PeekPacketTag(t);
    }

    // Called only after local/broadcast delivery was handled by RouteInput.
    // Eligible means a tagged UDP transit reception at an active attacker.
    // A pass is permission to continue routing, not proof of forwarding.
    bool ShouldDrop(uint32_t nodeId, ns3::Ptr<const ns3::Packet> packet,
                    const ns3::Ipv4Header& header)
    {
        auto it = m_nodes.find(nodeId);
        ns3::ManetApplicationTag tag;
        const double now = ns3::Simulator::Now().GetSeconds();
        if (it == m_nodes.end() || !IsActive(now) ||
            !packet || header.GetProtocol() != 17 ||
            header.GetDestination().IsBroadcast() || header.GetDestination().IsMulticast() ||
            !packet->PeekPacketTag(tag) || tag.IsBackground()) return false;
        auto& state = it->second;
        ++state.eligible;
        const auto& type = state.type;
        if (type == "flood" || type == "jam") return false;
        if (type == "tamper")
        {
            ManetTamperTag t;
            if (!packet->PeekPacketTag(t)) packet->AddPacketTag(t);
            ++state.tampered;
            return false;
        }
        bool drop;
        if (type == "onoff") drop = std::fmod(now - m_start + state.phase, m_period) < m_period / 2;
        else if (type == "sinkhole") drop = true;
        else if (type == "blackhole" && m_type == "mixed") drop = true;
        else // grayhole, and the original blackhole/grayhole path bit for bit
            drop = m_probability >= 1.0 || (m_probability > 0.0 && Uniform(state) < m_probability);
        if (drop) ++state.dropped;
        return drop;
    }

    json Snapshot() const
    {
        uint64_t eligible = 0, dropped = 0, tampered = 0, flooded = 0;
        json nodes = json::array();
        for (const auto& [id, state] : m_nodes)
        {
            eligible += state.eligible;
            dropped += state.dropped;
            tampered += state.tampered;
            flooded += state.flooded;
            nodes.push_back({{"node_id", id}, {"type", state.type}, {"active", IsActive(ns3::Simulator::Now().GetSeconds())},
                {"eligible_packets", state.eligible}, {"dropped_packets", state.dropped},
                {"passed_packets", state.eligible - state.dropped}});
        }
        return {{"model", "extended"}, {"attack_type", m_type},
            {"active", IsActive(ns3::Simulator::Now().GetSeconds())},
            {"start_time_s", m_start}, {"end_time_s", m_end},
            {"effective_drop_probability", m_type == "none" ? 0.0 : m_probability},
            {"random_seed", m_seed}, {"eligible_packets", eligible},
            {"dropped_packets", dropped}, {"passed_packets", eligible - dropped},
            {"observed_drop_ratio", eligible ? json(double(dropped) / eligible) : json(nullptr)},
            {"tampered_packets", tampered}, {"flood_packets_sent", flooded}, {"false_advertisements", m_lies},
            {"nodes", nodes}};
    }
};
