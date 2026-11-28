#pragma once

#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/mobility-module.h"

#include <nlohmann/json.hpp>

#include <string>
#include <vector>
#include <cmath>
#include <stdexcept>

using namespace ns3;
using json = nlohmann::json;


class ManetMobility
{
private:

    std::string modelName = "static";

    double areaWidth = 500.0;
    double areaHeight = 500.0;

    double minSpeed = 0.0;
    double maxSpeed = 5.0;

    double pauseTime = 1.0;


    // =============================================
    // CONFIGURATION VALIDATION
    // =============================================

    void ValidateConfiguration() const
    {
        if (
            !std::isfinite(areaWidth) ||
            !std::isfinite(areaHeight) ||
            areaWidth <= 0 ||
            areaHeight <= 0
        )
        {
            throw std::runtime_error(
                "Invalid mobility area"
            );
        }

        if (
            !std::isfinite(minSpeed) ||
            !std::isfinite(maxSpeed) ||
            minSpeed < 0 ||
            maxSpeed < minSpeed
        )
        {
            throw std::runtime_error(
                "Invalid mobility speed range"
            );
        }

        if (
            !std::isfinite(pauseTime) ||
            pauseTime < 0
        )
        {
            throw std::runtime_error(
                "Invalid pause time"
            );
        }

        if (
            modelName != "static" &&
            modelName != "random_waypoint" &&
            modelName != "random_walk" &&
            modelName != "gauss_markov"
        )
        {
            throw std::runtime_error(
                "Unsupported mobility model: "
                + modelName
            );
        }

        if (
            modelName != "static" &&
            minSpeed <= 0
        )
        {
            throw std::runtime_error(
                "Dynamic mobility requires "
                "positive minimum speed"
            );
        }
    }


    // =============================================
    // SPEED RANDOM VARIABLE
    // =============================================

    Ptr<RandomVariableStream>
    CreateSpeedVariable()
    {
        if (minSpeed == maxSpeed)
        {
            auto speed =
                CreateObject<ConstantRandomVariable>();

            speed->SetAttribute(
                "Constant",
                DoubleValue(minSpeed)
            );

            return speed;
        }

        auto speed =
            CreateObject<UniformRandomVariable>();

        speed->SetAttribute(
            "Min",
            DoubleValue(minSpeed)
        );

        speed->SetAttribute(
            "Max",
            DoubleValue(maxSpeed)
        );

        return speed;
    }


    // =============================================
    // GAUSSIAN RANDOM VARIABLE
    // =============================================

    Ptr<NormalRandomVariable>
    CreateNormalVariable(
        double mean,
        double variance,
        double bound
    )
    {
        auto variable =
            CreateObject<NormalRandomVariable>();

        variable->SetAttribute(
            "Mean",
            DoubleValue(mean)
        );

        variable->SetAttribute(
            "Variance",
            DoubleValue(variance)
        );

        variable->SetAttribute(
            "Bound",
            DoubleValue(bound)
        );

        return variable;
    }


public:

    // =============================================
    // CONFIGURE
    // =============================================

    void Configure(const json& config)
    {
        modelName = config.value(
            "model",
            std::string("static")
        );

        areaWidth = config.value(
            "area_width_m",
            500.0
        );

        areaHeight = config.value(
            "area_height_m",
            500.0
        );

        minSpeed = config.value(
            "min_speed_mps",
            0.0
        );

        maxSpeed = config.value(
            "max_speed_mps",
            5.0
        );

        pauseTime = config.value(
            "pause_time_s",
            1.0
        );

        ValidateConfiguration();
    }


    // =============================================
    // INSTALL MOBILITY MODELS
    // =============================================

