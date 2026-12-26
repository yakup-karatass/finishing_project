#pragma once
#include <cstdlib>
#include <string>
#include <algorithm>

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"
#include "ns3/wifi-module.h"

#include "manet-telemetry.h"
#include "manet-destination-advertisements.h"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <map>
#include <vector>
#include <deque>
#include <string>
#include <sstream>
#include <cmath>
#include <cstdint>
#include <stdexcept>

using namespace ns3;
using json = nlohmann::json;


// =================================================
// HELLO RECEIVE SAMPLE
// =================================================

struct HelloSample
{
    uint64_t sequence = 0;

    double receivedTimeS = 0.0;
};


// =================================================
// NEIGHBOR ENTRY
// =================================================

struct NeighborEntry
{
    uint32_t nodeId = 0;

    std::string ipAddress;

    uint64_t firstSequence = 0;

    uint64_t lastSequence = 0;

    uint64_t receivedHello = 0;

    double firstSeenS = 0.0;

    double lastSeenS = 0.0;

    double lastSentTimeS = 0.0;

    json reportedQueueLength = nullptr;

    json reportedReversePrr = nullptr;

    double reverseReportTimeS = -1.0;

    std::deque<HelloSample> samples;
    ManetDestinationAdvertisements::Table destinationRoutes;
};


// =================================================
// PER-NODE DISCOVERY STATE
// =================================================

struct DiscoveryNode
{
    uint32_t nodeId = 0;

    Ptr<Socket> socket;

    Ipv4Address ipAddress;

    uint64_t sequence = 0;

    uint64_t helloSent = 0;

    uint64_t helloReceived = 0;

    uint64_t helloSendErrors = 0;

    uint64_t helloBytesSent = 0;

    uint64_t helloBytesReceived = 0;

    EventId helloEvent;

    std::map<uint32_t, NeighborEntry> neighbors;
};


// =================================================
// DISCOVERY ENGINE
// =================================================

class ManetDiscovery
{
private:

    static constexpr uint16_t HELLO_PORT = 9999;

    static constexpr uint32_t PROTOCOL_VERSION = 2;

    static double LabEnv(const char* k,double d){const char* v=std::getenv(k);return v?std::atof(v):d;}
    inline static const double HELLO_INTERVAL = LabEnv("LAB_HELLO_INTERVAL",1.0);

    inline static const double NEIGHBOR_TIMEOUT = 3.5*std::max(1.0,HELLO_INTERVAL);

    static constexpr double PRR_WINDOW = 10.0;

    static constexpr uint64_t MIN_PRR_SAMPLES = 3;

    static constexpr uint32_t MAX_HELLO_SIZE = 32768;

    std::map<uint32_t, DiscoveryNode> states;

    std::map<Ipv4Address, uint32_t> ipToNode;

    ManetTelemetry* telemetry = nullptr;

    bool running = false;
    std::set<uint32_t> advertisedDestinations;

    json BuildDestinationAdvertisements(const DiscoveryNode& state, double now) const
    {
        ManetDestinationAdvertisements::Table best;
        if (advertisedDestinations.count(state.nodeId))
            best.emplace(state.nodeId, ManetDestinationAdvertisements::Route{{state.nodeId}, now});
        for (const auto& [id, neighbor] : state.neighbors)
        {
            if (!IsActive(neighbor)) continue;
            for (const auto& [destination, route] : neighbor.destinationRoutes)
            {
                if (ManetDestinationAdvertisements::Fresh(route, now))
                    ManetDestinationAdvertisements::Consider(best, state.nodeId, destination, route);
            }
        }
        return ManetDestinationAdvertisements::Serialize(best, now);
    }


    // =============================================
    // ACTIVE NEIGHBOR CHECK
    // =============================================

    bool IsActive(
        const NeighborEntry& neighbor
    ) const
    {
        double now =
            Simulator::Now().GetSeconds();

        return (
            now - neighbor.lastSeenS
            <= NEIGHBOR_TIMEOUT
        );
    }


    // =============================================
    // REMOVE OLD HELLO SAMPLES
    // =============================================

    void PruneSamples(
        NeighborEntry& neighbor
    )
    {
        double now =
            Simulator::Now().GetSeconds();

        double cutoff =
            now - PRR_WINDOW;

        while (
            !neighbor.samples.empty()
            &&
            neighbor.samples.front()
                .receivedTimeS <= cutoff
        )
        {
            neighbor.samples.pop_front();
        }
    }


