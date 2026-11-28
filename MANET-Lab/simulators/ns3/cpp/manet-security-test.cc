#include "manet-security.h"
#include "manet-routing.h"
#include <iostream>
#include <functional>

using namespace ns3;
using json = nlohmann::json;

void Check(bool condition, const std::string& message)
{
    if (!condition) throw std::runtime_error(message);
}

json Scenario(std::string type = "grayhole", double probability = 0.5)
{
    json scenario;
    scenario["simulation"] = {{"duration_s", 4.0}, {"seed", 42}};
    scenario["nodes"] = json::array({
        {{"node_id", 0}, {"role", "source"}},
        {{"node_id", 1}, {"role", "malicious"}},
        {{"node_id", 2}, {"role", "normal"}},
        {{"node_id", 3}, {"role", "destination"}}
    });
    scenario["traffic"]["flows"] = json::array({
        {{"source_id", 0}, {"destination_id", 3},
         {"packet_size_bytes", 512}, {"protocol", "udp"}}
    });
    scenario["attack"] = {{"attack_type", type}, {"malicious_node_ids", {1}},
        {"start_time_s", 1.0}, {"end_time_s", 3.0},
        {"packet_drop_probability", probability}, {"random_seed", 123}};
    return scenario;
}

Ptr<Packet> DataPacket()
{
    auto packet = Create<Packet>(512);
    ManetApplicationTag tag;
    tag.packetId = 1;
    packet->AddPacketTag(tag);
    return packet;
}

Ipv4Header MakeDataHeader()
{
    Ipv4Header header;
    header.SetSource(Ipv4Address("10.1.0.1"));
    header.SetDestination(Ipv4Address("10.1.0.4"));
    header.SetProtocol(17);
    return header;
}

void TestTimingAndEligibility()
{
    ManetSecurity security;
    security.Configure(Scenario("blackhole", 0), true);
    auto packet = DataPacket();
    auto header = MakeDataHeader();
    Simulator::Schedule(Seconds(0.999), [&] {
        Check(!security.ShouldDrop(1, packet, header), "Attack before start");
    });
    Simulator::Schedule(Seconds(1), [&] {
        Check(security.ShouldDrop(1, packet, header), "Start boundary must be inclusive");
        Check(!security.ShouldDrop(2, packet, header), "Honest node attacked");
        Check(!security.ShouldDrop(1, Create<Packet>(20), header), "Untagged control packet attacked");
        auto broadcast = header;
        broadcast.SetDestination(Ipv4Address::GetBroadcast());
        Check(!security.ShouldDrop(1, packet, broadcast), "Broadcast attacked");
        auto tcp = header;
        tcp.SetProtocol(6);
        Check(!security.ShouldDrop(1, packet, tcp), "Non-UDP packet attacked");
    });
    Simulator::Schedule(Seconds(2.999), [&] {
        Check(security.ShouldDrop(1, packet, header), "Attack stopped too soon");
    });
    Simulator::Schedule(Seconds(3), [&] {
        Check(!security.ShouldDrop(1, packet, header), "End boundary must be exclusive");
    });
    Simulator::Run();
    Check(security.Snapshot().at("eligible_packets") == 2, "Eligibility denominator incorrect");
    Check(security.Snapshot().at("dropped_packets") == 2, "Blackhole did not drop all eligible packets");
    Simulator::Destroy();
}

