#pragma once

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/wifi-module.h"
#include "ns3/wifi-mpdu.h"
#include "ns3/wifi-mac-header.h"
#include "ns3/mac48-address.h"
#include "manet-forwarding-evidence.h"
#include "manet-packet-accounting.h"

#include <nlohmann/json.hpp>

#include <map>
#include <algorithm>
#include <vector>
#include <cstdint>
#include <stdexcept>
#include <utility>
#include <cmath>

using namespace ns3;
using json = nlohmann::json;


// =================================================
// NODE TELEMETRY
// =================================================

struct NodeTelemetry
{
    uint64_t macTx = 0;
    uint64_t macRx = 0;

    uint64_t macTxDrop = 0;
    uint64_t macRxDrop = 0;

    uint64_t ackedMpdu = 0;
    uint64_t droppedMpdu = 0;
    uint64_t queueFailedEnqueueReports = 0;
    uint64_t queueExpiredReports = 0;
    uint32_t queuePeakPackets = 0;
};


// =================================================
// DIRECTED LINK TELEMETRY
// =================================================

struct LinkTelemetry
{
    uint64_t samples = 0;

    double lastRssiDbm = 0.0;
    double lastNoiseDbm = 0.0;
    double lastSinrDb = 0.0;

    double averageRssiDbm = 0.0;
    double averageNoiseDbm = 0.0;
    double averageSinrDb = 0.0;

    double ewmaRssiDbm = 0.0;
    double ewmaSinrDb = 0.0;

    double lastSeenS = 0.0;

    uint16_t frequencyMhz = 0;
};


// =================================================
// TELEMETRY ENGINE
// =================================================

class ManetTelemetry
{
private:

    static constexpr std::size_t MAX_EVENTS = 1000;

    static constexpr double EWMA_ALPHA = 0.2;

    std::map<uint32_t, NodeTelemetry> statistics;

    std::map<uint32_t, Ptr<WifiNetDevice>> wifiDevices;

    std::map<Mac48Address, uint32_t> addressToNode;

    std::map<
        std::pair<uint32_t, uint32_t>,
        LinkTelemetry
    > linkStatistics;

    json transmissions = json::array();

    uint64_t omittedEvents = 0;
    bool traceApplicationPackets = false;
    ManetForwardingEvidence forwardingEvidence;


    // =============================================
    // MAC TRACE CALLBACKS
    // =============================================

    static void OnMacTx(
        ManetTelemetry* self,
        uint32_t nodeId,
        Ptr<const Packet> packet
    )
    {
        self->statistics.at(nodeId).macTx++;
    }


    static void OnMacRx(
        ManetTelemetry* self,
        uint32_t nodeId,
        Ptr<const Packet> packet
    )
    {
        self->statistics.at(nodeId).macRx++;
    }


    static void OnMacTxDrop(
        ManetTelemetry* self,
        uint32_t nodeId,
        Ptr<const Packet> packet
    )
    {
        self->statistics.at(nodeId).macTxDrop++;
    }


    static void OnMacRxDrop(
        ManetTelemetry* self,
        uint32_t nodeId,
        Ptr<const Packet> packet
    )
    {
        self->statistics.at(nodeId).macRxDrop++;
    }


    // =============================================
    // MPDU TRANSMISSION TRACKING
    // =============================================

    void RecordTransmission(
        uint32_t sourceId,
        Ptr<const WifiMpdu> mpdu,
        bool success
    )
    {
        if (!mpdu)
        {
            return;
        }

        const auto& header = mpdu->GetHeader();

        if (!header.IsData())
        {
            return;
        }

        Mac48Address targetAddress =
            header.GetAddr1();

        if (targetAddress.IsGroup())
        {
            return;
        }

        auto it = addressToNode.find(
            targetAddress
        );

        if (it == addressToNode.end())
        {
            return;
        }

        uint32_t targetId = it->second;

        if (sourceId == targetId)
        {
            return;
        }

        if (transmissions.size() >= MAX_EVENTS)
        {
            omittedEvents++;

            return;
        }

        transmissions.push_back({

            {"source", sourceId},

            {"target", targetId},

            {"success", success},

            {"simulation_time_s",
                Simulator::Now().GetSeconds()},

            {"packet_size_bytes",
                mpdu->GetPacket()->GetSize()}
        });
        ManetApplicationTag tag;
        if (traceApplicationPackets && mpdu->GetPacket()->PeekPacketTag(tag) && !tag.IsBackground())
        {
            transmissions.back()["packet_id"] = tag.packetId;
            transmissions.back()["destination_id"] = tag.destinationId;
        }
    }