    // =============================================
    // SLIDING WINDOW PRR
    // =============================================

    json CalculateIncomingPrr(
        const NeighborEntry& neighbor
    ) const
    {
        double now =
            Simulator::Now().GetSeconds();

        if (!IsActive(neighbor))
        {
            return nullptr;
        }

        double windowStart =
            std::max(
                neighbor.firstSeenS,
                now - PRR_WINDOW
            );

        double observationDuration =
            now - windowStart;

        if (
            observationDuration
            < (MIN_PRR_SAMPLES - 1)
                * HELLO_INTERVAL
        )
        {
            return nullptr;
        }

        uint64_t received = 0;

        for (const auto& sample :
             neighbor.samples)
        {
            bool insideWindow =
                sample.receivedTimeS >
                    now - PRR_WINDOW;

            if (insideWindow)
            {
                received++;
            }
        }

        // HELLO transmissions are periodic.
        // Estimate the number of opportunities
        // within the observation interval.

        uint64_t expected =
            static_cast<uint64_t>(
                std::floor(
                    observationDuration
                    / HELLO_INTERVAL
                )
            );

        if (
            windowStart == neighbor.firstSeenS
            &&
            observationDuration < PRR_WINDOW
        )
        {
            expected++;
        }

        expected =
            std::max(
                expected,
                received
            );

        if (expected < MIN_PRR_SAMPLES)
        {
            return nullptr;
        }

        return std::clamp(
            static_cast<double>(received)
            / expected,
            0.0,
            1.0
        );
    }


    // =============================================
    // OUTGOING PRR FROM REMOTE HELLO REPORT
    // =============================================

    json CalculateOutgoingPrr(
        const NeighborEntry& neighbor
    ) const
    {
        if (!IsActive(neighbor))
        {
            return nullptr;
        }

        if (
            neighbor.reportedReversePrr.is_null()
            ||
            neighbor.reverseReportTimeS < 0
        )
        {
            return nullptr;
        }

        double now =
            Simulator::Now().GetSeconds();

        if (
            now - neighbor.reverseReportTimeS
            > NEIGHBOR_TIMEOUT
        )
        {
            return nullptr;
        }

        return neighbor.reportedReversePrr;
    }


    // =============================================
    // BIDIRECTIONAL ETX
    // =============================================

    json CalculateEtx(
        const NeighborEntry& neighbor
    ) const
    {
        json incoming =
            CalculateIncomingPrr(neighbor);

        json outgoing =
            CalculateOutgoingPrr(neighbor);

        if (
            incoming.is_null()
            ||
            outgoing.is_null()
        )
        {
            return nullptr;
        }

        double product =
            incoming.get<double>()
            *
            outgoing.get<double>();

        if (product <= 0.0)
        {
            return nullptr;
        }

        return 1.0 / product;
    }


    // =============================================
    // BUILD LOCAL PRR REPORTS
    // =============================================

    json BuildPrrReports(
        const DiscoveryNode& state
    ) const
    {
        json reports = json::array();

        for (const auto& [neighborId, neighbor] :
             state.neighbors)
        {
            if (!IsActive(neighbor))
            {
                continue;
            }

            reports.push_back({

                {"node_id", neighborId},

                {"incoming_prr",
                    CalculateIncomingPrr(
                        neighbor
                    )}
            });
        }

        return reports;
    }


    // =============================================
    // SEND HELLO
    // =============================================

    void SendHello(uint32_t nodeId)
    {
        if (!running)
        {
            return;
        }

        auto& state =
            states.at(nodeId);

        state.sequence++;

        for (auto& [id, neighbor] :
             state.neighbors)
        {
            PruneSamples(neighbor);
        }

        json message = {

            {"type", "HELLO"},

            {"version", PROTOCOL_VERSION},

            {"node_id", nodeId},

            {"sequence", state.sequence},

            {"timestamp_s",
                Simulator::Now().GetSeconds()},

            {"queue_length",
                telemetry->GetQueueLength(nodeId)},

            {"prr_reports",
                BuildPrrReports(state)}
        };

        if (!advertisedDestinations.empty())
            message["destination_routes"] = BuildDestinationAdvertisements(state, Simulator::Now().GetSeconds());
        {const int pad=(int)LabEnv("LAB_HELLO_PAD",0); if(pad>0) message["pad"]=std::string(pad,'x');}
        std::string serialized = message.dump();

        if (
            serialized.size()
            <= MAX_HELLO_SIZE
        )
        {
            Ptr<Packet> packet =
                Create<Packet>(

                    reinterpret_cast<const uint8_t*>(
                        serialized.data()
                    ),

                    static_cast<uint32_t>(
                        serialized.size()
                    )
                );

            int sent =
                state.socket->SendTo(

                    packet,

                    0,

                    InetSocketAddress(

                        Ipv4Address("10.1.255.255"),

                        HELLO_PORT
                    )
                );

            if (sent >= 0)
            {
                state.helloSent++;

                state.helloBytesSent += sent;
            }
            else
            {
                state.helloSendErrors++;
            }
        }
        else
        {
            state.helloSendErrors++;
        }

        state.helloEvent =
            Simulator::Schedule(

                Seconds(HELLO_INTERVAL),

                &ManetDiscovery::SendHello,

                this,

                nodeId
            );
    }


