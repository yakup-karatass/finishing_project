#pragma once

#include "ns3/network-module.h"
#include <cstdint>
#include <map>
#include <set>

namespace ns3
{
// IPv4 instrumentation only. The tag never occupies serialized wire bytes.
class ManetRouteTraceTag : public Tag
{
public:
    uint64_t id = 0;
    static TypeId GetTypeId()
    {
        static TypeId type = TypeId("ns3::ManetRouteTraceTag")
            .SetParent<Tag>().AddConstructor<ManetRouteTraceTag>();
        return type;
    }
    TypeId GetInstanceTypeId() const override { return GetTypeId(); }
    uint32_t GetSerializedSize() const override { return 8; }
    void Serialize(TagBuffer buffer) const override { buffer.WriteU64(id); }
    void Deserialize(TagBuffer buffer) override { id = buffer.ReadU64(); }
    void Print(std::ostream& stream) const override { stream << id; }
};

class ManetRouteDiagnostics
{
public:
    void TagOutgoing(Ptr<const Packet> packet)
    {
        ManetRouteTraceTag tag;
        if (packet->PeekPacketTag(tag)) return;
        tag.id = ++m_tagged;
        packet->AddPacketTag(tag);
    }

    void Receive(Ptr<const Packet> packet, uint32_t nodeId)
    {
        ManetRouteTraceTag tag;
        if (!packet->PeekPacketTag(tag) || m_looped.count(tag.id)) return;
        auto& nodes = m_receivedAt[tag.id];
        if (!nodes.insert(nodeId).second)
        {
            m_looped.insert(tag.id);
            m_receivedAt.erase(tag.id);
        }
    }

    void TtlDrop(Ptr<const Packet> packet)
    {
        ManetRouteTraceTag tag;
        if (!packet->PeekPacketTag(tag)) return;
        m_ttlDrops.insert(tag.id);
        // Keep reception history: the same datagram may have another copy.
    }

    uint64_t Tagged() const { return m_tagged; }
    uint64_t Looped() const { return m_looped.size(); }
    uint64_t TtlDrops() const { return m_ttlDrops.size(); }

private:
    uint64_t m_tagged = 0;
    std::map<uint64_t, std::set<uint32_t>> m_receivedAt;
    std::set<uint64_t> m_looped;
    std::set<uint64_t> m_ttlDrops;
};
} // namespace ns3
