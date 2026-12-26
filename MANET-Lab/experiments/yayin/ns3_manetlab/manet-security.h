#pragma once

#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "manet-packet-accounting.h"
#include <cmath>
#include <random>
#include <set>

// Forwarding-only blackhole/grayhole. No false route advertisements, trust
// estimation, native-protocol interception or real-network operations.
class ManetSecurity
{
    using json = nlohmann::json;
    struct NodeState
    {
        std::mt19937_64 random;
        uint64_t eligible = 0;
        uint64_t dropped = 0;
    };
    std::map<uint32_t, NodeState> m_nodes;
    std::string m_type = "none";
    double m_start = 0;
    double m_end = 0;
    double m_probability = 0;
    uint32_t m_seed = 1;

    static uint32_t ReadId(const json& value)
    {
        if (!value.is_number_integer() || value.get<int64_t>() < 0 ||
            value.get<uint64_t>() > UINT32_MAX)
            throw std::runtime_error("Invalid malicious node ID");
        return value.get<uint32_t>();
    }

public:
    static constexpr uint32_t MAX_ATTACK_PAYLOAD_BYTES = 1400;

    void Configure(const json& scenario, bool customRouting)
    {
        const auto& simulation = scenario.at("simulation");
        const double duration = simulation.at("duration_s").get<double>();
        const auto attack = scenario.value("attack", json::object());
        m_type = attack.value("attack_type", std::string("none"));
        if (m_type != "none" && m_type != "blackhole" && m_type != "grayhole")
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

        m_nodes.clear();
        for (uint32_t id : attackers)
        {
            // Independent per-node stream; creating/changing an attack never
            // consumes ns-3's channel, discovery or mobility random streams.
            std::seed_seq seed{m_seed, id, 0x53454355u};
            m_nodes[id].random.seed(seed);
        }
    }

    bool IsActive(double now) const
    {
        return m_type != "none" && now >= m_start && now < m_end;
    }

    // Called only after local/broadcast delivery was handled by RouteInput.
    // Eligible means a tagged UDP transit reception at an active attacker.
    // A pass is permission to continue routing, not proof of forwarding.
    bool ShouldDrop(uint32_t nodeId, ns3::Ptr<const ns3::Packet> packet,
                    const ns3::Ipv4Header& header)
    {
        auto it = m_nodes.find(nodeId);
        ns3::ManetApplicationTag tag;
        if (it == m_nodes.end() || !IsActive(ns3::Simulator::Now().GetSeconds()) ||
            !packet || header.GetProtocol() != 17 ||
            header.GetDestination().IsBroadcast() || header.GetDestination().IsMulticast() ||
            !packet->PeekPacketTag(tag) || tag.IsBackground()) return false;
        auto& state = it->second;
        ++state.eligible;
        // Explicit conversion avoids implementation-specific distributions.
        const bool drop = m_probability >= 1.0 ||
            (m_probability > 0.0 &&
             static_cast<double>(state.random() >> 11) * 0x1.0p-53 < m_probability);
        if (drop) ++state.dropped;
        return drop;
    }

    json Snapshot() const
    {
        uint64_t eligible = 0, dropped = 0;
        json nodes = json::array();
        for (const auto& [id, state] : m_nodes)
        {
            eligible += state.eligible;
            dropped += state.dropped;
            nodes.push_back({{"node_id", id}, {"active", IsActive(ns3::Simulator::Now().GetSeconds())},
                {"eligible_packets", state.eligible}, {"dropped_packets", state.dropped},
                {"passed_packets", state.eligible - state.dropped}});
        }
        return {{"model", "forwarding_only"}, {"attack_type", m_type},
            {"active", IsActive(ns3::Simulator::Now().GetSeconds())},
            {"start_time_s", m_start}, {"end_time_s", m_end},
            {"effective_drop_probability", m_type == "none" ? 0.0 : m_probability},
            {"random_seed", m_seed}, {"eligible_packets", eligible},
            {"dropped_packets", dropped}, {"passed_packets", eligible - dropped},
            {"observed_drop_ratio", eligible ? json(double(dropped) / eligible) : json(nullptr)},
            {"nodes", nodes}};
    }
};