void TestProbabilityAndStreams()
{
    for (double probability : {0.0, 0.25, 0.5, 0.75, 1.0})
    {
        ManetSecurity first, repeat, multi, different;
        const auto scenario = Scenario("grayhole", probability);
        first.Configure(scenario, true);
        repeat.Configure(scenario, true);
        auto twoAttackers = scenario;
        twoAttackers["nodes"][2]["role"] = "malicious";
        twoAttackers["attack"]["malicious_node_ids"] = {2, 1};
        multi.Configure(twoAttackers, true);
        auto newSeed = scenario;
        newSeed["attack"]["random_seed"] = 124;
        different.Configure(newSeed, true);
        unsigned differences = 0;
        Simulator::Schedule(Seconds(2), [&] {
            for (uint32_t i = 0; i < 20000; ++i)
            {
                auto packet = DataPacket();
                const auto header = MakeDataHeader();
                const bool dropped = first.ShouldDrop(1, packet, header);
                Check(dropped == repeat.ShouldDrop(1, packet, header), "Same seed not reproducible");
                multi.ShouldDrop(2, packet, header);
                Check(dropped == multi.ShouldDrop(1, packet, header), "Other attacker perturbed node RNG stream");
                differences += dropped != different.ShouldDrop(1, packet, header);
            }
        });
        Simulator::Run();
        const auto stats = first.Snapshot();
        const double ratio = stats.at("observed_drop_ratio");
        if (probability == 0 || probability == 1)
            Check(ratio == probability, "Grayhole boundary probability failed");
        else
        {
            Check(std::abs(ratio - probability) < 0.02, "Grayhole probability outside tolerance");
            Check(differences > 0, "Different seed produced identical decisions");
        }
        std::cout << "[PASS] p=" << probability << " eligible=20000 dropped="
                  << stats.at("dropped_packets") << " ratio=" << ratio << "\n";
        Simulator::Destroy();
    }
}

struct DeliveryProbe
{
    uint32_t local = 0, forwarded = 0, errors = 0;
    void Local(Ptr<const Packet>, const Ipv4Header&, uint32_t) { ++local; }
    void Forward(Ptr<Ipv4Route>, Ptr<const Packet>, const Ipv4Header&) { ++forwarded; }
    void Error(Ptr<const Packet>, const Ipv4Header&, Socket::SocketErrno) { ++errors; }
};

void TestRoutingProtection()
{
    auto node = CreateObject<Node>();
    auto device = CreateObject<SimpleNetDevice>();
    device->SetAddress(Mac48Address::Allocate());
    node->AddDevice(device);
    ManetRoutingHelper routing;
    InternetStackHelper internet;
    internet.SetIpv6StackInstall(false);
    internet.SetRoutingHelper(routing);
    internet.Install(node);
    Ipv4AddressHelper address;
    address.SetBase("10.1.0.0", "255.255.255.0");
    NetDeviceContainer devices;
    devices.Add(device);
    auto interfaces = address.Assign(devices);
    auto ipv4 = node->GetObject<Ipv4>();
    const auto index = ipv4->GetInterfaceForDevice(device);
    ipv4->SetForwarding(index, true);
    auto protocol = DynamicCast<ManetRoutingProtocol>(ipv4->GetRoutingProtocol());
    protocol->SetRoute(Ipv4Address("10.1.0.4"), Ipv4Address("10.1.0.3"), index);
    uint32_t filtered = 0;
    protocol->SetTransitFilter([&](Ptr<const Packet>, const Ipv4Header&) { ++filtered; return true; });
    DeliveryProbe probe;
    const auto invoke = [&](Ipv4Address destination) {
        auto header = MakeDataHeader();
        header.SetDestination(destination);
        return protocol->RouteInput(DataPacket(), header, device,
            MakeCallback(&DeliveryProbe::Forward, &probe), {},
            MakeCallback(&DeliveryProbe::Local, &probe), MakeCallback(&DeliveryProbe::Error, &probe));
    };
    Check(invoke(interfaces.GetAddress(0)), "Local delivery was not handled");
    Check(invoke(Ipv4Address::GetBroadcast()), "HELLO broadcast was not handled");
    Check(probe.local == 2 && filtered == 0, "Local/HELLO traffic entered transit filter");
    Check(invoke(Ipv4Address("10.1.0.4")), "Transit drop not consumed");
    Check(filtered == 1 && probe.forwarded == 0 && probe.errors == 0, "Transit drop invoked forwarding/error callback");
    protocol->SetTransitFilter({});
    Check(invoke(Ipv4Address("10.1.0.4")) && probe.forwarded == 1, "Normal forwarding did not recover");
    Simulator::Destroy();
}

