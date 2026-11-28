#pragma once

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/wifi-module.h"
#include "ns3/propagation-module.h"
#include "ns3/aodv-module.h"
#include "ns3/olsr-module.h"
#include "ns3/applications-module.h"
#include "ns3/flow-monitor-module.h"

#include "manet-telemetry.h"
#include "manet-discovery.h"
#include "manet-routing.h"
#include "manet-mobility.h"
#include "manet-security.h"
#include "manet-route-diagnostics.h"
#include "manet-resources.h"

#include <nlohmann/json.hpp>

#include <map>
#include <vector>
#include <set>
#include <string>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <utility>

using namespace ns3;
using json = nlohmann::json;


class ManetNetwork
{
private:

    NodeContainer nodes;
    NetDeviceContainer devices;
    Ipv4InterfaceContainer interfaces;

    FlowMonitorHelper flowHelper;
    Ptr<FlowMonitor> monitor;

    ManetTelemetry telemetry;
    ManetDiscovery discovery;
    ManetMobility mobilityEngine;
    ManetSecurity security;
    ManetPacketAccounting accounting;
    ManetPacketAccounting backgroundAccounting{true};
    uint64_t backgroundDeliveredBytes = 0;
    ManetResources resources;
    bool sharedApplicationTraffic = false;
    bool destinationProgressEnabled = false;
    long double applicationDelayNs = 0;
    uint64_t applicationDeliveredBytes = 0;

    bool UsesApplicationAccounting() const
    {
        return customRouting || sharedApplicationTraffic;
    }
    ManetRouteDiagnostics routeDiagnostics;
    bool routeDiagnosticsEnabled = true;
    static constexpr std::size_t MAX_APPLICATION_TRACE_EVENTS = 1000;
    bool traceApplicationPackets = false;
    json applicationTrace = json::array();
    uint64_t omittedApplicationTraceEvents = 0;

    std::map<uint32_t, uint32_t> nodeIndex;
    std::map<Ipv4Address, uint32_t> addressToNode;

    std::vector<uint32_t> nodeIds;
    std::vector<std::string> nodeRoles;

    std::vector<Ptr<PacketSink>> sinks;
    std::vector<Ptr<PacketSink>> backgroundSinks;

    std::set<uint16_t> dataPorts;
    std::set<uint32_t> destinationIds;

    std::map<uint32_t, Ptr<ManetRoutingProtocol>>
        customProtocols;

    std::map<uint32_t, uint32_t>
        interfaceIndexes;

    std::string routingProtocol;

    bool customRouting = false;
    bool discoveryEnabled = true;
    bool running = false;

    double communicationRange = 250.0;
    double simulationDuration = 0.0;

    uint64_t appliedActions = 0;
    uint64_t actionBatches = 0;

    // Dynamic route expiration.

    EventId routeMaintenanceEvent;

    static constexpr double ROUTE_CHECK_INTERVAL = 0.1;

    uint64_t expiredRoutes = 0;

    // Geometric topology diagnostics.

    using Link = std::pair<uint32_t, uint32_t>;

    std::set<Link> previousGeometricLinks;

    bool topologyInitialized = false;

    uint64_t topologyChanges = 0;
    uint64_t linksAdded = 0;
    uint64_t linksRemoved = 0;


    struct CustomFlow
    {
        bool background = false;
        Ptr<Socket> socket;

        Ipv4Address destination;
        uint32_t destinationId = 0;

        uint16_t port = 0;
        uint32_t packetSize = 512;

        double intervalS = 0.04;
        double endTimeS = 0.0;

        EventId event;

        uint64_t attempted = 0;
        uint64_t accepted = 0;
        uint64_t rejected = 0;
    };

    std::vector<CustomFlow> customFlows;


    struct ValidatedAction
    {
        uint32_t nodeId;
        uint32_t destinationId;
        uint32_t nextHopId = 0;

        std::string decision;
    };


    Ipv4Address GetNodeAddress(
        uint32_t nodeId
    ) const
    {
        return interfaces.GetAddress(
            nodeIndex.at(nodeId)
        );
    }


    // =============================================
    // ACTIVE NEIGHBOR VALIDATION
    // =============================================

    bool IsActiveNeighbor(
        uint32_t nodeId,
        uint32_t neighborId
    ) const
    {
        if (!discoveryEnabled)
        {
            return false;
        }

        auto neighbors =
            discovery.GetNeighbors(nodeId, true);

        for (const auto& neighbor : neighbors)
        {
            if (
                neighbor.at("node_id")
                        .get<uint32_t>()
                == neighborId
            )
            {
                return true;
            }
        }

        return false;
    }


    // =============================================
    // EXPIRE ROUTES TO INACTIVE NEIGHBORS
    // =============================================