    void Install(
        const NodeContainer& nodes,
        const json& nodeConfigs
    )
    {
        if (nodes.GetN() != nodeConfigs.size())
        {
            throw std::runtime_error(
                "Mobility node count mismatch"
            );
        }

        for (
            uint32_t i = 0;
            i < nodes.GetN();
            i++
        )
        {
            const auto& config =
                nodeConfigs.at(i);

            const auto& position =
                config.at("position");

            double x =
                position.at("x").get<double>();

            double y =
                position.at("y").get<double>();

            double z =
                position.value("z", 0.0);

            if (
                !std::isfinite(x) ||
                !std::isfinite(y) ||
                !std::isfinite(z) ||
                x < 0 ||
                x > areaWidth ||
                y < 0 ||
                y > areaHeight
            )
            {
                throw std::runtime_error(
                    "Node outside mobility area"
                );
            }

            if (
                modelName != "static" &&
                std::abs(z) > 1e-9
            )
            {
                throw std::runtime_error(
                    "Dynamic mobility is currently 2D"
                );
            }


            MobilityHelper mobility;

            auto initialPosition =
                CreateObject<ListPositionAllocator>();

            initialPosition->Add(
                Vector(x, y, z)
            );

            mobility.SetPositionAllocator(
                initialPosition
            );


            // =====================================
            // STATIC
            // =====================================

            if (modelName == "static")
            {
                mobility.SetMobilityModel(
                    "ns3::ConstantPositionMobilityModel"
                );
            }


            // =====================================
            // RANDOM WAYPOINT
            // =====================================

            else if (modelName == "random_waypoint")
            {
                auto xVariable =
                    CreateObject<UniformRandomVariable>();

                xVariable->SetAttribute(
                    "Min",
                    DoubleValue(0.0)
                );

                xVariable->SetAttribute(
                    "Max",
                    DoubleValue(areaWidth)
                );

                auto yVariable =
                    CreateObject<UniformRandomVariable>();

                yVariable->SetAttribute(
                    "Min",
                    DoubleValue(0.0)
                );

                yVariable->SetAttribute(
                    "Max",
                    DoubleValue(areaHeight)
                );

                auto waypointAllocator =
                    CreateObject<
                        RandomRectanglePositionAllocator
                    >();

                waypointAllocator->SetAttribute(
                    "X",
                    PointerValue(xVariable)
                );

                waypointAllocator->SetAttribute(
                    "Y",
                    PointerValue(yVariable)
                );

                auto pause =
                    CreateObject<ConstantRandomVariable>();

                pause->SetAttribute(
                    "Constant",
                    DoubleValue(pauseTime)
                );

                mobility.SetMobilityModel(

                    "ns3::RandomWaypointMobilityModel",

                    "Speed",
                    PointerValue(
                        CreateSpeedVariable()
                    ),

                    "Pause",
                    PointerValue(pause),

                    "PositionAllocator",
                    PointerValue(waypointAllocator)
                );
            }


            // =====================================
            // RANDOM WALK
            // =====================================

            else if (modelName == "random_walk")
            {
                mobility.SetMobilityModel(

                    "ns3::RandomWalk2dMobilityModel",

                    "Bounds",
                    RectangleValue(
                        Rectangle(
                            0.0,
                            areaWidth,
                            0.0,
                            areaHeight
                        )
                    ),

                    "Mode",
                    StringValue("Time"),

                    "Time",
                    TimeValue(Seconds(1.0)),

                    "Speed",
                    PointerValue(
                        CreateSpeedVariable()
                    ),

                    "Direction",
                    StringValue(
                        "ns3::UniformRandomVariable"
                        "[Min=0.0|Max=6.283185307]"
                    )
                );
            }


            // =====================================
            // GAUSS-MARKOV
            // =====================================

            else if (modelName == "gauss_markov")
            {
                // ns-3 requires NormalRandomVariable
                // for NormalVelocity, NormalDirection
                // and NormalPitch.

                auto normalVelocity =
                    CreateNormalVariable(
                        0.0,
                        0.0,
                        0.0
                    );

                auto normalDirection =
                    CreateNormalVariable(
                        0.0,
                        0.2,
                        0.4
                    );

                auto normalPitch =
                    CreateNormalVariable(
                        0.0,
                        0.0,
                        0.0
                    );

                auto meanPitch =
                    CreateObject<ConstantRandomVariable>();

                meanPitch->SetAttribute(
                    "Constant",
                    DoubleValue(0.0)
                );

                mobility.SetMobilityModel(

                    "ns3::GaussMarkovMobilityModel",

                    "Bounds",
                    BoxValue(
                        Box(
                            0.0,
                            areaWidth,
                            0.0,
                            areaHeight,
                            -1.0,
                            1.0
                        )
                    ),

                    "TimeStep",
                    TimeValue(Seconds(1.0)),

                    "Alpha",
                    DoubleValue(0.85),

                    "MeanVelocity",
                    PointerValue(
                        CreateSpeedVariable()
                    ),

                    "MeanDirection",
                    StringValue(
                        "ns3::UniformRandomVariable"
                        "[Min=0.0|Max=6.283185307]"
                    ),

                    "MeanPitch",
                    PointerValue(meanPitch),

                    "NormalVelocity",
                    PointerValue(normalVelocity),

                    "NormalDirection",
                    PointerValue(normalDirection),

                    "NormalPitch",
                    PointerValue(normalPitch)
                );
            }


            // Install one independent mobility
            // model for each node.

            NodeContainer singleNode;

            singleNode.Add(
                nodes.Get(i)
            );

            mobility.Install(singleNode);
        }


        // =========================================
        // REPRODUCIBLE RANDOM STREAMS
        // =========================================

        int64_t stream = 10000;

        for (
            uint32_t i = 0;
            i < nodes.GetN();
            i++
        )
        {
            auto model =
                nodes.Get(i)->GetObject<MobilityModel>();

            stream += model->AssignStreams(stream);
        }
    }


    // =============================================
    // CURRENT NODE STATE
    // =============================================

    json GetNodeState(
        Ptr<Node> node
    ) const
    {
        auto model =
            node->GetObject<MobilityModel>();

        if (!model)
        {
            throw std::runtime_error(
                "Node mobility model not found"
            );
        }

        auto position = model->GetPosition();

        auto velocity = model->GetVelocity();

        double speed = std::sqrt(

            velocity.x * velocity.x

            +

            velocity.y * velocity.y

            +

            velocity.z * velocity.z
        );

        return {

            {"x", position.x},

            {"y", position.y},

            {"z", position.z},

            {"velocity_x", velocity.x},

            {"velocity_y", velocity.y},

            {"velocity_z", velocity.z},

            {"speed_mps", speed},

            {"mobility_model", modelName}
        };
    }


    // =============================================
    // DISTANCE BETWEEN NODES
    // =============================================

    double GetDistance(
        Ptr<Node> first,
        Ptr<Node> second
    ) const
    {
        auto firstModel =
            first->GetObject<MobilityModel>();

        auto secondModel =
            second->GetObject<MobilityModel>();

        if (!firstModel || !secondModel)
        {
            throw std::runtime_error(
                "Missing mobility model"
            );
        }

        return firstModel->GetDistanceFrom(
            secondModel
        );
    }


    // =============================================
    // CONFIGURATION SNAPSHOT
    // =============================================

    json GetConfiguration() const
    {
        return {

            {"model", modelName},

            {"area_width_m", areaWidth},

            {"area_height_m", areaHeight},

            {"min_speed_mps", minSpeed},

            {"max_speed_mps", maxSpeed},

            {"pause_time_s", pauseTime}
        };
    }
};