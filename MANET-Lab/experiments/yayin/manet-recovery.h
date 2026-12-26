#pragma once
// Loss recovery at the forwarding node. A copy of each handed-over data packet is kept until the next hop is
// overheard forwarding it. If that does not happen in time (or the MAC gives up), the copy goes to the next
// neighbour of the node's own plan. Uses only what the node itself sends and hears; no attacker labels.
#include "manet-packet-accounting.h"
#include "ns3/internet-module.h"
#include <nlohmann/json.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <functional>
#include <map>
#include <set>
#include <vector>

// One byte in every data packet: recovery depth. Each extra copy carries one less than the node that sent it had left,
// so a chain of recoveries ends. It limits depth, not the network-wide total; the total is counted and reported.
class ManetBudgetTag : public ns3::Tag
{
public:
    uint8_t left = 0;
    static ns3::TypeId GetTypeId()
    {
        static ns3::TypeId tid = ns3::TypeId("ManetBudgetTag").SetParent<ns3::Tag>().AddConstructor<ManetBudgetTag>();
        return tid;
    }
    ns3::TypeId GetInstanceTypeId() const override { return GetTypeId(); }
    uint32_t GetSerializedSize() const override { return 1; }
    void Serialize(ns3::TagBuffer b) const override { b.WriteU8(left); }
    void Deserialize(ns3::TagBuffer b) override { left = b.ReadU8(); }
    void Print(std::ostream& o) const override { o << uint32_t(left); }
};

// Marks a payload modified by a tampering attacker (extended attack model). An honest node that kept a clean copy
// and overhears its next hop forwarding a different payload has caught it: the watchdog of Marti et al. (2000).
class ManetTamperTag : public ns3::Tag
{
public:
    static ns3::TypeId GetTypeId()
    {
        static ns3::TypeId tid = ns3::TypeId("ManetTamperTag").SetParent<ns3::Tag>().AddConstructor<ManetTamperTag>();
        return tid;
    }
    ns3::TypeId GetInstanceTypeId() const override { return GetTypeId(); }
    uint32_t GetSerializedSize() const override { return 0; }
    void Serialize(ns3::TagBuffer) const override {}
    void Deserialize(ns3::TagBuffer) override {}
    void Print(std::ostream& o) const override { o << "tampered"; }
};

class ManetRecovery
{
public:
    using json = nlohmann::json;
    struct Plan { std::vector<uint32_t> order; double timer = 0.04; uint32_t budget = 4; uint32_t tries = 0; uint32_t copies = 1;
                  double deadline = 0, first = .06, cap = .3, k = 4; uint8_t tos = 0; uint32_t defend = 0; double rate = 0;
                  double peer = 0, prefer = 0, aged = 1; bool purge = false; };
    // prefer > 0: after a failure, backups heard forwarding within prefer seconds go first, neighbours with 2+ failures in a row last.
    // aged < 1: a packet already 100 ms old waits only aged * the normal time (not below timer) before its next try. // peer > 0: per-neighbour wait from samples younger than peer seconds
    // defend bit 1: watchdog compares the overheard payload with the kept copy; bit 2: ignore and do not pass on route
    // advertisements of neighbours this node's own evidence shows dropping. rate: at most this many extra sends per
    // second per node (0: no limit), so congestion from flooding or jamming does not turn recovery into a storm. // tos 0: recovered packets keep their class // deadline 0: no age limit on recovered packets
    // send(node, next hop, packet, header) returns false when the link cannot be used now
    std::function<bool(uint32_t, uint32_t, ns3::Ptr<ns3::Packet>, const ns3::Ipv4Header&)> send;
    std::function<uint32_t(ns3::Ipv4Address)> nodeOf;

    bool Enabled() const { return m_enabled; }

