#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/mobility-module.h"

#include "manet-mobility.h"

#include <nlohmann/json.hpp>

#include <iostream>
#include <iomanip>
#include <vector>
#include <string>
#include <set>
#include <cmath>
#include <utility>
#include <stdexcept>

using namespace ns3;
using json = nlohmann::json;


constexpr uint32_t NODE_COUNT = 4;

constexpr double AREA_WIDTH = 200.0;

constexpr double AREA_HEIGHT = 200.0;

constexpr double COMMUNICATION_RANGE = 80.0;

constexpr double DURATION = 30.0;

constexpr double SAMPLE_INTERVAL = 0.5;

constexpr double EPSILON = 1e-5;


struct MobilityTestState
{
    NodeContainer nodes;

    ManetMobility mobility;

    std::vector<Vector> initialPositions;

    std::vector<Vector> previousPositions;

    std::vector<double> traveledDistances;

    std::set<
        std::pair<uint32_t, uint32_t>
    > previousLinks;

    uint64_t topologyChanges = 0;

    uint64_t samples = 0;

    bool boundsValid = true;

    bool speedsValid = true;

    bool distancesValid = true;

    double maxObservedSpeed = 0.0;
};


// =================================================
// NODE CONFIGURATION
// =================================================

json CreateNodes()
{
    return json::array({

        {
            {"node_id", 0},
            {"position", {
                {"x", 50},
                {"y", 100},
                {"z", 0}
            }}
        },

        {
            {"node_id", 1},
            {"position", {
                {"x", 100},
                {"y", 150},
                {"z", 0}
            }}
        },

        {
            {"node_id", 2},
            {"position", {
                {"x", 100},
                {"y", 50},
                {"z", 0}
            }}
        },

        {
            {"node_id", 3},
            {"position", {
                {"x", 150},
                {"y", 100},
                {"z", 0}
            }}
        }
    });
}


// =================================================
// GEOMETRIC LINKS
// =================================================

std::set<std::pair<uint32_t, uint32_t>>
GetLinks(MobilityTestState* state)
{
    std::set<
        std::pair<uint32_t, uint32_t>
    > links;

    for (
        uint32_t i = 0;
        i < NODE_COUNT;
        i++
    )
    {
        for (
            uint32_t j = i + 1;
            j < NODE_COUNT;
            j++
        )
        {
            double distance =
                state->mobility.GetDistance(

                    state->nodes.Get(i),

                    state->nodes.Get(j)
                );

            if (
                !std::isfinite(distance) ||
                distance < 0
            )
            {
                state->distancesValid = false;
            }

            if (
                distance <= COMMUNICATION_RANGE
            )
            {
                links.insert({i, j});
            }
        }
    }

    return links;
}


// =================================================
// SAMPLE MOBILITY
// =================================================

void SampleMobility(
    MobilityTestState* state
)
{
    double now =
        Simulator::Now().GetSeconds();

    state->samples++;

    bool printSample =

        std::abs(
            std::fmod(now, 5.0)
        ) < EPSILON;

    if (printSample)
    {
        std::cout

            << "\n================================"

            << "\nTime: "

            << std::fixed

            << std::setprecision(2)

            << now

            << " s\n";

        std::cout

            << std::left

            << std::setw(8) << "Node"

            << std::setw(12) << "X"

            << std::setw(12) << "Y"

            << std::setw(12) << "Speed"

            << "\n";
    }


    for (
        uint32_t i = 0;
        i < NODE_COUNT;
        i++
    )
    {
        auto data =
            state->mobility.GetNodeState(

                state->nodes.Get(i)
            );

        double x =
            data.at("x").get<double>();

        double y =
            data.at("y").get<double>();

        double z =
            data.at("z").get<double>();

        double speed =
            data.at("speed_mps").get<double>();


        // Check area boundaries.

        if (
            !std::isfinite(x) ||
            !std::isfinite(y) ||
            !std::isfinite(z) ||
            x < -EPSILON ||
            x > AREA_WIDTH + EPSILON ||
            y < -EPSILON ||
            y > AREA_HEIGHT + EPSILON ||
            std::abs(z) > EPSILON
        )
        {
            state->boundsValid = false;
        }


        // Check measured speed.

        if (
            !std::isfinite(speed) ||
            speed < 0 ||
            speed > 8.0 + EPSILON
        )
        {
            state->speedsValid = false;
        }

        if (speed > state->maxObservedSpeed)
        {
            state->maxObservedSpeed = speed;
        }


        // Sampled displacement.

        Vector current(x, y, z);

        auto previous =
            state->previousPositions[i];

        double dx = current.x - previous.x;

        double dy = current.y - previous.y;

        double dz = current.z - previous.z;

        state->traveledDistances[i] +=

            std::sqrt(
                dx * dx +
                dy * dy +
                dz * dz
            );

        state->previousPositions[i] = current;


        if (printSample)
        {
            std::cout

                << std::left

                << std::setw(8)

                << ("N" + std::to_string(i))

                << std::setw(12) << x

                << std::setw(12) << y

                << std::setw(12) << speed

                << "\n";
        }
    }


    // Check topology changes.

    auto currentLinks = GetLinks(state);

    if (currentLinks != state->previousLinks)
    {
        state->topologyChanges++;

        state->previousLinks = currentLinks;
    }

    if (printSample)
    {
        std::cout

            << "Geometric links: "

            << currentLinks.size()

            << "\nTopology changes: "

            << state->topologyChanges

            << "\n";
    }


    if (
        now + SAMPLE_INTERVAL
        <= DURATION + EPSILON
    )
    {
        Simulator::Schedule(

            Seconds(SAMPLE_INTERVAL),

            &SampleMobility,

            state
        );
    }
}