    static void OnAckedMpdu(
        ManetTelemetry* self,
        uint32_t nodeId,
        Ptr<const WifiMpdu> mpdu
    )
    {
        self->statistics.at(nodeId).ackedMpdu++;
        ManetApplicationTag tag;
        if (mpdu && mpdu->GetHeader().IsData() && mpdu->GetPacket()->PeekPacketTag(tag) &&
            !tag.IsBackground())
        {
            const auto neighbor = self->addressToNode.find(mpdu->GetHeader().GetAddr1());
            if (neighbor != self->addressToNode.end() && neighbor->second != tag.destinationId)
            {
                self->forwardingEvidence.Acknowledge(
                    nodeId, neighbor->second, tag.packetId, Simulator::Now().GetSeconds());
            }
        }

        self->RecordTransmission(
            nodeId,
            mpdu,
            true
        );
    }


    static void OnDroppedMpdu(
        ManetTelemetry* self,
        uint32_t nodeId,
        WifiMacDropReason reason,
        Ptr<const WifiMpdu> mpdu
    )
    {
        auto& stats = self->statistics.at(nodeId);
        ++stats.droppedMpdu;
        if (reason == WIFI_MAC_DROP_FAILED_ENQUEUE) ++stats.queueFailedEnqueueReports;
        if (reason == WIFI_MAC_DROP_EXPIRED_LIFETIME) ++stats.queueExpiredReports;

        self->RecordTransmission(
            nodeId,
            mpdu,
            false
        );
    }

    static void OnQueueEnqueue(ManetTelemetry* self, uint32_t nodeId,
                               WifiMacQueue* queue, Ptr<const WifiMpdu>)
    {
        auto& peak = self->statistics.at(nodeId).queuePeakPackets;
        peak = std::max(peak, queue->GetNPackets());
    }


    // =============================================
    // SIGNAL QUALITY MEASUREMENT
    // =============================================

    void RecordSignalMeasurement(
        uint32_t sourceId,
        uint32_t receiverId,
        double rssiDbm,
        double noiseDbm,
        uint16_t frequencyMhz
    )
    {
        if (sourceId == receiverId)
        {
            return;
        }

        if (
            !std::isfinite(rssiDbm) ||
            !std::isfinite(noiseDbm)
        )
        {
            return;
        }

        double sinrDb =
            rssiDbm - noiseDbm;

        if (!std::isfinite(sinrDb))
        {
            return;
        }

        auto key = std::make_pair(
            sourceId,
            receiverId
        );

        auto& stats = linkStatistics[key];

        stats.samples++;

        stats.lastRssiDbm = rssiDbm;
        stats.lastNoiseDbm = noiseDbm;
        stats.lastSinrDb = sinrDb;

        stats.frequencyMhz = frequencyMhz;

        stats.lastSeenS =
            Simulator::Now().GetSeconds();


        // Incremental arithmetic averages

        double count =
            static_cast<double>(stats.samples);

        stats.averageRssiDbm +=
            (rssiDbm - stats.averageRssiDbm)
            / count;

        stats.averageNoiseDbm +=
            (noiseDbm - stats.averageNoiseDbm)
            / count;

        stats.averageSinrDb +=
            (sinrDb - stats.averageSinrDb)
            / count;


        // Exponentially weighted moving average

        if (stats.samples == 1)
        {
            stats.ewmaRssiDbm = rssiDbm;
            stats.ewmaSinrDb = sinrDb;
        }
        else
        {
            stats.ewmaRssiDbm =

                EWMA_ALPHA * rssiDbm

                + (1.0 - EWMA_ALPHA)
                  * stats.ewmaRssiDbm;

            stats.ewmaSinrDb =

                EWMA_ALPHA * sinrDb

                + (1.0 - EWMA_ALPHA)
                  * stats.ewmaSinrDb;
        }
    }


    // =============================================
    // PHY MONITOR SNIFFER CALLBACK
    // =============================================

    static void OnMonitorSnifferRx(
        ManetTelemetry* self,
        uint32_t receiverId,
        Ptr<const Packet> packet,
        uint16_t channelFreqMhz,
        WifiTxVector txVector,
        MpduInfo mpduInfo,
        SignalNoiseDbm signalNoise,
        uint16_t staId
    )
    {
        if (!packet)
        {
            return;
        }

        // Current engine uses legacy 802.11g.
        // The packet starts with a Wi-Fi MAC header.

        WifiMacHeader header;

        if (packet->PeekHeader(header) == 0)
        {
            return;
        }

        // Data frames only.
        // Includes unicast and broadcast data.

        if (!header.IsData())
        {
            return;
        }

        Mac48Address sourceAddress =
            header.GetAddr2();

        auto it =
            self->addressToNode.find(
                sourceAddress
            );

        if (it == self->addressToNode.end())
        {
            return;
        }

        uint32_t sourceId = it->second;

        ManetApplicationTag tag;
        if (sourceId != receiverId && !header.GetAddr1().IsGroup() &&
            header.GetAddr1() != Mac48Address::ConvertFrom(
                self->wifiDevices.at(receiverId)->GetAddress()) &&
            packet->PeekPacketTag(tag) && !tag.IsBackground())
        {
            self->forwardingEvidence.Overhear(
                receiverId, sourceId, tag.packetId, Simulator::Now().GetSeconds());
        }

        self->RecordSignalMeasurement(

            sourceId,

            receiverId,

            signalNoise.signal,

            signalNoise.noise,

            channelFreqMhz
        );
    }