    // =============================================
    // RECEIVE CALLBACK
    // =============================================

    static void OnReceiveHello(

        ManetDiscovery* self,

        uint32_t receiverId,

        Ptr<Socket> socket
    )
    {
        self->ReceiveHello(
            receiverId,
            socket
        );
    }


    // =============================================
    // VALIDATE REMOTE PRR REPORT
    // =============================================

    void ReadReversePrr(

        NeighborEntry& neighbor,

        uint32_t receiverId,

        const json& message
    )
    {
        neighbor.reportedReversePrr = nullptr;

        neighbor.reverseReportTimeS = -1.0;

        if (
            !message.contains("prr_reports")
            ||
            !message["prr_reports"].is_array()
        )
        {
            return;
        }

        for (const auto& report :
             message["prr_reports"])
        {
            if (
                !report.is_object()
                ||
                !report.contains("node_id")
                ||
                !report["node_id"].is_number_unsigned()
            )
            {
                continue;
            }

            if (
                report["node_id"].get<uint32_t>()
                != receiverId
            )
            {
                continue;
            }

            if (
                !report.contains("incoming_prr")
                ||
                !report["incoming_prr"].is_number()
            )
            {
                continue;
            }

            double prr =
                report["incoming_prr"]
                      .get<double>();

            if (
                !std::isfinite(prr)
                ||
                prr < 0.0
                ||
                prr > 1.0
            )
            {
                continue;
            }

            neighbor.reportedReversePrr =
                prr;

            neighbor.reverseReportTimeS =
                Simulator::Now().GetSeconds();

            break;
        }
    }


    // =============================================
    // RECEIVE HELLO PACKETS
    // =============================================