// =================================================
// RUN SINGLE MODEL
// =================================================

bool RunModel(
    const std::string& modelName
)
{
    RngSeedManager::SetSeed(42);

    RngSeedManager::SetRun(1);

    MobilityTestState state;

    state.nodes.Create(NODE_COUNT);

    auto nodeConfigs = CreateNodes();

    json mobilityConfig = {

        {"model", modelName},

        {"area_width_m", AREA_WIDTH},

        {"area_height_m", AREA_HEIGHT},

        {"min_speed_mps", 3.0},

        {"max_speed_mps", 8.0},

        {"pause_time_s", 1.0}
    };


    state.mobility.Configure(
        mobilityConfig
    );

    state.mobility.Install(

        state.nodes,

        nodeConfigs
    );

    state.traveledDistances.resize(

        NODE_COUNT,

        0.0
    );


    bool initialPositionsValid = true;

    for (
        uint32_t i = 0;
        i < NODE_COUNT;
        i++
    )
    {
        auto model =
            state.nodes.Get(i)
                       ->GetObject<MobilityModel>();

        auto position =
            model->GetPosition();

        auto expected =
            nodeConfigs.at(i).at("position");

        if (
            std::abs(
                position.x -
                expected.at("x").get<double>()
            ) > EPSILON ||

            std::abs(
                position.y -
                expected.at("y").get<double>()
            ) > EPSILON
        )
        {
            initialPositionsValid = false;
        }

        state.initialPositions.push_back(
            position
        );

        state.previousPositions.push_back(
            position
        );
    }

    state.previousLinks = GetLinks(&state);


    std::cout

        << "\n========================================"

        << "\nMOBILITY MODEL: "

        << modelName

        << "\n========================================"

        << "\n";


    Simulator::Schedule(

        Seconds(0),

        &SampleMobility,

        &state
    );

    Simulator::Stop(

        Seconds(DURATION + 0.001)
    );

    Simulator::Run();


    bool passed = true;

    auto check = [&passed](

        bool condition,

        const std::string& message
    )
    {
        std::cout

            << (condition ? "[PASS] " : "[FAIL] ")

            << message

            << "\n";

        if (!condition)
        {
            passed = false;
        }
    };


    std::cout

        << "\nFINAL MOBILITY RESULTS\n";


    double totalDistance = 0.0;

    bool allMoved = true;

    for (
        uint32_t i = 0;
        i < NODE_COUNT;
        i++
    )
    {
        double distance =
            state.traveledDistances[i];

        totalDistance += distance;

        if (distance <= EPSILON)
        {
            allMoved = false;
        }

        std::cout

            << "N"

            << i

            << " sampled travel distance: "

            << distance

            << " m\n";
    }


    std::cout

        << "Total sampled travel distance: "

        << totalDistance

        << " m\n"

        << "Maximum observed speed: "

        << state.maxObservedSpeed

        << " m/s\n"

        << "Topology changes: "

        << state.topologyChanges

        << "\n"

        << "Samples: "

        << state.samples

        << "\n";


    check(

        initialPositionsValid,

        "Initial positions preserved"
    );

    check(

        state.boundsValid,

        "All nodes stayed inside area"
    );

    check(

        state.speedsValid,

        "All measured speeds are valid"
    );

    check(

        state.distancesValid,

        "Inter-node distances are valid"
    );

    check(

        state.samples == 61,

        "Expected mobility samples collected"
    );


    if (modelName == "static")
    {
        check(

            totalDistance <= EPSILON,

            "Static nodes did not move"
        );

        check(

            state.topologyChanges == 0,

            "Static topology remained unchanged"
        );
    }
    else
    {
        check(

            allMoved,

            "All dynamic nodes moved"
        );

        check(

            state.maxObservedSpeed > 0,

            "Non-zero speed measured"
        );

        // Topology changes are stochastic.
        // Report rather than require them.

        std::cout

            << "[INFO] Topology changes: "

            << state.topologyChanges

            << "\n";
    }


    Simulator::Destroy();

    return passed;
}


// =================================================
// MAIN
// =================================================

int main(int argc, char* argv[])
{
    std::string selectedModel = "all";

    CommandLine commandLine(__FILE__);

    commandLine.AddValue(

        "model",

        "Mobility model to test",

        selectedModel
    );

    commandLine.Parse(argc, argv);

    std::vector<std::string> models = {

        "static",

        "random_waypoint",

        "random_walk",

        "gauss_markov"
    };

    bool passed = true;

    bool executed = false;

    for (const auto& model : models)
    {
        if (
            selectedModel != "all" &&
            selectedModel != model
        )
        {
            continue;
        }

        executed = true;

        try
        {
            if (!RunModel(model))
            {
                passed = false;
            }
        }
        catch (const std::exception& error)
        {
            std::cerr

                << "[FAIL] "

                << model

                << ": "

                << error.what()

                << "\n";

            Simulator::Destroy();

            passed = false;
        }
    }

    if (!executed)
    {
        std::cerr

            << "Unknown mobility model: "

            << selectedModel

            << "\n";

        return 1;
    }

    std::cout

        << "\n========================================\n"

        << (

            passed

            ?

            "ALL SELECTED MOBILITY TESTS PASSED"

            :

            "MOBILITY TEST FAILED"
        )

        << "\n========================================\n";

    return passed ? 0 : 1;
}