    // =============================================
    // LINK JSON SERIALIZATION
    // =============================================

    json LinkToJson(
        uint32_t sourceId,
        uint32_t receiverId,
        const LinkTelemetry& stats
    ) const
    {
        double age =

            Simulator::Now().GetSeconds()

            - stats.lastSeenS;

        return {

            {"source", sourceId},

            {"target", receiverId},

            {"samples", stats.samples},

            {"rssi_dbm",
                stats.lastRssiDbm},

            {"noise_dbm",
                stats.lastNoiseDbm},

            {"sinr_db",
                stats.lastSinrDb},

            {"average_rssi_dbm",
                stats.averageRssiDbm},

            {"average_noise_dbm",
                stats.averageNoiseDbm},

            {"average_sinr_db",
                stats.averageSinrDb},

            {"ewma_rssi_dbm",
                stats.ewmaRssiDbm},

            {"ewma_sinr_db",
                stats.ewmaSinrDb},

            {"frequency_mhz",
                stats.frequencyMhz},

            {"last_seen_s",
                stats.lastSeenS},

            {"age_s", age}
        };
    }


public:
    void EnableApplicationPacketTrace(bool enabled)
    {
        traceApplicationPackets = enabled;
    }

    json GetForwardingEvidence()
    {
        return forwardingEvidence.Snapshot(Simulator::Now().GetSeconds());
    }

    // =============================================
    // TELEMETRY INSTALLATION
    // =============================================

    void Install(
        const NetDeviceContainer& devices,
        const std::vector<uint32_t>& nodeIds
    )
    {
        if (devices.GetN() != nodeIds.size())
        {
            throw std::runtime_error(
                "Device and node count mismatch"
            );
        }

        statistics.clear();

        wifiDevices.clear();

        addressToNode.clear();
        forwardingEvidence = {};

        linkStatistics.clear();

        transmissions = json::array();

        omittedEvents = 0;


        // Register all devices

        for (uint32_t i = 0;
             i < devices.GetN();
             i++)
        {
            uint32_t nodeId = nodeIds[i];

            auto device =
                DynamicCast<WifiNetDevice>(
                    devices.Get(i)
                );

            if (!device)
            {
                throw std::runtime_error(
                    "Expected WifiNetDevice"
                );
            }

            statistics[nodeId] =
                NodeTelemetry{};

            wifiDevices[nodeId] = device;

            Mac48Address address =
                Mac48Address::ConvertFrom(
                    device->GetAddress()
                );

            addressToNode[address] = nodeId;
        }


        // Connect callbacks

        for (const auto& [nodeId, device] :
             wifiDevices)
        {
            auto mac = device->GetMac();

            auto phy = device->GetPhy();
            auto queue = GetQueue(nodeId);
            if (queue && !queue->TraceConnectWithoutContext("Enqueue",
                    MakeBoundCallback(&ManetTelemetry::OnQueueEnqueue, this, nodeId, PeekPointer(queue))))
                throw std::runtime_error("Wi-Fi MAC queue Enqueue trace is unavailable");


            bool txConnected =
                mac->TraceConnectWithoutContext(

                    "MacTx",

                    MakeBoundCallback(
                        &ManetTelemetry::OnMacTx,
                        this,
                        nodeId
                    )
                );


            bool rxConnected =
                mac->TraceConnectWithoutContext(

                    "MacRx",

                    MakeBoundCallback(
                        &ManetTelemetry::OnMacRx,
                        this,
                        nodeId
                    )
                );


            bool txDropConnected =
                mac->TraceConnectWithoutContext(

                    "MacTxDrop",

                    MakeBoundCallback(
                        &ManetTelemetry::OnMacTxDrop,
                        this,
                        nodeId
                    )
                );


            bool rxDropConnected =
                mac->TraceConnectWithoutContext(

                    "MacRxDrop",

                    MakeBoundCallback(
                        &ManetTelemetry::OnMacRxDrop,
                        this,
                        nodeId
                    )
                );


            bool ackConnected =
                mac->TraceConnectWithoutContext(

                    "AckedMpdu",

                    MakeBoundCallback(
                        &ManetTelemetry::OnAckedMpdu,
                        this,
                        nodeId
                    )
                );


            bool dropConnected =
                mac->TraceConnectWithoutContext(

                    "DroppedMpdu",

                    MakeBoundCallback(
                        &ManetTelemetry::OnDroppedMpdu,
                        this,
                        nodeId
                    )
                );


            bool signalConnected =
                phy->TraceConnectWithoutContext(

                    "MonitorSnifferRx",

                    MakeBoundCallback(
                        &ManetTelemetry::OnMonitorSnifferRx,
                        this,
                        nodeId
                    )
                );


            if (
                !txConnected ||
                !rxConnected ||
                !txDropConnected ||
                !rxDropConnected ||
                !ackConnected ||
                !dropConnected ||
                !signalConnected
            )
            {
                throw std::runtime_error(
                    "Failed to connect telemetry traces"
                );
            }
        }
    }


