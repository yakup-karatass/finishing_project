#pragma once

#include <nlohmann/json.hpp>
#include <cmath>
#include <cstdint>
#include <map>
#include <set>
#include <stdexcept>
#include <utility>
#include <vector>

class ManetDestinationAdvertisements
{
public:
    static constexpr std::size_t MAX_DESTINATIONS = 8;
    static constexpr std::size_t MAX_PATH_NODES = 16;
    static constexpr double ORIGIN_TIMEOUT_S = 12.0;

    struct Route
    {
        std::vector<uint32_t> path;
        double originTime;
    };
    using Table = std::map<uint32_t, Route>;
    using Json = nlohmann::json;

    static bool Fresh(const Route& route, double now)
    {
        return route.originTime <= now && now - route.originTime < ORIGIN_TIMEOUT_S;
    }

    static Table Read(const Json& entries, const std::set<uint32_t>& destinations,
                      uint32_t sender, uint32_t receiver, double now)
    {
        Table result;
        if (!entries.is_array() || entries.size() > MAX_DESTINATIONS) return result;
        for (const auto& entry : entries)
        {
            try
            {
                const auto destination = ReadId(entry.at("destination_id"));
                const auto& raw = entry.at("path");
                if (!destinations.count(destination) || !raw.is_array() ||
                    raw.empty() || raw.size() > MAX_PATH_NODES) continue;
                Route route{{}, entry.at("origin_time_s").get<double>()};
                if (!std::isfinite(route.originTime) || route.originTime < 0 ||
                    !Fresh(route, now)) continue;
                std::set<uint32_t> unique;
                for (const auto& node : raw)
                {
                    auto id = ReadId(node);
                    if (id == receiver || !unique.insert(id).second) break;
                    route.path.push_back(id);
                }
                if (route.path.size() != raw.size() || route.path.front() != sender ||
                    route.path.back() != destination) continue;
                result.try_emplace(destination, std::move(route));
            }
            catch (const std::exception&)
            {
                // Skip malformed protocol records while keeping valid peers.
            }
        }
        return result;
    }

    static void Consider(Table& best, uint32_t self, uint32_t destination, const Route& route)
    {
        if (route.path.size() >= MAX_PATH_NODES) return;
        auto found = best.find(destination);
        if (found != best.end() &&
            (found->second.path.size() < route.path.size() + 1 ||
             (found->second.path.size() == route.path.size() + 1 &&
              found->second.originTime >= route.originTime))) return;
        Route extended{{self}, route.originTime};
        extended.path.insert(extended.path.end(), route.path.begin(), route.path.end());
        best.insert_or_assign(destination, std::move(extended));
    }

    static Json Serialize(const Table& table, double now)
    {
        Json result = Json::array();
        for (const auto& [destination, route] : table)
        {
            if (Fresh(route, now))
                result.push_back({{"destination_id", destination}, {"path", route.path},
                                  {"origin_time_s", route.originTime}});
        }
        return result;
    }

private:
    static uint32_t ReadId(const Json& value)
    {
        if (!value.is_number_integer() || value.get<int64_t>() < 0 ||
            value.get<uint64_t>() > UINT32_MAX)
            throw std::runtime_error("Invalid destination advertisement node ID");
        return value.get<uint32_t>();
    }
};