    void MaintainRoutes()
    {
        if (!running || !customRouting)
        {
            return;
        }

        for (
            const auto& [nodeId, protocol]
            : customProtocols
        )
        {
            std::vector<Ipv4Address> invalidRoutes;

            // Read once per node.

            std::set<uint32_t> activeNeighbors;

            auto neighbors =
                discovery.GetNeighbors(
                    nodeId,
                    true
                );

            for (const auto& neighbor : neighbors)
            {
                activeNeighbors.insert(

                    neighbor.at("node_id")
                            .get<uint32_t>()
                );
            }

            for (
                const auto& [destination, entry]
                : protocol->GetRoutes()
            )
            {
                auto it = addressToNode.find(
                    entry.nextHop
                );

                if (
                    it == addressToNode.end()
                    ||
                    !activeNeighbors.count(it->second)
                )
                {
                    invalidRoutes.push_back(
                        destination
                    );
                }
            }

            // Remove after iteration.

            for (auto destination : invalidRoutes)
            {
                if (
                    protocol->RemoveRoute(destination)
                )
                {
                    expiredRoutes++;
                }
            }
        }

        if (
            Simulator::Now().GetSeconds()
            + ROUTE_CHECK_INTERVAL
            < simulationDuration
        )
        {
            routeMaintenanceEvent =
                Simulator::Schedule(

                    Seconds(ROUTE_CHECK_INTERVAL),

                    &ManetNetwork::MaintainRoutes,

                    this
                );
        }
    }


    // =============================================
    // GEOMETRIC TOPOLOGY
    // =============================================

    std::set<Link> GetGeometricLinks() const
    {
        std::set<Link> result;

        for (
            uint32_t i = 0;
            i < nodes.GetN();
            i++
        )
        {
            for (
                uint32_t j = i + 1;
                j < nodes.GetN();
                j++
            )
            {
                double distance =
                    mobilityEngine.GetDistance(

                        nodes.Get(i),

                        nodes.Get(j)
                    );

                if (distance <= communicationRange)
                {
                    uint32_t first = nodeIds[i];
                    uint32_t second = nodeIds[j];

                    if (first > second)
                    {
                        std::swap(first, second);
                    }

                    result.insert({
                        first,
                        second
                    });
                }
            }
        }

        return result;
    }


    json UpdateTopologyStatistics(
        const std::set<Link>& currentLinks
    )
    {
        if (!topologyInitialized)
        {
            previousGeometricLinks = currentLinks;

            topologyInitialized = true;
        }
        else
        {
            if (
                currentLinks
                != previousGeometricLinks
            )
            {
                topologyChanges++;

                for (const auto& link : currentLinks)
                {
                    if (
                        !previousGeometricLinks.count(link)
                    )
                    {
                        linksAdded++;
                    }
                }

                for (
                    const auto& link
                    : previousGeometricLinks
                )
                {
                    if (!currentLinks.count(link))
                    {
                        linksRemoved++;
                    }
                }

                previousGeometricLinks =
                    currentLinks;
            }
        }

        return {

            {"geometric_link_count",
                currentLinks.size()},

            {"topology_changes",
                topologyChanges},

            {"links_added",
                linksAdded},

            {"links_removed",
                linksRemoved},

            {"expired_routes",
                expiredRoutes}
        };
    }


    // =============================================
    // CUSTOM APPLICATION SEND
    // =============================================

    void SendCustomPacket(uint32_t flowIndex)
    {
        auto& flow = customFlows.at(flowIndex);

        double now =
            Simulator::Now().GetSeconds();

        if (
            !running
            ||
            now + 1e-9 >= flow.endTimeS
        )
        {
            return;
        }

        flow.attempted++;

        auto packet =
            Create<Packet>(flow.packetSize);

        auto& ledger = flow.background ? backgroundAccounting : accounting;
        ledger.Register(packet, flow.destinationId);
        TraceApplicationPacket(packet, "attempted");

        int result = flow.socket->SendTo(

            packet,

            0,

            InetSocketAddress(
                flow.destination,
                flow.port
            )
        );

        if (result >= 0)
        {
            flow.accepted++;
        }
        else
        {
            flow.rejected++;
            ledger.Record(packet, ManetPacketAccounting::REJECTED);
            TraceApplicationPacket(packet, "rejected");
        }

        if (
            now + flow.intervalS
            < flow.endTimeS
        )
        {
            flow.event = Simulator::Schedule(

                Seconds(flow.intervalS),

                &ManetNetwork::SendCustomPacket,

                this,

                flowIndex
            );
        }
    }


    void TraceApplicationPacket(Ptr<const Packet> packet, const char* event)
    {
        if (!traceApplicationPackets) return;
        ManetApplicationTag tag;
        if (!packet || !packet->PeekPacketTag(tag) || tag.IsBackground()) return;
        if (applicationTrace.size() >= MAX_APPLICATION_TRACE_EVENTS)
        {
            ++omittedApplicationTraceEvents;
            return;
        }
        applicationTrace.push_back({
            {"packet_id", tag.packetId}, {"event", event},
            {"simulation_time_s", Simulator::Now().GetSeconds()}
        });
    }

    void OnApplicationReceive(Ptr<const Packet> packet, const Address&)
    {
        if (backgroundAccounting.Record(packet, ManetPacketAccounting::DELIVERED))
        {
            backgroundDeliveredBytes += packet->GetSize();
            return;
        }
        if (accounting.Record(packet, ManetPacketAccounting::DELIVERED) && sharedApplicationTraffic)
        {
            ManetApplicationTag tag;
            packet->PeekPacketTag(tag);
            applicationDelayNs += Simulator::Now().GetNanoSeconds() - tag.sentNs;
            applicationDeliveredBytes += packet->GetSize();
        }
        TraceApplicationPacket(packet, "delivered");
    }

