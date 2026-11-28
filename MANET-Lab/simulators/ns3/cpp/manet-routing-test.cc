#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/wifi-module.h"
#include "ns3/propagation-module.h"

#include "manet-routing.h"

#include <array>
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <string>
#include <cstdint>

using namespace ns3;


// =================================================
// TEST STATE
// =================================================

constexpr uint32_t NODE_COUNT = 4;

constexpr uint16_t UDP_PORT = 9000;

constexpr uint32_t PACKET_SIZE = 512;

constexpr double PACKET_INTERVAL = 0.04096;

std::array<Ptr<ManetRoutingProtocol>, NODE_COUNT>
    protocols;

std::array<uint32_t, NODE_COUNT>
    interfaceIndexes;

Ipv4InterfaceContainer interfaces;

Ptr<Socket> senderSocket;

Ptr<Socket> receiverSocket;

uint64_t attemptedPackets = 0;

uint64_t acceptedPackets = 0;

uint64_t rejectedPackets = 0;

uint64_t receivedPackets = 0;

uint64_t receivedBytes = 0;


// =================================================
// PHASE STATISTICS
// =================================================

struct PhaseStatistics
{
    uint64_t attempted = 0;

    uint64_t accepted = 0;

    uint64_t rejected = 0;

    uint64_t received = 0;

    uint64_t bytes = 0;

    uint64_t node1Forwarded = 0;

    uint64_t node2Forwarded = 0;
};


PhaseStatistics phase10;
PhaseStatistics phase20;
PhaseStatistics phase25;
PhaseStatistics phase30;


// =================================================
// CAPTURE STATISTICS
// =================================================

PhaseStatistics Capture()
{
    PhaseStatistics result;

    result.attempted = attemptedPackets;

    result.accepted = acceptedPackets;

    result.rejected = rejectedPackets;

    result.received = receivedPackets;

    result.bytes = receivedBytes;

    result.node1Forwarded =
        protocols[1]->GetStatistics()
                    .forwardedPackets;

    result.node2Forwarded =
        protocols[2]->GetStatistics()
                    .forwardedPackets;

    return result;
}


// =================================================
// RECEIVE UDP PACKETS
// =================================================

void ReceivePacket(Ptr<Socket> socket)
{
    Address sender;

    Ptr<Packet> packet;

    while ((packet = socket->RecvFrom(sender)))
    {
        receivedPackets++;

        receivedBytes += packet->GetSize();
    }
}


// =================================================
// GENERATE UDP TRAFFIC
// =================================================

void SendPacket()
{
    double now =
        Simulator::Now().GetSeconds();

    if (now >= 29.0)
    {
        return;
    }

    attemptedPackets++;

    auto packet = Create<Packet>(PACKET_SIZE);

    int result = senderSocket->SendTo(

        packet,

        0,

        InetSocketAddress(
            interfaces.GetAddress(3),
            UDP_PORT
        )
    );

    if (result >= 0)
    {
        acceptedPackets++;
    }
    else
    {
        rejectedPackets++;
    }

    Simulator::Schedule(

        Seconds(PACKET_INTERVAL),

        &SendPacket
    );
}


// =================================================
// ROUTE A
// =================================================

void InstallRouteA()
{
    auto destination = interfaces.GetAddress(3);

    protocols[0]->SetRoute(
        destination,
        interfaces.GetAddress(1),
        interfaceIndexes[0]
    );

    protocols[1]->SetRoute(
        destination,
        interfaces.GetAddress(3),
        interfaceIndexes[1]
    );

    protocols[2]->RemoveRoute(destination);

    std::cout

        << "\n[t="
        << Simulator::Now().GetSeconds()
        << "] ROUTE A: N0 -> N1 -> N3\n";
}


// =================================================
// ROUTE B
// =================================================

void InstallRouteB()
{
    auto destination = interfaces.GetAddress(3);

    protocols[0]->SetRoute(
        destination,
        interfaces.GetAddress(2),
        interfaceIndexes[0]
    );

    protocols[2]->SetRoute(
        destination,
        interfaces.GetAddress(3),
        interfaceIndexes[2]
    );

    protocols[1]->RemoveRoute(destination);

    std::cout

        << "\n[t="
        << Simulator::Now().GetSeconds()
        << "] ROUTE B: N0 -> N2 -> N3\n";
}


// =================================================
// REMOVE SOURCE ROUTE
// =================================================

void RemoveSourceRoute()
{
    protocols[0]->RemoveRoute(
        interfaces.GetAddress(3)
    );

    std::cout

        << "\n[t="
        << Simulator::Now().GetSeconds()
        << "] SOURCE ROUTE REMOVED\n";
}


// =================================================
// TEST PHASES
// =================================================

void Capture10()
{
    phase10 = Capture();

    InstallRouteB();
}