    void SetPlans(const json& plans)
    {
        m_enabled = true;
        m_plans.clear(); // a decision without a plan withdraws the old one
        m_defend = 0; m_rate = 0; m_purge = false; m_external = false; m_distrust.clear(); m_trust.clear(); m_nodeRate.clear();
        for (const auto& p : plans)
        {
            Plan plan;
            plan.order = p.at("order").get<std::vector<uint32_t>>();
            plan.timer = std::clamp(p.value("timer_s", 0.04), 0.01, 0.3);
            plan.budget = std::min(p.value("budget", 4u), 12u);
            plan.tries = std::min(p.value("tries", 0u), 6u);
            plan.copies = std::min(p.value("copies", 1u), 3u);
            plan.deadline = std::clamp(p.value("deadline_s", 0.0), 0.0, 5.0);
            plan.first = std::clamp(p.value("first_s", 0.06), 0.005, 0.3);
            plan.cap = std::clamp(p.value("cap_s", 0.3), 0.01, 0.3);
            plan.k = std::clamp(p.value("k", 4.0), 0.5, 8.0); // wait = mean + k * deviation of the overhear delay
            plan.tos = static_cast<uint8_t>(std::min(p.value("tos", 0u), 255u)); // with QoS on, TOS >> 5 picks the 802.11e user priority
            plan.defend = p.value("defend", 0u) & 3u;
            plan.rate = std::clamp(p.value("rate_pps", 0.0), 0.0, 1000.0);
            plan.peer = std::clamp(p.value("peer_age_s", 0.0), 0.0, 10.0);
            plan.prefer = std::clamp(p.value("prefer_s", 0.0), 0.0, 10.0);
            plan.aged = std::clamp(p.value("aged", 1.0), 0.1, 1.0);
            plan.purge = p.value("purge", 0u) != 0; m_purge |= plan.purge;
            m_defend |= plan.defend; m_rate = std::max(m_rate, plan.rate);
            const uint32_t self = p.at("node_id").get<uint32_t>();
            if (p.contains("distrust")) // fuzzy layer in Python: extra suspects, and neighbours cleared because the channel is bad
            { m_external = true; auto& d = m_distrust[self]; d.clear(); for (uint32_t n : p.at("distrust")) d.insert(n); }
            if (p.contains("trust"))
            { m_external = true; auto& d = m_trust[self]; d.clear(); for (uint32_t n : p.at("trust")) d.insert(n); }
            if (p.contains("node_rate")) m_nodeRate[self] = std::clamp(p.at("node_rate").get<double>(), 0.0, 1000.0);
            m_plans[{self, p.at("destination_id").get<uint32_t>()}] = plan;
        }
        const double now = Now();
        for (auto it = m_held.begin(); it != m_held.end();)
        {
            if (now - it->second.touched > 2.0) { it->second.Cancel(); it = m_held.erase(it); }
            else ++it;
        }
    }

    // MAC-level source of a received frame, as a real node would read it from the frame header.
    void OnReceive(uint32_t node, uint32_t from, uint64_t packetId)
    {
        if (Enabled()) m_from[node] = {packetId, from};
    }

    // A transit packet this node has already handled arrives again. Coming from a neighbour it was handed to, it is
    // a bounce: that neighbour is honest but has no way on, so continue elsewhere. Otherwise it is a second copy or
    // a loop: pass it on while its budget lasts.
    bool OnTransit(uint32_t node, ns3::Ptr<const ns3::Packet> packet, const ns3::Ipv4Header& header)
    {
        ns3::ManetApplicationTag tag;
        if (!Enabled() || !Read(packet, tag)) return false;
        auto it = m_held.find({node, tag.packetId});
        if (it == m_held.end()) return false;
        auto& h = it->second;
        const auto from = m_from[node].first == tag.packetId ? m_from[node].second : UINT32_MAX;
        if (header.GetTtl() <= 1) return true;
        ManetBudgetTag b;
        if (packet->PeekPacketTag(b)) h.left = std::min<uint32_t>(h.left, b.left);
        h.header = header;
        h.header.SetTtl(header.GetTtl() - 1); // this path replaces the normal forwarding, which would lower the TTL
        ++m_returned;
        if (auto w = h.waiting.find(from); w != h.waiting.end())
        {
            if (w->second != 2)
            {
                ++m_evidence[{node, from}][w->second == 0 ? 0 : 2];
                w->second = 2;
            }
            h.packet = packet->Copy();
            Next(node, tag.packetId);
            return true;
        }
        const auto plan = m_plans.find({node, tag.destinationId});
        if (plan == m_plans.end() || h.left == 0) return true;
        for (uint32_t n : plan->second.order)
        {
            if (n != from && Send(node, n, h, packet->Copy())) break;
        }
        return true;
    }

    void OnAcked(uint32_t node, uint32_t neighbor, ns3::Ptr<const ns3::Packet> frame) { Handed(node, neighbor, frame, true); }
    void OnLinkLoss(uint32_t node, uint32_t neighbor, ns3::Ptr<const ns3::Packet> frame) { Handed(node, neighbor, frame, false); }

