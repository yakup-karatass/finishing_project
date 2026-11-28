#pragma once

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"

#include <map>
#include <functional>
#include <cstdint>
#include <stdexcept>

namespace ns3
{

struct ManetRouteEntry
{
    Ipv4Address destination;
    Ipv4Address nextHop;

    uint32_t interfaceIndex = 0;

    Time updatedAt;
};


struct ManetRoutingStatistics
{
    uint64_t outputPackets = 0;
    uint64_t forwardedPackets = 0;
    uint64_t locallyDeliveredPackets = 0;
    uint64_t noRoutePackets = 0;
};


class ManetRoutingProtocol : public Ipv4RoutingProtocol
{
private:

    Ptr<Ipv4> m_ipv4;

    std::map<Ipv4Address, ManetRouteEntry> m_routes;

    ManetRoutingStatistics m_statistics;

    std::function<bool(Ptr<const Packet>, const Ipv4Header&)> m_transitFilter;


    // Check whether the output interface is usable.

    bool IsInterfaceValid(uint32_t index) const
    {
        return m_ipv4
            && index < m_ipv4->GetNInterfaces()
            && m_ipv4->IsUp(index)
            && m_ipv4->GetNAddresses(index) > 0;
    }


    // Check whether an IP address belongs to this node.

    bool IsLocalAddress(Ipv4Address address) const
    {
        if (!m_ipv4)
        {
            return false;
        }

        for (uint32_t i = 0;
             i < m_ipv4->GetNInterfaces();
             i++)
        {
            for (uint32_t j = 0;
                 j < m_ipv4->GetNAddresses(i);
                 j++)
            {
                if (m_ipv4->GetAddress(i, j).GetLocal()
                    == address)
                {
                    return true;
                }
            }
        }

        return false;
    }


    // Construct an ns-3 IPv4 route.

    Ptr<Ipv4Route> BuildRoute(
        const ManetRouteEntry& entry,
        Ptr<NetDevice> requestedDevice = nullptr
    ) const
    {
        uint32_t index = entry.interfaceIndex;

        if (!IsInterfaceValid(index))
        {
            return nullptr;
        }

        auto device = m_ipv4->GetNetDevice(index);

        if (requestedDevice &&
            requestedDevice != device)
        {
            return nullptr;
        }

        auto route = Create<Ipv4Route>();

        route->SetDestination(entry.destination);

        route->SetGateway(entry.nextHop);

        route->SetSource(
            m_ipv4->GetAddress(index, 0).GetLocal()
        );

        route->SetOutputDevice(device);

        return route;
    }


    // Exact destination-based routing lookup.

    Ptr<Ipv4Route> LookupRoute(
        Ipv4Address destination,
        Ptr<NetDevice> requestedDevice = nullptr
    ) const
    {
        auto it = m_routes.find(destination);

        if (it == m_routes.end())
        {
            return nullptr;
        }

        return BuildRoute(
            it->second,
            requestedDevice
        );
    }


    // Allow local broadcast for HELLO discovery.

    Ptr<Ipv4Route> BuildBroadcastRoute(
        Ipv4Address destination,
        Ptr<NetDevice> requestedDevice
    ) const
    {
        if (!m_ipv4)
        {
            return nullptr;
        }

        for (uint32_t i = 0;
             i < m_ipv4->GetNInterfaces();
             i++)
        {
            if (!IsInterfaceValid(i))
            {
                continue;
            }

            auto device = m_ipv4->GetNetDevice(i);

            if (requestedDevice &&
                requestedDevice != device)
            {
                continue;
            }

            for (uint32_t j = 0;
                 j < m_ipv4->GetNAddresses(i);
                 j++)
            {
                auto address = m_ipv4->GetAddress(i, j);

                if (address.GetLocal() ==
                    Ipv4Address::GetLoopback())
                {
                    continue;
                }

                if (!destination.IsBroadcast() &&
                    destination != address.GetBroadcast())
                {
                    continue;
                }

                auto route = Create<Ipv4Route>();

                route->SetDestination(destination);

                route->SetSource(address.GetLocal());

                route->SetGateway(
                    Ipv4Address::GetAny()
                );

                route->SetOutputDevice(device);

                return route;
            }
        }

        return nullptr;
    }


public:

    static TypeId GetTypeId()
    {
        static TypeId tid =
            TypeId("ns3::ManetRoutingProtocol")

            .SetParent<Ipv4RoutingProtocol>()

            .SetGroupName("Internet")

            .AddConstructor<ManetRoutingProtocol>();

        return tid;
    }


    // true means deliberately consumed/dropped, with no ICMP route error.
    void SetTransitFilter(std::function<bool(Ptr<const Packet>, const Ipv4Header&)> filter)
    {
        m_transitFilter = std::move(filter);
    }

    ManetRoutingProtocol() = default;

    ~ManetRoutingProtocol() override = default;


    // =============================================
    // DYNAMIC ROUTING TABLE
    // =============================================

    void SetRoute(
        Ipv4Address destination,
        Ipv4Address nextHop,
        uint32_t interfaceIndex
    )
    {
        if (!IsInterfaceValid(interfaceIndex))
        {
            throw std::runtime_error(
                "Invalid output interface"
            );
        }

        if (destination == Ipv4Address::GetAny()
            || destination.IsBroadcast()
            || destination.IsMulticast()
            || IsLocalAddress(destination))
        {
            throw std::runtime_error(
                "Invalid destination address"
            );
        }

        if (nextHop == Ipv4Address::GetAny()
            || nextHop.IsBroadcast()
            || nextHop.IsMulticast()
            || IsLocalAddress(nextHop))
        {
            throw std::runtime_error(
                "Invalid next-hop address"
            );
        }

        auto address = m_ipv4->GetAddress(
            interfaceIndex, 0
        );

        auto subnet = address.GetLocal().CombineMask(
            address.GetMask()
        );

        if (nextHop.CombineMask(address.GetMask())
                != subnet
            || nextHop == address.GetBroadcast()
            || nextHop == subnet
            || destination == address.GetBroadcast())
        {
            throw std::runtime_error(
                "Invalid on-link next hop or destination"
            );
        }

        ManetRouteEntry entry;

        entry.destination = destination;

        entry.nextHop = nextHop;

        entry.interfaceIndex = interfaceIndex;

        entry.updatedAt = Simulator::Now();

        m_routes[destination] = entry;
    }


    bool RemoveRoute(Ipv4Address destination)
    {
        return m_routes.erase(destination) > 0;
    }


    void ClearRoutes()
    {
        m_routes.clear();
    }


    bool HasRoute(Ipv4Address destination) const
    {
        return m_routes.count(destination) > 0;
    }


    uint32_t GetRouteCount() const
    {
        return static_cast<uint32_t>(
            m_routes.size()
        );
    }


    const std::map<Ipv4Address, ManetRouteEntry>&
    GetRoutes() const
    {
        return m_routes;
    }


    ManetRoutingStatistics GetStatistics() const
    {
        return m_statistics;
    }


    // =============================================
    // SOURCE NODE ROUTING
    // =============================================

    Ptr<Ipv4Route> RouteOutput(
        Ptr<Packet> packet,
        const Ipv4Header& header,
        Ptr<NetDevice> outputDevice,
        Socket::SocketErrno& socketError
    ) override
    {
        Ipv4Address destination =
            header.GetDestination();

        auto broadcastRoute = BuildBroadcastRoute(
            destination,
            outputDevice
        );

        if (broadcastRoute)
        {
            socketError = Socket::ERROR_NOTERROR;

            return broadcastRoute;
        }

        auto route = LookupRoute(
            destination,
            outputDevice
        );

        if (!route)
        {
            socketError =
                Socket::ERROR_NOROUTETOHOST;

            if (packet)
            {
                m_statistics.noRoutePackets++;
            }

            return nullptr;
        }

        socketError = Socket::ERROR_NOTERROR;

        if (packet)
        {
            m_statistics.outputPackets++;
        }

        return route;
    }


    // =============================================
    // FORWARDING AND LOCAL DELIVERY
    // =============================================