    void OnIpDrop(const Ipv4Header&, Ptr<const Packet> packet,
                  Ipv4L3Protocol::DropReason reason, Ptr<Ipv4>, uint32_t)
    {
        if (routeDiagnosticsEnabled && reason == Ipv4L3Protocol::DROP_TTL_EXPIRED)
        {
            routeDiagnostics.TtlDrop(packet);
        }
        accounting.Record(packet, ManetPacketAccounting::IP_DROP);
        backgroundAccounting.Record(packet, ManetPacketAccounting::IP_DROP);
        const char* event = "ip_drop";
        if (reason == Ipv4L3Protocol::DROP_TTL_EXPIRED) event = "ttl_expired";
        if (reason == Ipv4L3Protocol::DROP_NO_ROUTE) event = "ip_no_route";
        TraceApplicationPacket(packet, event);
    }

    void OnIpSend(const Ipv4Header& header, Ptr<const Packet> packet, uint32_t)
    {
        if (header.GetProtocol() != 17 || !addressToNode.count(header.GetDestination()) ||
            packet->GetSize() < 8) return;
        UdpHeader udp;
        packet->PeekHeader(udp);
        if (dataPorts.count(udp.GetDestinationPort()))
        {
            routeDiagnostics.TagOutgoing(packet);
        }
    }

    void OnIpReceive(Ptr<const Packet> packet, Ptr<Ipv4> stack, uint32_t interface)
    {
        auto device = stack->GetNetDevice(interface);
        if (!DynamicCast<WifiNetDevice>(device)) return;
        routeDiagnostics.Receive(packet, device->GetNode()->GetId());
    }

    void InstallCustomFlow(
        uint32_t sourceIndex,
        uint32_t destinationIndex,
        uint16_t port,
        const json& flow,
        double duration
    )
    {
        CustomFlow state;
        state.background = flow.value("background_load", false);

        state.socket = Socket::CreateSocket(

            nodes.Get(sourceIndex),

            UdpSocketFactory::GetTypeId()
        );

        if (state.socket->Bind() != 0)
        {
            throw std::runtime_error(
                "Custom flow socket bind failed"
            );
        }

        state.destination =
            interfaces.GetAddress(
                destinationIndex
            );

        state.port = port;
        state.destinationId = nodeIds.at(destinationIndex);

        state.packetSize =
            flow.at("packet_size_bytes")
                .get<uint32_t>();

        double rate =
            flow.at("data_rate_kbps")
                .get<double>();

        if (!std::isfinite(rate) || rate <= 0)
        {
            throw std::runtime_error(
                "Invalid application data rate"
            );
        }

        state.intervalS =

            state.packetSize * 8.0
            / (rate * 1000.0);

        double start =
            flow.at("start_time_s")
                .get<double>();

        state.endTimeS =
            flow.at("end_time_s").is_null()
            ?
            duration
            :
            flow.at("end_time_s").get<double>();

        uint32_t index = customFlows.size();

        customFlows.push_back(state);

        double firstSend =
            start + state.intervalS;

        if (firstSend < state.endTimeS)
        {
            customFlows[index].event =
                Simulator::Schedule(

                    Seconds(firstSend),

                    &ManetNetwork::SendCustomPacket,

                    this,

                    index
                );
        }
    }


    void InstallNativeFlow(
        uint32_t sourceIndex,
        uint32_t destinationIndex,
        uint16_t port,
        const json& flow,
        double duration
    )
    {
        OnOffHelper source(

            "ns3::UdpSocketFactory",

            InetSocketAddress(

                interfaces.GetAddress(
                    destinationIndex
                ),

                port
            )
        );

        double rate =
            flow.at("data_rate_kbps")
                .get<double>();

        source.SetAttribute(

            "DataRate",

            DataRateValue(

                DataRate(
                    static_cast<uint64_t>(
                        rate * 1000
                    )
                )
            )
        );

        source.SetAttribute(

            "PacketSize",

            UintegerValue(

                flow.at("packet_size_bytes")
                    .get<uint32_t>()
            )
        );

        source.SetAttribute(

            "OnTime",

            StringValue(
                "ns3::ConstantRandomVariable"
                "[Constant=1]"
            )
        );

        source.SetAttribute(

            "OffTime",

            StringValue(
                "ns3::ConstantRandomVariable"
                "[Constant=0]"
            )
        );

        auto sourceApp =
            source.Install(
                nodes.Get(sourceIndex)
            );

        double start =
            flow.at("start_time_s")
                .get<double>();

        double end =
            flow.at("end_time_s").is_null()
            ?
            duration
            :
            flow.at("end_time_s").get<double>();

        sourceApp.Start(Seconds(start));
        sourceApp.Stop(Seconds(end));
    }


public:

    // =============================================
    // CONFIGURE NETWORK
    // =============================================