    // =============================================
    // QUEUE MEASUREMENT
    // =============================================

    Ptr<WifiMacQueue> GetQueue(uint32_t nodeId) const
    {
        const auto it = wifiDevices.find(nodeId);
        if (it == wifiDevices.end()) return nullptr;
        auto txop = it->second->GetMac()->GetTxop();
        if (!txop) return nullptr;
        return txop->GetWifiMacQueue();
    }

    json GetQueueLength(uint32_t nodeId) const
    {
        auto queue = GetQueue(nodeId);
        return queue ? json(queue->GetNPackets()) : json(nullptr);
    }

    json GetQueueMetrics() const
    {
        uint64_t failedEnqueue = 0;
        uint64_t expired = 0;
        uint32_t peak = 0;
        bool available = false;
        for (const auto& [nodeId, stats] : statistics)
        {
            if (!GetQueue(nodeId)) continue;
            available = true;
            failedEnqueue += stats.queueFailedEnqueueReports;
            expired += stats.queueExpiredReports;
            peak = std::max(peak, stats.queuePeakPackets);
        }
        return {
            {"mac_queue_failed_enqueue_reports", available ? json(failedEnqueue) : json(nullptr)},
            {"mac_queue_expired_reports", available ? json(expired) : json(nullptr)},
            {"mac_queue_peak_packets", available ? json(peak) : json(nullptr)}
        };
    }


    // =============================================
    // NODE STATISTICS
    // =============================================

    json GetNodeStatistics(
        uint32_t nodeId
    ) const
    {
        const auto& stats =
            statistics.at(nodeId);
        const auto queue = GetQueue(nodeId);

        return {

            {"node_id", nodeId},

            {"mac_tx", stats.macTx},

            {"mac_rx", stats.macRx},

            {"mac_tx_drop", stats.macTxDrop},

            {"mac_rx_drop", stats.macRxDrop},

            {"acked_mpdu", stats.ackedMpdu},

            {"dropped_mpdu", stats.droppedMpdu},

            {"queue_length", queue ? json(queue->GetNPackets()) : json(nullptr)},
            {"queue_capacity_packets", queue ? json(queue->GetMaxSize().GetValue()) : json(nullptr)},
            {"queue_peak_packets", queue ? json(stats.queuePeakPackets) : json(nullptr)},
            {"queue_failed_enqueue_reports", queue ? json(stats.queueFailedEnqueueReports) : json(nullptr)},
            {"queue_expired_reports", queue ? json(stats.queueExpiredReports) : json(nullptr)}
        };
    }


    json GetAllStatistics() const
    {
        json result = json::array();

        for (const auto& [nodeId, stats] :
             statistics)
        {
            result.push_back(
                GetNodeStatistics(nodeId)
            );
        }

        return result;
    }


    // =============================================
    // DIRECTED LINK STATISTICS
    // =============================================

    json GetLinkStatistics() const
    {
        json result = json::array();

        for (const auto& [key, stats] :
             linkStatistics)
        {
            result.push_back(

                LinkToJson(

                    key.first,

                    key.second,

                    stats
                )
            );
        }

        return result;
    }


    // =============================================
    // INCOMING LINK OBSERVATIONS
    // =============================================

    json GetIncomingLinks(
        uint32_t receiverId
    ) const
    {
        json result = json::array();

        for (const auto& [key, stats] :
             linkStatistics)
        {
            if (key.second != receiverId)
            {
                continue;
            }

            result.push_back(

                LinkToJson(

                    key.first,

                    key.second,

                    stats
                )
            );
        }

        return result;
    }


    // =============================================
    // TRANSMISSION EVENTS
    // =============================================

    json DrainTransmissions()
    {
        json result =
            std::move(transmissions);

        transmissions = json::array();

        return result;
    }


    uint64_t DrainOmittedEvents()
    {
        uint64_t result =
            omittedEvents;

        omittedEvents = 0;

        return result;
    }
};