    void OnOverhear(uint32_t node, uint32_t transmitter, uint64_t packetId)
    {
        auto it = m_held.find({node, packetId});
        if (it == m_held.end()) return;
        auto& h = it->second;
        auto w = h.waiting.find(transmitter);
        if (w == h.waiting.end()) return;
        auto& e = m_evidence[{node, transmitter}];
        if (w->second == 2) return;
        // Forwarding delay of this node's surroundings, as in a TCP retransmission timer.
        auto& d = m_delay[node];
        const double x = Now() - h.handed[transmitter];
        if (d.first == 0) d = {x, x / 2};
        else { d.second += .25 * (std::abs(x - d.first) - d.second); d.first += .125 * (x - d.first); }
        auto& q = m_peer[{node, transmitter}]; // the same estimate for this neighbour alone
        if (q.n == 0 || Now() - q.last > 2.0) q = {x, x / 2, 0, 0};
        else { q.dev += .25 * (std::abs(x - q.mean) - q.dev); q.mean += .125 * (x - q.mean); }
        ++q.n; q.last = Now();
        m_link[{node, transmitter}] = {Now(), 0u};
        if (w->second == 0) ++e[0];
        else ++e[2]; // forwarded after all, only late
        h.packet = nullptr; // this copy is on its way; timers of other neighbours keep collecting evidence
        w->second = 2;
    }

    bool Watchdog() const { return m_defend & 1u; }

    // purge: after a link break, frames still queued in the MAC for the same neighbour would wait their turn only to
    // fail the same way. Those this layer can recover are taken out of the queue and sent on another way at once.
    bool Purge() const { return m_purge; }
    bool Handles(uint32_t node, ns3::Ptr<const ns3::Packet> frame) const
    {
        ns3::ManetApplicationTag tag;
        return Enabled() && Read(frame, tag) && m_plans.count({node, tag.destinationId});
    }
    void CountPurged() { ++m_purged; }

    // Own evidence only: the neighbour missed at least 3 forwardings (never heard later) and more than it made.
    // With the fuzzy layer: also its distrusted neighbours; the count rule is skipped only for neighbours it cleared.
    bool Suspect(uint32_t node, uint32_t neighbor) const
    {
        if (!(m_defend & 2u)) return false;
        if (m_external)
        {
            const auto d = m_distrust.find(node);
            if (d != m_distrust.end() && d->second.count(neighbor)) return true;
            const auto t = m_trust.find(node);
            if (t != m_trust.end() && t->second.count(neighbor)) return false;
        }
        const auto e = m_evidence.find({node, neighbor});
        if (e == m_evidence.end()) return false;
        const auto missed = e->second[1] - std::min(e->second[1], e->second[2]);
        return missed >= 3 && missed > e->second[0];
    }

    // The next hop forwarded a payload that differs from the clean copy this node kept: count a miss and send the
    // clean copy on through the next neighbour at once. Returns true when the forwarding must not count as proof.
    bool OnTampered(uint32_t node, uint32_t transmitter, ns3::Ptr<const ns3::Packet> frame)
    {
        ManetTamperTag mark;
        ns3::ManetApplicationTag tag;
        if (!Watchdog() || !frame || !frame->PeekPacketTag(mark) || !Read(frame, tag)) return false;
        auto it = m_held.find({node, tag.packetId});
        if (it == m_held.end() || !it->second.packet || it->second.packet->PeekPacketTag(mark)) return false;
        auto& h = it->second;
        auto w = h.waiting.find(transmitter);
        if (w == h.waiting.end()) return false;
        if (w->second != 0) return true;
        if (auto t = h.timers.find(transmitter); t != h.timers.end()) t->second.Cancel();
        w->second = 1; ++m_evidence[{node, transmitter}][1]; ++m_forged;
        if (!h.Pending()) Next(node, tag.packetId);
        return true;
    }

    // Cumulative local evidence per (observer, neighbour): heard in time, missed, of the missed ones heard late.
    json Snapshot() const
    {
        json rows = json::array();
        for (const auto& [k, e] : m_evidence) rows.push_back({k.first, k.second, e[0], e[1], e[2]});
        return {{"evidence", rows}, {"resent", m_resent}, {"copies", m_copied}, {"returned", m_returned}, {"gave_up", m_gaveUp}, {"extra", m_extra}, {"expired", m_expired}, {"forged", m_forged}, {"limited", m_limited}, {"late", m_late}, {"late_wait_s", m_lateWait}, {"link_loss", m_loss}, {"purged", m_purged}};
    }