    void Configure(const json& config)
    {
        const auto& nodeConfigs =
            config.at("nodes");

        const auto& network =
            config.at("network");

        const auto& simulation =
            config.at("simulation");

        const auto& flows =
            config.at("traffic").at("flows");

        simulationDuration =
            simulation.at("duration_s")
                      .get<double>();

        communicationRange =
            config.at("communication_range_m")
                  .get<double>();

        discoveryEnabled =
            config.value(
                "discovery_enabled",
                true
            );

        routingProtocol =
            simulation.at("algorithm_id")
                      .get<std::string>();

        customRouting =
            routingProtocol == "custom";
        sharedApplicationTraffic = config.value("shared_application_traffic", false);
        traceApplicationPackets = config.value("trace_application_packets", false);
        telemetry.EnableApplicationPacketTrace(traceApplicationPackets);

        if (nodeConfigs.size() < 2)
        {
            throw std::runtime_error(
                "At least two nodes required"
            );
        }

        if (
            !std::isfinite(communicationRange)
            ||
            communicationRange <= 0
        )
        {
            throw std::runtime_error(
                "Invalid communication range"
            );
        }

        if (customRouting && !discoveryEnabled)
        {
            throw std::runtime_error(
                "Custom routing requires discovery"
            );
        }


        // Validate security before installing nodes or scheduling events.
        security.Configure(config, customRouting);

        // Random seed.

        RngSeedManager::SetSeed(

            simulation.at("seed")
                      .get<uint32_t>()
        );

        RngSeedManager::SetRun(1);


        // =========================================
        // CREATE NODES
        // =========================================

        nodes.Create(nodeConfigs.size());

        uint32_t index = 0;

        for (const auto& node : nodeConfigs)
        {
            uint32_t id =
                node.at("node_id")
                    .get<uint32_t>();

            if (nodeIndex.count(id))
            {
                throw std::runtime_error(
                    "Duplicate node ID"
                );
            }

            nodeIndex[id] = index++;

            nodeIds.push_back(id);

            nodeRoles.push_back(

                node.at("role")
                    .get<std::string>()
            );
        }


        // =========================================
        // MOBILITY ENGINE
        // =========================================

        mobilityEngine.Configure(
            config.at("mobility")
        );

        mobilityEngine.Install(
            nodes,
            nodeConfigs
        );


        // =========================================
        // WIRELESS CHANNEL
        // =========================================

        YansWifiChannelHelper channel;

        channel.SetPropagationDelay(
            "ns3::ConstantSpeedPropagationDelayModel"
        );

        channel.AddPropagationLoss(

            "ns3::LogDistancePropagationLossModel",

            "Exponent",

            DoubleValue(

                network.at("path_loss_exponent")
                       .get<double>()
            ),

            "ReferenceDistance",

            DoubleValue(1.0),

            "ReferenceLoss",

            DoubleValue(40.05)
        );

        channel.AddPropagationLoss(

            "ns3::RangePropagationLossModel",

            "MaxRange",

            DoubleValue(communicationRange)
        );


        // PHY.

        YansWifiPhyHelper phy;

        phy.SetChannel(channel.Create());

        double txPower =
            network.at("tx_power_dbm")
                   .get<double>();

        phy.Set(
            "TxPowerStart",
            DoubleValue(txPower)
        );

        phy.Set(
            "TxPowerEnd",
            DoubleValue(txPower)
        );

        phy.Set(

            "RxNoiseFigure",

            DoubleValue(

                network.at("noise_figure_db")
                       .get<double>()
            )
        );


        // MAC.

        WifiHelper wifi;

        wifi.SetStandard(WIFI_STANDARD_80211g);

        wifi.SetRemoteStationManager(

            "ns3::ConstantRateWifiManager",

            "DataMode",

            StringValue("ErpOfdmRate6Mbps"),

            "ControlMode",

            StringValue("ErpOfdmRate6Mbps")
        );

        WifiMacHelper mac;

        mac.SetType(

            "ns3::AdhocWifiMac",

            "QosSupported",

            BooleanValue(false)
        );

        devices = wifi.Install(
            phy,
            mac,
            nodes
        );
        resources.Install(network, nodeConfigs, nodes, devices);


        // Queue capacity.

        uint32_t maxQueuePackets =
            network.value(
                "max_queue_packets",
                100u
            );

        for (
            uint32_t i = 0;
            i < devices.GetN();
            i++
        )
        {
            auto device =
                DynamicCast<WifiNetDevice>(
                    devices.Get(i)
                );

            auto txop =
                device->GetMac()->GetTxop();

            if (
                txop
                &&
                txop->GetWifiMacQueue()
            )
            {
                txop->GetWifiMacQueue()
                    ->SetMaxSize(

                        QueueSize(

                            std::to_string(
                                maxQueuePackets
                            ) + "p"
                        )
                    );
            }
        }


        // Telemetry.

        telemetry.Install(
            devices,
            nodeIds
        );


        // =========================================
        // ROUTING PROTOCOL INSTALLATION
        // =========================================

        InternetStackHelper internet;

        AodvHelper aodv;
        OlsrHelper olsr;

        Ipv4StaticRoutingHelper staticRouting;
        Ipv4ListRoutingHelper nativeRouting;

        ManetRoutingHelper customHelper;

        if (customRouting)
        {
            internet.SetIpv6StackInstall(false);

            internet.SetRoutingHelper(
                customHelper
            );
        }
        else
        {
            nativeRouting.Add(
                staticRouting,
                0
            );

            if (routingProtocol == "aodv")
            {
                nativeRouting.Add(aodv, 10);
            }
            else if (routingProtocol == "olsr")
            {
                nativeRouting.Add(olsr, 10);
            }
            else
            {
                throw std::runtime_error(
                    "Unsupported routing protocol"
                );
            }

            internet.SetRoutingHelper(
                nativeRouting
            );
        }

        internet.Install(nodes);


        // IPv4 addressing.

        Ipv4AddressHelper ipv4;

        ipv4.SetBase(
            "10.1.0.0",
            "255.255.0.0"
        );

        interfaces = ipv4.Assign(devices);

        // Optional static ARP (opt-in). Simultaneous CBR starts can make two
        // sources' ARP requests collide on every synchronized retry, which
        // stalls a whole run in the IP layer for some seeds. Pre-populating
        // the neighbor caches removes this simulation artifact for all
        // algorithms alike. Default off keeps earlier results unchanged.
        if (network.value("static_arp", false))
        {
            NeighborCacheHelper neighborCache;
            neighborCache.PopulateNeighborCache();
        }


        // =========================================
        // CUSTOM ROUTING INSTANCE MAPPING
        // =========================================

        for (
            uint32_t i = 0;
            i < nodes.GetN();
            i++
        )
        {
            uint32_t nodeId =
                nodeIds[i];

            addressToNode[
                interfaces.GetAddress(i)
            ] = nodeId;

            if (!customRouting)
            {
                continue;
            }

            auto stack =
                nodes.Get(i)->GetObject<Ipv4>();

            auto protocol =
                DynamicCast<ManetRoutingProtocol>(

                    stack->GetRoutingProtocol()
                );

            if (!protocol)
            {
                throw std::runtime_error(
                    "Custom routing instance not found"
                );
            }

            int32_t interfaceIndex =
                stack->GetInterfaceForDevice(
                    devices.Get(i)
                );

            if (interfaceIndex < 0)
            {
                throw std::runtime_error(
                    "Wi-Fi interface not found"
                );
            }

            uint32_t wifiIndex =
                static_cast<uint32_t>(
                    interfaceIndex
                );

            stack->SetForwarding(
                wifiIndex,
                true
            );

            protocol->SetTransitFilter([this, nodeId](Ptr<const Packet> packet,
                                                       const Ipv4Header& header) {
                if (!security.ShouldDrop(nodeId, packet, header)) return false;
                accounting.Record(packet, ManetPacketAccounting::SECURITY_DROP);
                TraceApplicationPacket(packet, "security_drop");
                return true;
            });
            customProtocols[nodeId] =
                protocol;

            interfaceIndexes[nodeId] =
                wifiIndex;
        }


        // =========================================
        // NEIGHBOR DISCOVERY
        // =========================================

        if (discoveryEnabled)
        {
            destinationProgressEnabled = config.value("destination_progress", false);
            if (destinationProgressEnabled)
            {
                if (!customRouting)
                    throw std::runtime_error("Destination progress requires custom routing");
                std::set<uint32_t> advertised;
                for (const auto& flow : flows)
                    advertised.insert(flow.at("destination_id").get<uint32_t>());
                discovery.ConfigureDestinationAdvertisements(std::move(advertised));
            }
            discovery.Install(

                nodes,

                devices,

                interfaces,

                nodeIds,

                telemetry
            );

            discovery.Start();
        }


        // =========================================
        // APPLICATION TRAFFIC
        // =========================================

        uint32_t nextPort = 9000;

        for (const auto& flow : flows)
        {
            uint32_t sourceId =
                flow.at("source_id")
                    .get<uint32_t>();

            uint32_t destinationId =
                flow.at("destination_id")
                    .get<uint32_t>();

            uint32_t sourceIndex =
                nodeIndex.at(sourceId);

            uint32_t destinationIndex =
                nodeIndex.at(destinationId);

            destinationIds.insert(
                destinationId
            );

            if (nextPort == 9999)
            {
                nextPort++;
            }

            if (nextPort > 65535)
            {
                throw std::runtime_error(
                    "Too many flows"
                );
            }

            uint16_t port = nextPort++;

            const bool background = flow.value("background_load", false);
            if (!background) dataPorts.insert(port);


            // Receiver.

            PacketSinkHelper sink(

                "ns3::UdpSocketFactory",

                InetSocketAddress(

                    Ipv4Address::GetAny(),

                    port
                )
            );

            auto sinkApp =
                sink.Install(

                    nodes.Get(destinationIndex)
                );

            sinkApp.Start(Seconds(0));

            sinkApp.Stop(
                Seconds(simulationDuration)
            );

            auto& sinkGroup = background ? backgroundSinks : sinks;
            sinkGroup.push_back(

                DynamicCast<PacketSink>(
                    sinkApp.Get(0)
                )
            );


            if ((UsesApplicationAccounting() || background) && !sinkGroup.back()->TraceConnectWithoutContext("Rx",
                    MakeCallback(&ManetNetwork::OnApplicationReceive, this)))
                throw std::runtime_error("PacketSink Rx trace unavailable");

            // Sender.

            if (UsesApplicationAccounting() || background)
            {
                InstallCustomFlow(

                    sourceIndex,

                    destinationIndex,

                    port,

                    flow,

                    simulationDuration
                );
            }
            else
            {
                InstallNativeFlow(

                    sourceIndex,

                    destinationIndex,

                    port,

                    flow,

                    simulationDuration
                );
            }
        }

        for (const auto& flow : flows)
        {
            if (flow.at("packet_size_bytes").get<uint32_t>() > 1400)
            {
                routeDiagnosticsEnabled = false;
                break;
            }
        }
        for (auto node = nodes.Begin(); node != nodes.End(); ++node)
        {
            auto stack = (*node)->GetObject<Ipv4>();
            if ((UsesApplicationAccounting() || routeDiagnosticsEnabled || !backgroundSinks.empty()) &&
                !stack->TraceConnectWithoutContext("Drop", MakeCallback(&ManetNetwork::OnIpDrop, this)))
                throw std::runtime_error("IPv4 Drop trace unavailable");
            if (routeDiagnosticsEnabled &&
                (!stack->TraceConnectWithoutContext("SendOutgoing", MakeCallback(&ManetNetwork::OnIpSend, this)) ||
                 !stack->TraceConnectWithoutContext("Rx", MakeCallback(&ManetNetwork::OnIpReceive, this))))
                throw std::runtime_error("IPv4 routing diagnostic traces unavailable");
        }
        monitor = flowHelper.InstallAll();

        running = true;


        // Route expiration uses HELLO state,
        // not geometric ground truth.

        if (customRouting)
        {
            routeMaintenanceEvent =
                Simulator::Schedule(

                    Seconds(ROUTE_CHECK_INTERVAL),

                    &ManetNetwork::MaintainRoutes,

                    this
                );
        }
    }


