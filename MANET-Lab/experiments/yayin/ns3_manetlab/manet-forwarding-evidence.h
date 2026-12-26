#pragma once

#include <nlohmann/json.hpp>
#include <algorithm>
#include <cstdint>
#include <map>

// Each record belongs to a particular observing node and its next hop.
class ManetForwardingEvidence
{
    static constexpr double TIMEOUT_S = 0.5;
    static constexpr double WINDOW_S = 5.0;
    static constexpr std::size_t MAX_SAMPLES_PER_LINK = 4096;

    struct Sample
    {
        double acknowledgedAt;
        bool overheard = false;
    };
    using Link = std::pair<uint32_t, uint32_t>;
    using Samples = std::map<uint64_t, Sample>;
    std::map<Link, Samples> m_links;

public:
    void Acknowledge(uint32_t observer, uint32_t neighbor, uint64_t packetId, double now)
    {
        auto& samples = m_links[{observer, neighbor}];
        if (samples.size() < MAX_SAMPLES_PER_LINK)
        {
            samples.try_emplace(packetId, Sample{now});
        }
    }

    void Overhear(uint32_t observer, uint32_t transmitter, uint64_t packetId, double now)
    {
        auto link = m_links.find({observer, transmitter});
        if (link == m_links.end()) return;
        auto sample = link->second.find(packetId);
        if (sample != link->second.end() &&
            now < sample->second.acknowledgedAt + TIMEOUT_S)
        {
            sample->second.overheard = true;
        }
    }

    nlohmann::json Snapshot(double now)
    {
        auto result = nlohmann::json::array();
        for (auto link = m_links.begin(); link != m_links.end();)
        {
            auto& samples = link->second;
            uint64_t observed = 0, unobserved = 0, pending = 0;
            double latest = 0;
            for (auto it = samples.begin(); it != samples.end();)
            {
                const auto& sample = it->second;
                if (now >= sample.acknowledgedAt + WINDOW_S)
                {
                    it = samples.erase(it);
                    continue;
                }
                if (sample.overheard || now >= sample.acknowledgedAt + TIMEOUT_S)
                {
                    latest = std::max(latest, sample.acknowledgedAt);
                    if (sample.overheard) ++observed;
                    else ++unobserved;
                }
                else ++pending;
                ++it;
            }
            if (samples.empty())
            {
                link = m_links.erase(link);
                continue;
            }
            const auto& [observer, neighbor] = link->first;
            result.push_back({{"observer_id", observer}, {"neighbor_id", neighbor},
                {"overheard", observed}, {"unobserved", unobserved}, {"pending", pending},
                {"age_s", observed + unobserved ? nlohmann::json(now - latest) : nlohmann::json(nullptr)}});
            ++link;
        }
        return result;
    }
};
