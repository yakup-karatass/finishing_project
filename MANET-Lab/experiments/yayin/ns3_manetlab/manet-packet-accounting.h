#pragma once

#include "ns3/network-module.h"
#include "ns3/simulator.h"
#include <nlohmann/json.hpp>
#include <array>
#include <map>
#include <stdexcept>

namespace ns3
{
// Simulation-only metadata: no payload bytes or actor features are added.
class ManetApplicationTag : public Tag
{
public:
    static constexpr uint64_t BACKGROUND_BIT = uint64_t{1} << 63;
    uint64_t packetId = 0;
    uint32_t destinationId = 0;
    uint64_t sentNs = 0;
    bool IsBackground() const { return (packetId & BACKGROUND_BIT) != 0; }

    static TypeId GetTypeId()
    {
        static TypeId tid = TypeId("ns3::ManetApplicationTag")
            .SetParent<Tag>().AddConstructor<ManetApplicationTag>();
        return tid;
    }
    TypeId GetInstanceTypeId() const override { return GetTypeId(); }
    uint32_t GetSerializedSize() const override { return 20; }
    void Serialize(TagBuffer buffer) const override
    {
        buffer.WriteU64(packetId);
        buffer.WriteU32(destinationId);
        buffer.WriteU64(sentNs);
    }
    void Deserialize(TagBuffer buffer) override
    {
        packetId = buffer.ReadU64();
        destinationId = buffer.ReadU32();
        sentNs = buffer.ReadU64();
    }
    void Print(std::ostream& stream) const override { stream << packetId; }
};

// One terminal outcome per application datagram; repeated drop callbacks cannot
// count a packet twice. Unconfirmed PHY/MAC losses remain pending, even at STOP.
class ManetPacketAccounting
{
public:
    enum Outcome { PENDING, DELIVERED, REJECTED, SECURITY_DROP, IP_DROP, COUNT };
    explicit ManetPacketAccounting(bool background = false) : m_background(background) {}

    void Register(Ptr<Packet> packet, uint32_t destinationId = 0)
    {
        ManetApplicationTag tag;
        tag.packetId = ++m_nextId;
        if (m_background) tag.packetId |= ManetApplicationTag::BACKGROUND_BIT;
        tag.destinationId = destinationId;
        tag.sentNs = Simulator::Now().GetNanoSeconds();
        packet->AddPacketTag(tag);
        m_outcomes.emplace(tag.packetId, PENDING);
        ++m_counts[PENDING];
    }

    bool Record(Ptr<const Packet> packet, Outcome outcome)
    {
        ManetApplicationTag tag;
        if (!packet || !packet->PeekPacketTag(tag) || tag.IsBackground() != m_background) return false;
        auto it = m_outcomes.find(tag.packetId);
        if (it == m_outcomes.end()) return false;
        // Delivery wins if a duplicate ever arrives after a reported drop.
        // A synchronous IP drop followed by SendTo rejection is one rejection.
        if (it->second == DELIVERED || it->second == outcome) return false;
        if (it->second != PENDING && outcome != DELIVERED && outcome != REJECTED) return false;
        --m_counts[it->second];
        it->second = outcome;
        ++m_counts[outcome];
        return true;
    }

    uint64_t Get(Outcome outcome) const { return m_counts[outcome]; }
    uint64_t Attempted() const { return m_nextId; }
    uint64_t Dropped() const
    {
        return Get(REJECTED) + Get(SECURITY_DROP) + Get(IP_DROP);
    }
    nlohmann::json Snapshot(const char* scope = "custom_application_datagrams") const
    {
        return {
            {"attempted_packets", Attempted()},
            {"accepted_packets", Attempted() - Get(REJECTED)},
            {"rejected_packets", Get(REJECTED)},
            {"delivered_packets", Get(DELIVERED)},
            {"confirmed_dropped_packets", Dropped()},
            {"security_dropped_packets", Get(SECURITY_DROP)},
            {"ip_dropped_packets", Get(IP_DROP)},
            {"pending_packets", Get(PENDING)},
            {"accounting_scope", scope}
        };
    }

private:
    bool m_background;
    uint64_t m_nextId = 0;
    std::map<uint64_t, Outcome> m_outcomes;
    std::array<uint64_t, COUNT> m_counts{};
};
} // namespace ns3