    bool UsesCustomRouting() const
    {
        return customRouting;
    }


    // =============================================
    // ACTION VALIDATION AND APPLICATION
    // =============================================

    json ApplyActions(const json& actions)
    {
        if (!customRouting)
        {
            throw std::runtime_error(
                "ACTION requires custom routing"
            );
        }

        if (!actions.is_array())
        {
            throw std::runtime_error(
                "Actions must be an array"
            );
        }

        std::vector<ValidatedAction> validated;
        std::map<uint32_t, double> powers;

        std::set<
            std::pair<uint32_t, uint32_t>
        > uniqueKeys;

        // Validate complete batch first.

        for (const auto& action : actions)
        {
            ValidatedAction item;

            item.nodeId =
                action.at("node_id")
                      .get<uint32_t>();

            item.destinationId =
                action.at("destination_id")
                      .get<uint32_t>();

            item.decision =
                action.at("decision")
                      .get<std::string>();

            if (
                !customProtocols.count(
                    item.nodeId
                )
            )
            {
                throw std::runtime_error(
                    "Unknown action node"
                );
            }

            if (
                !destinationIds.count(
                    item.destinationId
                )
            )
            {
                throw std::runtime_error(
                    "Unknown flow destination"
                );
            }

            if (
                item.nodeId
                == item.destinationId
            )
            {
                throw std::runtime_error(
                    "Destination cannot forward to itself"
                );
            }

            auto key = std::make_pair(

                item.nodeId,

                item.destinationId
            );

            if (!uniqueKeys.insert(key).second)
            {
                throw std::runtime_error(
                    "Duplicate routing action"
                );
            }

            if (action.contains("tx_power_dbm") && !action["tx_power_dbm"].is_null())
            {
                const double power = action.at("tx_power_dbm").get<double>();
                resources.ValidatePower(item.nodeId, power);
                auto [it, inserted] = powers.emplace(item.nodeId, power);
                if (!inserted && it->second != power)
                    throw std::runtime_error("Conflicting TX power actions for the same node");
            }

            if (item.decision == "forward")
            {
                item.nextHopId =
                    action.at("next_hop_id")
                          .get<uint32_t>();

                if (
                    !nodeIndex.count(item.nextHopId)
                    ||
                    item.nodeId == item.nextHopId
                )
                {
                    throw std::runtime_error(
                        "Invalid next-hop node"
                    );
                }

                if (
                    !IsActiveNeighbor(

                        item.nodeId,

                        item.nextHopId
                    )
                )
                {
                    throw std::runtime_error(
                        "Next hop is not an active neighbor"
                    );
                }
            }
            else if (item.decision == "drop")
            {
                if (
                    action.contains("next_hop_id")
                    &&
                    !action["next_hop_id"].is_null()
                )
                {
                    throw std::runtime_error(
                        "DROP cannot contain a next hop"
                    );
                }
            }
            else
            {
                throw std::runtime_error(
                    "Unsupported routing decision"
                );
            }

            validated.push_back(item);
        }


        // Apply validated actions.

        for (const auto& item : validated)
        {
            auto protocol =
                customProtocols.at(
                    item.nodeId
                );

            Ipv4Address destination =
                GetNodeAddress(
                    item.destinationId
                );

            if (item.decision == "forward")
            {
                protocol->SetRoute(

                    destination,

                    GetNodeAddress(
                        item.nextHopId
                    ),

                    interfaceIndexes.at(
                        item.nodeId
                    )
                );
            }
            else
            {
                protocol->RemoveRoute(
                    destination
                );
            }
        }

        json appliedPower = json::object();
        for (const auto& [node, power] : powers)
        {
            resources.SetPower(node, power);
            appliedPower[std::to_string(node)] = resources.GetPower(node);
        }
        appliedActions += validated.size();

        actionBatches++;

        return {

            {"applied_count",
                validated.size()},
            {"applied_tx_power", appliedPower},

            {"total_applied_actions",
                appliedActions},

            {"action_batches",
                actionBatches},

            {"simulation_time_s",
                Simulator::Now().GetSeconds()}
        };
    }