    void ReceiveHello(

        uint32_t receiverId,

        Ptr<Socket> socket
    )
    {
        Address senderAddress;

        Ptr<Packet> packet;

        while (
            (packet =
                socket->RecvFrom(senderAddress))
        )
        {
            if (!running)
            {
                continue;
            }

            if (
                packet->GetSize() == 0
                ||
                packet->GetSize() > MAX_HELLO_SIZE
            )
            {
                continue;
            }

            if (
                !InetSocketAddress::IsMatchingType(
                    senderAddress
                )
            )
            {
                continue;
            }

            auto sender =
                InetSocketAddress::ConvertFrom(
                    senderAddress
                );

            std::vector<uint8_t> buffer(
                packet->GetSize()
            );

            packet->CopyData(
                buffer.data(),
                buffer.size()
            );

            std::string serialized(
                buffer.begin(),
                buffer.end()
            );

            json message =
                json::parse(
                    serialized,
                    nullptr,
                    false
                );

            if (
                message.is_discarded()
                ||
                !message.is_object()
            )
            {
                continue;
            }

            try
            {
                if (
                    message.at("type") != "HELLO"
                    ||
                    message.at("version")
                        != PROTOCOL_VERSION
                )
                {
                    continue;
                }

                uint32_t senderId =
                    message.at("node_id")
                           .get<uint32_t>();

                uint64_t sequence =
                    message.at("sequence")
                           .get<uint64_t>();

                double sentTime =
                    message.at("timestamp_s")
                           .get<double>();

                double now =
                    Simulator::Now().GetSeconds();

                if (
                    senderId == receiverId
                    ||
                    sequence == 0
                    ||
                    !std::isfinite(sentTime)
                    ||
                    sentTime < 0.0
                    ||
                    sentTime > now + 1e-9
                )
                {
                    continue;
                }

                // Identity mapping is not authentication.

                auto sourceIp =
                    sender.GetIpv4();

                auto sourceIt =
                    ipToNode.find(sourceIp);

                if (
                    sourceIt == ipToNode.end()
                    ||
                    sourceIt->second != senderId
                )
                {
                    continue;
                }

                auto& receiver =
                    states.at(receiverId);

                auto existing =
                    receiver.neighbors.find(
                        senderId
                    );

                bool newNeighbor =
                    existing ==
                    receiver.neighbors.end();

                bool expiredNeighbor =
                    !newNeighbor
                    &&
                    !IsActive(existing->second);

                if (
                    newNeighbor
                    ||
                    expiredNeighbor
                )
                {
                    NeighborEntry entry;

                    entry.nodeId = senderId;

                    entry.firstSequence =
                        sequence;

                    entry.firstSeenS = now;

                    entry.lastSeenS = now;

                    receiver.neighbors[senderId] =
                        entry;
                }
                else if (
                    sequence
                    <= existing->second.lastSequence
                )
                {
                    continue;
                }

                auto& neighbor =
                    receiver.neighbors.at(
                        senderId
                    );

                neighbor.lastSequence =
                    sequence;

                neighbor.receivedHello++;

                neighbor.lastSeenS = now;

                neighbor.lastSentTimeS =
                    sentTime;

                neighbor.samples.push_back({

                    sequence,

                    now
                });

                PruneSamples(neighbor);

                json queue =
                    message.value(

                        "queue_length",

                        json(nullptr)
                    );

                if (
                    queue.is_number_integer()
                    &&
                    queue.get<double>() >= 0
                )
                {
                    neighbor.reportedQueueLength =
                        queue;
                }
                else
                {
                    neighbor.reportedQueueLength =
                        nullptr;
                }

                ReadReversePrr(

                    neighbor,

                    receiverId,

                    message
                );

                std::ostringstream stream;

                stream << sourceIp;

                neighbor.ipAddress =
                    stream.str();

                receiver.helloReceived++;
                if (!advertisedDestinations.empty())
                    neighbor.destinationRoutes = ManetDestinationAdvertisements::Read(
                        message.value("destination_routes", json::array()),
                        advertisedDestinations, senderId, receiverId, now);

                receiver.helloBytesReceived +=
                    packet->GetSize();
            }

            catch (const std::exception&)
            {
                continue;
            }
        }
    }


    // =============================================
    // SERIALIZE NEIGHBOR
    // =============================================

    json NeighborToJson(
        const NeighborEntry& neighbor
    ) const
    {
        double now =
            Simulator::Now().GetSeconds();

        double age =
            now - neighbor.lastSeenS;

        uint64_t sequenceSpan =

            neighbor.lastSequence
            -
            neighbor.firstSequence
            +
            1;

        uint64_t missing =
            sequenceSpan >= neighbor.receivedHello
            ?
            sequenceSpan - neighbor.receivedHello
            :
            0;

        return {

            {"node_id",
                neighbor.nodeId},

            {"ip_address",
                neighbor.ipAddress},

            {"first_sequence",
                neighbor.firstSequence},

            {"last_sequence",
                neighbor.lastSequence},

            {"received_hello",
                neighbor.receivedHello},

            {"sequence_span",
                sequenceSpan},

            {"missing_hello_in_span",
                missing},

            {"first_seen_s",
                neighbor.firstSeenS},

            {"last_seen_s",
                neighbor.lastSeenS},

            {"last_sent_time_s",
                neighbor.lastSentTimeS},

            {"age_s", age},

            {"active",
                IsActive(neighbor)},

            {"reported_queue_length",
                neighbor.reportedQueueLength},

            {"incoming_prr",
                CalculateIncomingPrr(neighbor)},

            {"outgoing_prr",
                CalculateOutgoingPrr(neighbor)},

            {"etx",
                CalculateEtx(neighbor)},

            {"destination_routes", ManetDestinationAdvertisements::Serialize(neighbor.destinationRoutes, now)},
            {"prr_window_s",
                PRR_WINDOW}
        };
    }


public:
    void ConfigureDestinationAdvertisements(std::set<uint32_t> destinations)
    {
        if (destinations.size() > ManetDestinationAdvertisements::MAX_DESTINATIONS)
            throw std::runtime_error("Destination advertisements support at most eight destinations");
        advertisedDestinations = std::move(destinations);
    }

    // =============================================
    // INSTALL SOCKETS
    // =============================================