void Capture20()
{
    phase20 = Capture();

    RemoveSourceRoute();
}


void Capture25()
{
    phase25 = Capture();

    InstallRouteA();
}


void Capture30()
{
    phase30 = Capture();
}


// =================================================
// PRINT LIVE STATISTICS
// =================================================

void PrintStatistics()
{
    double now =
        Simulator::Now().GetSeconds();

    std::cout

        << "\n========================================"

        << "\nTime: "
        << std::fixed
        << std::setprecision(2)
        << now
        << " s\n"

        << "Attempted: "
        << attemptedPackets

        << " | Accepted: "
        << acceptedPackets

        << " | Rejected: "
        << rejectedPackets

        << " | Received: "
        << receivedPackets

        << "\n";

    std::cout

        << std::left
        << std::setw(8) << "Node"
        << std::setw(12) << "Output"
        << std::setw(12) << "Forwarded"
        << std::setw(12) << "Delivered"
        << std::setw(12) << "No Route"
        << "\n";

    for (uint32_t i = 0; i < NODE_COUNT; i++)
    {
        auto stats = protocols[i]->GetStatistics();

        std::cout

            << std::left

            << std::setw(8)
            << ("N" + std::to_string(i))

            << std::setw(12)
            << stats.outputPackets

            << std::setw(12)
            << stats.forwardedPackets

            << std::setw(12)
            << stats.locallyDeliveredPackets

            << std::setw(12)
            << stats.noRoutePackets

            << "\n";
    }

    if (now + 2.0 < 30.0)
    {
        Simulator::Schedule(
            Seconds(2),
            &PrintStatistics
        );
    }
}


// =================================================
// MAIN
// =================================================