    // =============================================
    // ROUTING SNAPSHOT
    // =============================================

    json GetRoutingSnapshot() const
    {
        json result = json::array();

        for (
            const auto& [nodeId, protocol]
            : customProtocols
        )
        {
            json routes = json::array();

            for (
                const auto& [destination, entry]
                : protocol->GetRoutes()
            )
            {
                routes.push_back({

                    {"destination_id",

                        addressToNode.at(destination)},

                    {"next_hop_id",

                        addressToNode.at(entry.nextHop)},

                    {"interface_index",

                        entry.interfaceIndex},

                    {"updated_at_s",

                        entry.updatedAt.GetSeconds()}
                });
            }

            auto stats =
                protocol->GetStatistics();

            result.push_back({

                {"node_id", nodeId},

                {"route_count", routes.size()},

                {"routes", routes},

                {"output_packets",
                    stats.outputPackets},

                {"forwarded_packets",
                    stats.forwardedPackets},

                {"locally_delivered_packets",
                    stats.locallyDeliveredPackets},

                {"no_route_packets",
                    stats.noRoutePackets}
            });
        }

        return result;
    }


    // =============================================
    // APPLICATION STATISTICS
    // =============================================

    json GetApplicationStatistics() const
    {
        if (!UsesApplicationAccounting())
        {
            return nullptr;
        }

        return accounting.Snapshot(sharedApplicationTraffic
            ? "shared_udp_application_datagrams" : "custom_application_datagrams");
    }