    void Install(

        const NodeContainer& nodes,

        const NetDeviceContainer& devices,

        const Ipv4InterfaceContainer& interfaces,

        const std::vector<uint32_t>& nodeIds,

        ManetTelemetry& telemetryEngine
    )
    {
        if (
            nodes.GetN() != nodeIds.size()
            ||
            nodes.GetN() != devices.GetN()
            ||
            nodes.GetN() != interfaces.GetN()
        )
        {
            throw std::runtime_error(
                "Discovery container mismatch"
            );
        }

        telemetry = &telemetryEngine;

        states.clear();

        ipToNode.clear();

        for (
            uint32_t i = 0;
            i < nodes.GetN();
            i++
        )
        {
            uint32_t nodeId = nodeIds[i];

            DiscoveryNode state;

            state.nodeId = nodeId;

            state.ipAddress =
                interfaces.GetAddress(i);

            ipToNode[state.ipAddress] =
                nodeId;

            states[nodeId] = state;
        }

        for (
            uint32_t i = 0;
            i < nodes.GetN();
            i++
        )
        {
            uint32_t nodeId = nodeIds[i];

            auto& state =
                states.at(nodeId);

            state.socket =
                Socket::CreateSocket(

                    nodes.Get(i),

                    UdpSocketFactory::GetTypeId()
                );

            state.socket->BindToNetDevice(
                devices.Get(i)
            );

            state.socket->SetAllowBroadcast(
                true
            );

            state.socket->SetIpTtl(1);

            int result =
                state.socket->Bind(

                    InetSocketAddress(

                        Ipv4Address::GetAny(),

                        HELLO_PORT
                    )
                );

            if (result != 0)
            {
                throw std::runtime_error(
                    "HELLO socket bind failed"
                );
            }

            state.socket->SetRecvCallback(

                MakeBoundCallback(

                    &ManetDiscovery::OnReceiveHello,

                    this,

                    nodeId
                )
            );
        }
    }


    // =============================================
    // START DISCOVERY
    // =============================================

    void Start()
    {
        if (running)
        {
            return;
        }

        running = true;

        auto jitter =
            CreateObject<UniformRandomVariable>();

        for (auto& [nodeId, state] :
             states)
        {
            double offset =
                jitter->GetValue(
                    0.0,
                    0.2
                );

            state.helloEvent =
                Simulator::Schedule(

                    Seconds(0.2 + offset),

                    &ManetDiscovery::SendHello,

                    this,

                    nodeId
                );
        }
    }


    // =============================================
    // STOP DISCOVERY
    // =============================================

    void Stop()
    {
        running = false;

        for (auto& [nodeId, state] :
             states)
        {
            Simulator::Cancel(
                state.helloEvent
            );

            if (state.socket)
            {
                state.socket->Close();

                state.socket = nullptr;
            }
        }
    }


    // =============================================
    // LOCAL NEIGHBOR TABLE
    // =============================================

    json GetNeighbors(

        uint32_t nodeId,

        bool activeOnly = true
    ) const
    {
        json result = json::array();

        const auto& state =
            states.at(nodeId);

        for (const auto& [neighborId, neighbor] :
             state.neighbors)
        {
            if (
                activeOnly
                &&
                !IsActive(neighbor)
            )
            {
                continue;
            }

            result.push_back(
                NeighborToJson(neighbor)
            );
        }

        return result;
    }


    // =============================================
    // NODE DISCOVERY STATISTICS
    // =============================================

    json GetNodeStatistics(
        uint32_t nodeId
    ) const
    {
        const auto& state =
            states.at(nodeId);

        json neighbors =
            GetNeighbors(nodeId);

        return {

            {"node_id",
                nodeId},

            {"hello_sent",
                state.helloSent},

            {"hello_received",
                state.helloReceived},

            {"hello_send_errors",
                state.helloSendErrors},

            {"hello_bytes_sent",
                state.helloBytesSent},

            {"hello_bytes_received",
                state.helloBytesReceived},

            {"neighbor_count",
                neighbors.size()},

            {"known_neighbor_count",
                state.neighbors.size()},

            {"neighbors",
                neighbors}
        };
    }


    // =============================================
    // DISCOVERY SNAPSHOT
    // =============================================

    json GetSnapshot() const
    {
        json result = json::array();

        for (const auto& [nodeId, state] :
             states)
        {
            result.push_back(
                GetNodeStatistics(nodeId)
            );
        }

        return result;
    }
};