    bool RouteInput(
        Ptr<const Packet> packet,
        const Ipv4Header& header,
        Ptr<const NetDevice> inputDevice,
        const UnicastForwardCallback& ucb,
        const MulticastForwardCallback& mcb,
        const LocalDeliverCallback& lcb,
        const ErrorCallback& ecb
    ) override
    {
        if (!m_ipv4)
        {
            return false;
        }

        int32_t inputInterface =
            m_ipv4->GetInterfaceForDevice(
                inputDevice
            );

        if (inputInterface < 0)
        {
            return false;
        }

        uint32_t index =
            static_cast<uint32_t>(inputInterface);

        Ipv4Address destination =
            header.GetDestination();


        // Deliver packets addressed to this node.

        if (m_ipv4->IsDestinationAddress(
                destination, index))
        {
            if (lcb.IsNull())
            {
                return false;
            }

            m_statistics.locallyDeliveredPackets++;

            lcb(packet, header, index);

            return true;
        }


        // Multicast forwarding is not supported.

        if (destination.IsMulticast()
            || destination.IsBroadcast())
        {
            return false;
        }


        // Verify forwarding is enabled.

        if (!m_ipv4->IsForwarding(index))
        {
            m_statistics.noRoutePackets++;

            if (!ecb.IsNull())
            {
                ecb(
                    packet,
                    header,
                    Socket::ERROR_NOROUTETOHOST
                );
            }

            return true;
        }


        // Local and broadcast traffic have already been handled above.
        if (m_transitFilter && m_transitFilter(packet, header))
        {
            return true;
        }

        // Lookup externally selected next hop.

        auto route = LookupRoute(destination);

        if (!route)
        {
            m_statistics.noRoutePackets++;

            if (!ecb.IsNull())
            {
                ecb(
                    packet,
                    header,
                    Socket::ERROR_NOROUTETOHOST
                );
            }

            return true;
        }


        // Forward packet.

        if (ucb.IsNull())
        {
            return false;
        }

        m_statistics.forwardedPackets++;

        ucb(route, packet, header);

        return true;
    }


    // =============================================
    // IPV4 INTERFACE MANAGEMENT
    // =============================================

    void NotifyInterfaceUp(
        uint32_t interface
    ) override
    {
    }


    void NotifyInterfaceDown(
        uint32_t interface
    ) override
    {
        for (auto it = m_routes.begin();
             it != m_routes.end();)
        {
            if (it->second.interfaceIndex == interface)
            {
                it = m_routes.erase(it);
            }
            else
            {
                ++it;
            }
        }
    }


    void NotifyAddAddress(
        uint32_t interface,
        Ipv4InterfaceAddress address
    ) override
    {
    }


    void NotifyRemoveAddress(
        uint32_t interface,
        Ipv4InterfaceAddress address
    ) override
    {
        NotifyInterfaceDown(interface);
    }


    void SetIpv4(Ptr<Ipv4> ipv4) override
    {
        m_ipv4 = ipv4;
    }


    // =============================================
    // ROUTING TABLE DEBUG OUTPUT
    // =============================================

    void PrintRoutingTable(
        Ptr<OutputStreamWrapper> stream,
        Time::Unit unit = Time::S
    ) const override
    {
        auto* output = stream->GetStream();

        *output
            << "\nMANET Custom Routing Table"
            << "\nTime: "
            << Simulator::Now().GetSeconds()
            << " s\n";

        *output
            << "Destination\t"
            << "Next Hop\t"
            << "Interface\t"
            << "Updated (s)\n";

        for (const auto& [destination, entry] :
             m_routes)
        {
            *output
                << destination << "\t"
                << entry.nextHop << "\t"
                << entry.interfaceIndex << "\t"
                << entry.updatedAt.GetSeconds()
                << "\n";
        }
    }


protected:

    void DoDispose() override
    {
        m_routes.clear();

        m_transitFilter = {};

        m_ipv4 = nullptr;

        Ipv4RoutingProtocol::DoDispose();
    }
};


// =================================================
// NS-3 ROUTING HELPER
// =================================================

class ManetRoutingHelper : public Ipv4RoutingHelper
{
public:

    ManetRoutingHelper() = default;


    ManetRoutingHelper* Copy() const override
    {
        return new ManetRoutingHelper(*this);
    }


    Ptr<Ipv4RoutingProtocol> Create(
        Ptr<Node> node
    ) const override
    {
        auto protocol =
            CreateObject<ManetRoutingProtocol>();

        node->AggregateObject(protocol);

        return protocol;
    }
};

} // namespace ns3