    // =============================================
    // NETWORK METRICS
    // =============================================

    json GetMetrics()
    {
        uint64_t sent = 0;
        uint64_t received = 0;
        uint64_t lost = 0;
        uint64_t forwarded = 0;
        uint64_t jitterSamples = 0;
        uint64_t payloadBytes = 0;

        double delaySeconds = 0.0;
        double jitterSeconds = 0.0;

        monitor->CheckForLostPackets();

        auto classifier =
            DynamicCast<Ipv4FlowClassifier>(

                flowHelper.GetClassifier()
            );

        for (
            const auto& [id, flow]
            : monitor->GetFlowStats()
        )
        {
            auto tuple =
                classifier->FindFlow(id);

            if (
                tuple.protocol != 17
                ||
                !dataPorts.count(
                    tuple.destinationPort
                )
            )
            {
                continue;
            }

            sent += flow.txPackets;
            received += flow.rxPackets;
            lost += flow.lostPackets;
            forwarded += flow.timesForwarded;

            delaySeconds +=
                flow.delaySum.GetSeconds();

            jitterSeconds +=
                flow.jitterSum.GetSeconds();

            if (flow.rxPackets > 1)
            {
                jitterSamples +=
                    flow.rxPackets - 1;
            }
        }

        if (UsesApplicationAccounting())
        {
            // Do not add FlowMonitor losses: they overlap confirmed drops.
            sent = accounting.Attempted();
            received = accounting.Get(ManetPacketAccounting::DELIVERED);
            lost = accounting.Dropped();
        }

        for (const auto& sink : sinks)
        {
            payloadBytes += sink->GetTotalRx();
        }
        if (sharedApplicationTraffic)
        {
            payloadBytes = applicationDeliveredBytes;
            delaySeconds = static_cast<double>(applicationDelayNs / 1.0e9L);
        }

        json delay = nullptr;
        json jitter = nullptr;
        json hops = nullptr;

        if (received > 0)
        {
            delay =

                delaySeconds * 1000.0

                / received;

            hops =

                1.0

                +

                static_cast<double>(forwarded)

                / received;
        }

        if (jitterSamples > 0)
        {
            jitter =

                jitterSeconds * 1000.0

                / jitterSamples;
        }
        const double energyConsumed = resources.TotalConsumed();

        json metrics = {

            {"simulation_time_s",

                Simulator::Now().GetSeconds()},

            {"packets_sent", sent},
            {"background_packets_sent", backgroundSinks.empty() ? json(nullptr) : json(backgroundAccounting.Attempted())},
            {"background_packets_received", backgroundSinks.empty() ? json(nullptr)
                : json(backgroundAccounting.Get(ManetPacketAccounting::DELIVERED))},
            {"background_packets_dropped", backgroundSinks.empty() ? json(nullptr) : json(backgroundAccounting.Dropped())},
            {"background_packets_pending", backgroundSinks.empty() ? json(nullptr)
                : json(backgroundAccounting.Get(ManetPacketAccounting::PENDING))},
            {"background_received_payload_bytes", backgroundSinks.empty() ? json(nullptr) : json(backgroundDeliveredBytes)},
            {"energy_consumed_j", resources.EnergyEnabled()
                ? json(energyConsumed) : json(nullptr)},
            {"energy_per_delivered_bit_j", resources.EnergyEnabled() && payloadBytes
                ? json(energyConsumed / (8.0 * payloadBytes)) : json(nullptr)},

            {"packets_received", received},

            {"packets_dropped", lost},

            {"packets_pending", UsesApplicationAccounting()
                ? json(accounting.Get(ManetPacketAccounting::PENDING)) : json(nullptr)},
            {"route_trace_packets", routeDiagnosticsEnabled ? json(routeDiagnostics.Tagged()) : json(nullptr)},
            {"route_loop_packets", routeDiagnosticsEnabled ? json(routeDiagnostics.Looped()) : json(nullptr)},
            {"ttl_drop_packets", routeDiagnosticsEnabled ? json(routeDiagnostics.TtlDrops()) : json(nullptr)},

            {"received_payload_bytes",

                payloadBytes},

            {"average_delay_ms", delay},

            {"jitter_ms", jitter},

            {"average_hop_count", hops}
        };
        metrics.update(telemetry.GetQueueMetrics());
        return metrics;
    }