    void Clear() { for (auto& [k, h] : m_held) h.Cancel(); m_held.clear(); m_enabled = false; m_plans.clear(); m_evidence.clear(); m_delay.clear(); m_peer.clear(); m_link.clear(); m_from.clear(); }

private:
    struct Held
    {
        ns3::Ptr<ns3::Packet> packet;
        ns3::Ipv4Header header;
        std::set<uint32_t> tried;
        std::map<uint32_t, int> waiting; // 0 waiting, 1 timed out, 2 heard
        std::map<uint32_t, double> handed;
        uint32_t sends = 1, left = 0, destination = 0;
        double touched = 0, sent = 0; // sent: when the source sent the packet
        std::map<uint32_t, ns3::EventId> timers; // one per neighbour
        void Cancel() { for (auto& [n, t] : timers) t.Cancel(); }
        bool Pending() const
        {
            return std::any_of(waiting.begin(), waiting.end(), [](const auto& w) { return w.second == 0; });
        }
    };
    bool m_enabled = false;
    bool m_external = false; std::map<uint32_t, std::set<uint32_t>> m_distrust, m_trust; std::map<uint32_t, double> m_nodeRate; // fuzzy layer (Python)
    uint32_t m_defend = 0; double m_rate = 0; uint64_t m_forged = 0, m_limited = 0, m_purged = 0; bool m_purge = false;
    std::map<uint32_t, std::pair<double, double>> m_tokens; // node: tokens, last refill
    std::map<std::pair<uint32_t, uint32_t>, Plan> m_plans;
    std::map<std::pair<uint32_t, uint64_t>, Held> m_held;
    std::map<std::pair<uint32_t, uint32_t>, std::array<uint64_t, 3>> m_evidence;
    std::map<uint32_t, std::pair<double, double>> m_delay;        // mean and deviation of the overhearing delay
    struct Peer { double mean = 0, dev = 0; uint32_t n = 0; double last = 0; };
    std::map<std::pair<uint32_t, uint32_t>, Peer> m_peer;         // the same per (node, neighbour)
    std::map<std::pair<uint32_t, uint32_t>, std::pair<double, uint32_t>> m_link; // last heard forwarding, failures in a row
    std::map<uint32_t, std::pair<uint64_t, uint32_t>> m_from;     // last received (packet, neighbour)
    uint64_t m_resent = 0, m_copied = 0, m_returned = 0, m_gaveUp = 0, m_extra = 0, m_expired = 0;
    uint64_t m_late = 0, m_loss = 0; double m_lateWait = 0; // timer expiries, MAC losses, total time the expired timers waited

    static double Now() { return ns3::Simulator::Now().GetSeconds(); }
    static bool Read(ns3::Ptr<const ns3::Packet> p, ns3::ManetApplicationTag& tag)
    {
        return p && p->PeekPacketTag(tag) && !tag.IsBackground();
    }

    bool Send(uint32_t node, uint32_t next, Held& h, ns3::Ptr<ns3::Packet> packet)
    {
        if (h.left == 0) return false;
        const auto nr = m_nodeRate.find(node);
        const double rate = nr != m_nodeRate.end() ? nr->second : m_rate;
        if (rate > 0)
        {
            auto [t, fresh] = m_tokens.try_emplace(node, rate, Now());
            auto& [tokens, last] = t->second;
            if (!fresh) tokens = std::min(rate, tokens + (Now() - last) * rate);
            last = Now();
            if (tokens < 1) { ++m_limited; return false; }
            tokens -= 1;
        }
        ManetBudgetTag b;
        packet->RemovePacketTag(b);
        b.left = h.left - 1;
        packet->AddPacketTag(b);
        auto header = h.header;
        if (const auto p = m_plans.find({node, h.destination}); p != m_plans.end() && p->second.tos) header.SetTos(p->second.tos);
        if (!send(node, next, packet, header)) return false;
        --h.left; h.touched = Now(); ++m_extra;
        return true;
    }