void TestAccounting()
{
    ManetPacketAccounting ledger;
    auto delivered = Create<Packet>(512), dropped = Create<Packet>(512);
    auto pending = Create<Packet>(512), rejected = Create<Packet>(512);
    for (const auto& packet : {delivered, dropped, pending, rejected}) ledger.Register(packet);
    ledger.Record(delivered->Copy(), ManetPacketAccounting::DELIVERED);
    ledger.Record(delivered, ManetPacketAccounting::DELIVERED);
    ledger.Record(dropped, ManetPacketAccounting::SECURITY_DROP);
    ledger.Record(dropped, ManetPacketAccounting::IP_DROP);
    ledger.Record(rejected, ManetPacketAccounting::IP_DROP);
    ledger.Record(rejected, ManetPacketAccounting::REJECTED);
    const auto stats = ledger.Snapshot();
    Check(stats.at("attempted_packets") == 4 && stats.at("accepted_packets") == 3, "Send accounting failed");
    Check(stats.at("delivered_packets") == 1 && stats.at("confirmed_dropped_packets") == 2 &&
          stats.at("pending_packets") == 1 && stats.at("ip_dropped_packets") == 0, "Outcomes double counted");
}

void Reject(const json& scenario, bool custom = true)
{
    ManetSecurity security;
    bool rejected = false;
    try { security.Configure(scenario, custom); }
    catch (const std::exception&) { rejected = true; }
    Check(rejected, "Invalid security configuration was accepted");
}

void TestValidation()
{
    Reject(Scenario(), false);
    auto invalid = Scenario();
    invalid["attack"]["packet_drop_probability"] = 1.1; Reject(invalid);
    invalid = Scenario(); invalid["attack"]["end_time_s"] = 1; Reject(invalid);
    invalid = Scenario(); invalid["attack"]["start_time_s"] = 4; Reject(invalid);
    invalid = Scenario(); invalid["attack"]["random_seed"] = 0; Reject(invalid);
    invalid = Scenario(); invalid["attack"]["malicious_node_ids"] = {1, 1}; Reject(invalid);
    invalid = Scenario(); invalid["attack"]["malicious_node_ids"] = {-1}; Reject(invalid);
    invalid = Scenario(); invalid["nodes"][1]["enabled"] = false; Reject(invalid);
    invalid = Scenario(); invalid["attack"]["attack_type"] = "flooding"; Reject(invalid);
    invalid = Scenario(); invalid["traffic"]["flows"][0]["packet_size_bytes"] = 1401; Reject(invalid);
    invalid = Scenario(); invalid["traffic"]["flows"][0]["source_id"] = 1; Reject(invalid);
    invalid = Scenario(); invalid["attack"]["end_time_s"] = nullptr;
    ManetSecurity security; security.Configure(invalid, true);
    Check(security.IsActive(3.99) && !security.IsActive(4), "Null end must resolve to duration");
    invalid = Scenario("none"); invalid["attack"]["malicious_node_ids"] = json::array();
    invalid["nodes"][1]["role"] = "normal"; security.Configure(invalid, false);
    Check(!security.IsActive(2), "No-attack baseline active");
}

int main()
{
    try
    {
        TestValidation(); TestAccounting(); TestTimingAndEligibility();
        TestProbabilityAndStreams(); TestRoutingProtection();
        std::cout << "ALL SECURITY UNIT TESTS PASSED\n";
        return 0;
    }
    catch (const std::exception& error)
    {
        std::cerr << "SECURITY TEST FAILED: " << error.what() << "\n";
        Simulator::Destroy();
        return 1;
    }
}