    // =============================================
    // NETWORK SNAPSHOT
    // =============================================

    json GetSnapshot()
    {
        json nodeList = json::array();

        json links = json::array();

        json neighborTables =
            json::array();

        uint64_t helloPackets = 0;
        uint64_t helloBytes = 0;

        if (discoveryEnabled)
        {
            neighborTables =
                discovery.GetSnapshot();

            for (
                const auto& table
                : neighborTables
            )
            {
                helloPackets +=

                    table.at("hello_sent")
                         .get<uint64_t>();

                helloBytes +=

                    table.at("hello_bytes_sent")
                         .get<uint64_t>();
            }
        }


        // Mobility and telemetry data.

        for (
            uint32_t i = 0;
            i < nodes.GetN();
            i++
        )
        {
            uint32_t nodeId = nodeIds[i];

            json state =
                mobilityEngine.GetNodeState(
                    nodes.Get(i)
                );
            resources.AddNodeState(nodeId, state);

            state["node_id"] = nodeId;

            state["role"] = nodeRoles[i];

            state["queue_length"] =
                telemetry.GetQueueLength(nodeId);

            state["telemetry"] =
                telemetry.GetNodeStatistics(
                    nodeId
                );

            state["discovery"] =
                json::object();

            if (discoveryEnabled)
            {
                state["discovery"] =
                    discovery.GetNodeStatistics(
                        nodeId
                    );
            }

            nodeList.push_back(state);
        }


        // Current geometric candidate links.

        auto currentLinks =
            GetGeometricLinks();

        for (
            const auto& [source, target]
            : currentLinks
        )
        {
            links.push_back({

                source,

                target
            });
        }

        auto topologyStats =
            UpdateTopologyStatistics(
                currentLinks
            );


        return {

            {"simulation_time_s",

                Simulator::Now().GetSeconds()},

            {"nodes", nodeList},

            {"links", links},

            {"link_quality",

                telemetry.GetLinkStatistics()},

            {"neighbor_tables",

                neighborTables},

            {"discovery_enabled",

                discoveryEnabled},

            {"discovery_overhead", {

                {"hello_packets_sent",

                    helloPackets},

                {"hello_payload_bytes_sent",

                    helloBytes}
            }},

            {"mobility",

                mobilityEngine.GetConfiguration()},

            {"topology_statistics",

                topologyStats},

            {"routing_protocol",

                routingProtocol},

            {"routing_tables",

                GetRoutingSnapshot()},

            {"applied_actions",

                appliedActions},

            {"action_batches",

                actionBatches},

            {"application_statistics",

                GetApplicationStatistics()},

            // Evaluation ground truth, intentionally outside actor observations.
            {"security", security.Snapshot()},
            {"forwarding_evidence", telemetry.GetForwardingEvidence()},
            {"destination_progress_enabled", destinationProgressEnabled},
            {"tx_power_control_enabled", resources.PowerEnabled()},
            {"radio_energy_enabled", resources.EnergyEnabled()},
            {"background_load_enabled", !backgroundSinks.empty()},

            {"transmissions",

                telemetry.DrainTransmissions()},

            {"application_trace", DrainApplicationTrace()},
            {"omitted_transmission_events",

                telemetry.DrainOmittedEvents()}
        };
    }

    json DrainApplicationTrace()
    {
        if (!traceApplicationPackets) return nullptr;
        json result = {{"events", std::exchange(applicationTrace, json::array())},
                       {"omitted", std::exchange(omittedApplicationTraceEvents, 0)}};
        return result;
    }

    // =============================================
    // STOP SIMULATION
    // =============================================

    void Stop()
    {
        running = false;

        for (const auto& [nodeId, protocol] : customProtocols)
        {
            protocol->SetTransitFilter({});
        }
        for (auto node = nodes.Begin(); node != nodes.End(); ++node)
        {
            auto stack = (*node)->GetObject<Ipv4>();
            if (!stack) continue;
            stack->TraceDisconnectWithoutContext("Drop", MakeCallback(&ManetNetwork::OnIpDrop, this));
            stack->TraceDisconnectWithoutContext("SendOutgoing", MakeCallback(&ManetNetwork::OnIpSend, this));
            stack->TraceDisconnectWithoutContext("Rx", MakeCallback(&ManetNetwork::OnIpReceive, this));
        }
        for (const auto& sink : sinks)
            sink->TraceDisconnectWithoutContext("Rx", MakeCallback(&ManetNetwork::OnApplicationReceive, this));
        for (const auto& sink : backgroundSinks)
            sink->TraceDisconnectWithoutContext("Rx", MakeCallback(&ManetNetwork::OnApplicationReceive, this));

        Simulator::Cancel(
            routeMaintenanceEvent
        );

        if (discoveryEnabled)
        {
            discovery.Stop();
        }

        for (auto& flow : customFlows)
        {
            Simulator::Cancel(flow.event);

            if (flow.socket)
            {
                flow.socket->Close();

                flow.socket = nullptr;
            }
        }
    }
};