    void Handed(uint32_t node, uint32_t neighbor, ns3::Ptr<const ns3::Packet> frame, bool acked)
    {
        ns3::ManetApplicationTag tag;
        if (!Enabled() || !Read(frame, tag)) return;
        auto plan = m_plans.find({node, tag.destinationId});
        if (plan == m_plans.end()) return;
        auto& h = m_held[{node, tag.packetId}];
        if (h.tried.empty())
        {
            auto copy = frame->Copy();
            ns3::LlcSnapHeader llc;
            copy->RemoveHeader(llc);
            copy->RemoveHeader(h.header);
            h.packet = copy;
            h.destination = tag.destinationId;
            h.sent = tag.sentNs * 1e-9;
            ManetBudgetTag b;
            h.left = copy->PeekPacketTag(b) ? b.left : plan->second.budget;
        }
        h.touched = Now(); h.tried.insert(neighbor);
        if (!acked) { ++m_loss; ++m_link[{node, neighbor}].second; Next(node, tag.packetId); return; }
        if (neighbor == tag.destinationId) { h.packet = nullptr; return; }
        if (!h.waiting.try_emplace(neighbor, 0).second) return; // a further copy to the same neighbour proves nothing new
        h.handed[neighbor] = Now();
        const auto d = m_delay.find(node);
        const auto& pl = plan->second;
        double wait = d == m_delay.end() ? std::max(pl.first, pl.timer)
                                         : std::clamp(d->second.first + pl.k * d->second.second, pl.timer, std::max(pl.timer, pl.cap));
        if (pl.peer > 0) // a fresh estimate of this neighbour replaces the node-wide one, so slow peers do not slow the rest
            if (const auto q = m_peer.find({node, neighbor}); q != m_peer.end() && q->second.n >= 4 && Now() - q->second.last <= pl.peer)
                wait = std::clamp(q->second.mean + pl.k * q->second.dev, pl.timer, std::max(pl.timer, pl.cap));
        if (pl.aged < 1 && h.sent > 0 && Now() - h.sent >= 0.1) wait = std::max(pl.timer, wait * pl.aged);
        h.timers[neighbor] = ns3::Simulator::Schedule(ns3::Seconds(wait), &ManetRecovery::Late, this, node, tag.packetId, neighbor);
        if (h.sends < plan->second.copies && h.packet) Next(node, tag.packetId, true);
    }

    void Late(uint32_t node, uint64_t id, uint32_t neighbor)
    {
        auto it = m_held.find({node, id});
        if (it == m_held.end()) return;
        auto w = it->second.waiting.find(neighbor);
        if (w == it->second.waiting.end() || w->second != 0) return;
        w->second = 1; ++m_evidence[{node, neighbor}][1]; ++m_link[{node, neighbor}].second;
        ++m_late; m_lateWait += Now() - it->second.handed[neighbor];
        if (!it->second.Pending()) Next(node, id); // another copy may still be confirmed
    }

    void Next(uint32_t node, uint64_t id, bool copy = false)
    {
        auto it = m_held.find({node, id});
        if (it == m_held.end() || !it->second.packet) return;
        auto& h = it->second;
        auto plan = m_plans.find({node, h.destination});
        if (plan == m_plans.end()) return;
        // A packet older than the deadline is of no use to a real-time receiver: do not spend air time on it.
        if (plan->second.deadline > 0 && Now() - h.sent > plan->second.deadline) { ++m_expired; h.packet = nullptr; return; }
        const uint32_t limit = std::max(1 + plan->second.tries, plan->second.copies);
        auto order = plan->second.order;
        if (plan->second.prefer > 0)
        {
            const double now = Now(), win = plan->second.prefer;
            auto rank = [&](uint32_t n) {
                const auto l = m_link.find({node, n});
                if (l == m_link.end()) return 1;
                if (l->second.second >= 2 && now - l->second.first > win) return 2;
                return now - l->second.first <= win && l->second.second == 0 ? 0 : 1;
            };
            std::stable_sort(order.begin(), order.end(), [&](uint32_t a, uint32_t b) { return rank(a) < rank(b); });
        }
        for (uint32_t n : order)
        {
            if (h.sends >= limit || h.left == 0) break;
            if (h.tried.count(n)) continue;
            h.tried.insert(n);
            if (Send(node, n, h, h.packet->Copy())) { ++h.sends; ++(copy ? m_copied : m_resent); return; }
        }
        if (!copy) { ++m_gaveUp; h.packet = nullptr; }
    }
};