int main(int argc, char* argv[])
{
    RngSeedManager::SetSeed(42);

    RngSeedManager::SetRun(1);


    // =============================================
    // NODE CREATION
    // =============================================

    NodeContainer nodes;

    nodes.Create(NODE_COUNT);


    // =============================================
    // DIAMOND TOPOLOGY
    // =============================================

    auto positions =
        CreateObject<ListPositionAllocator>();

    positions->Add(Vector(0, 50, 0));

    positions->Add(Vector(50, 100, 0));

    positions->Add(Vector(50, 0, 0));

    positions->Add(Vector(100, 50, 0));

    MobilityHelper mobility;

    mobility.SetPositionAllocator(positions);

    mobility.SetMobilityModel(
        "ns3::ConstantPositionMobilityModel"
    );

    mobility.Install(nodes);


    // =============================================
    // WIRELESS CHANNEL
    // =============================================

    YansWifiChannelHelper channel;

    channel.SetPropagationDelay(
        "ns3::ConstantSpeedPropagationDelayModel"
    );

    channel.AddPropagationLoss(

        "ns3::LogDistancePropagationLossModel",

        "Exponent",
        DoubleValue(3.0),

        "ReferenceDistance",
        DoubleValue(1.0),

        "ReferenceLoss",
        DoubleValue(40.05)
    );

    channel.AddPropagationLoss(

        "ns3::RangePropagationLossModel",

        "MaxRange",
        DoubleValue(80.0)
    );


    // =============================================
    // PHY CONFIGURATION
    // =============================================

    YansWifiPhyHelper phy;

    phy.SetChannel(channel.Create());

    phy.Set(
        "TxPowerStart",
        DoubleValue(20.0)
    );

    phy.Set(
        "TxPowerEnd",
        DoubleValue(20.0)
    );

    phy.Set(
        "RxNoiseFigure",
        DoubleValue(7.0)
    );


    // =============================================
    // MAC CONFIGURATION
    // =============================================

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

    auto devices = wifi.Install(
        phy,
        mac,
        nodes
    );


    // =============================================
    // INSTALL CUSTOM ROUTING
    // =============================================

    ManetRoutingHelper routingHelper;

    InternetStackHelper internet;

    internet.SetIpv6StackInstall(false);

    internet.SetRoutingHelper(routingHelper);

    internet.Install(nodes);


    // =============================================
    // IPV4 ADDRESSING
    // =============================================

    Ipv4AddressHelper address;

    address.SetBase(
        "10.1.0.0",
        "255.255.0.0"
    );

    interfaces = address.Assign(devices);


    // =============================================
    // GET ROUTING INSTANCES
    // =============================================

    for (uint32_t i = 0; i < NODE_COUNT; i++)
    {
        auto ipv4 = nodes.Get(i)->GetObject<Ipv4>();

        protocols[i] =
            DynamicCast<ManetRoutingProtocol>(
                ipv4->GetRoutingProtocol()
            );

        if (!protocols[i])
        {
            throw std::runtime_error(
                "Custom routing installation failed"
            );
        }

        int32_t index =
            ipv4->GetInterfaceForDevice(
                devices.Get(i)
            );

        if (index < 0)
        {
            throw std::runtime_error(
                "Wi-Fi interface not found"
            );
        }

        interfaceIndexes[i] =
            static_cast<uint32_t>(index);

        ipv4->SetForwarding(
            interfaceIndexes[i],
            true
        );

        std::cout

            << "N" << i

            << " IP: "
            << interfaces.GetAddress(i)

            << " Interface: "
            << interfaceIndexes[i]

            << "\n";
    }


    // =============================================
    // INITIAL ROUTE
    // =============================================

    InstallRouteA();


    // =============================================
    // UDP RECEIVER
    // =============================================

    receiverSocket = Socket::CreateSocket(

        nodes.Get(3),

        UdpSocketFactory::GetTypeId()
    );

    int bindResult = receiverSocket->Bind(

        InetSocketAddress(

            Ipv4Address::GetAny(),

            UDP_PORT
        )
    );

    if (bindResult != 0)
    {
        throw std::runtime_error(
            "Receiver socket bind failed"
        );
    }

    receiverSocket->SetRecvCallback(
        MakeCallback(&ReceivePacket)
    );


    // =============================================
    // UDP SENDER
    // =============================================

    senderSocket = Socket::CreateSocket(

        nodes.Get(0),

        UdpSocketFactory::GetTypeId()
    );

    if (senderSocket->Bind() != 0)
    {
        throw std::runtime_error(
            "Sender socket bind failed"
        );
    }


    // =============================================
    // SCHEDULE EVENTS
    // =============================================

    Simulator::Schedule(
        Seconds(1),
        &SendPacket
    );

    Simulator::Schedule(
        Seconds(10),
        &Capture10
    );

    Simulator::Schedule(
        Seconds(20),
        &Capture20
    );

    Simulator::Schedule(
        Seconds(25),
        &Capture25
    );

    Simulator::Schedule(
        Seconds(30),
        &Capture30
    );

    Simulator::Schedule(
        Seconds(2),
        &PrintStatistics
    );


    // =============================================
    // RUN SIMULATION
    // =============================================

    Simulator::Stop(Seconds(30.2));

    Simulator::Run();


    // =============================================
    // FINAL RESULTS
    // =============================================

    std::cout

        << "\n========================================"

        << "\nFINAL ROUTING TEST RESULTS"

        << "\n========================================\n";

    std::cout

        << "Route A received packets: "
        << phase10.received

        << "\nRoute B received packets: "
        << phase20.received - phase10.received

        << "\nNo-route phase received packets: "
        << phase25.received - phase20.received

        << "\nRestored route received packets: "
        << phase30.received - phase25.received

        << "\n";

    std::cout

        << "\nApplication attempts: "
        << attemptedPackets

        << "\nSocket accepted: "
        << acceptedPackets

        << "\nSocket rejected: "
        << rejectedPackets

        << "\nPackets delivered: "
        << receivedPackets

        << "\nPayload bytes delivered: "
        << receivedBytes

        << "\n";

    if (attemptedPackets > 0)
    {
        double pdr =

            100.0 * receivedPackets
            / attemptedPackets;

        std::cout

            << "Application delivery ratio: "

            << pdr

            << "%\n";
    }


    // =============================================
    // VALIDATION
    // =============================================

    bool passed = true;

    auto check = [&passed](
        bool condition,
        const std::string& name
    )
    {
        std::cout

            << (condition ? "[PASS] " : "[FAIL] ")

            << name

            << "\n";

        if (!condition)
        {
            passed = false;
        }
    };

    std::cout << "\nVALIDATION\n";


    check(
        phase10.received > 0,
        "Route A delivered packets"
    );

    check(
        phase10.node1Forwarded > 0
        && phase10.node2Forwarded == 0,
        "Route A used N1"
    );

    check(
        phase20.received > phase10.received,
        "Route B delivered packets"
    );

    check(
        phase20.node2Forwarded
            > phase10.node2Forwarded,
        "Route B used N2"
    );

    check(
        phase25.received - phase20.received <= 2,
        "Route removal stopped delivery"
    );

    check(
        phase25.rejected > phase20.rejected,
        "Missing route rejected UDP sends"
    );

    check(
        phase30.received > phase25.received,
        "Route restoration resumed delivery"
    );

    check(
        phase30.node1Forwarded
            > phase25.node1Forwarded,
        "Restored route used N1"
    );

    check(
        attemptedPackets
            == acceptedPackets + rejectedPackets,
        "Application packet accounting is correct"
    );


    std::cout

        << "\n"

        << (
            passed
            ? "CUSTOM ROUTING TEST PASSED"
            : "CUSTOM ROUTING TEST FAILED"
        )

        << std::endl;


    senderSocket->Close();

    receiverSocket->Close();

    Simulator::Destroy();

    return passed ? 0 : 1;
}