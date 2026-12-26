#include "ns3/core-module.h"

#include "manet-network.h"

#include <nlohmann/json.hpp>

#include <sys/socket.h>
#include <arpa/inet.h>
#include <unistd.h>

#include <iostream>
#include <string>
#include <stdexcept>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cerrno>

using namespace ns3;
using json = nlohmann::json;


// =================================================
// GLOBAL STATE
// =================================================

ManetNetwork network;

uint64_t eventsProcessed = 0;

double simulationDuration = 0.0;

bool configured = false;

constexpr size_t MAX_MESSAGE_SIZE =
    64 * 1024 * 1024;


// =================================================
// HEARTBEAT
// =================================================

void Heartbeat()
{
    eventsProcessed++;

    if (
        Simulator::Now().GetSeconds()
        + 0.1
        < simulationDuration
    )
    {
        Simulator::Schedule(

            MilliSeconds(100),

            &Heartbeat
        );
    }
}


// =================================================
// CONNECT TO PYTHON SERVER
// =================================================

int ConnectToServer(uint16_t port)
{
    int socketFd =
        socket(AF_INET, SOCK_STREAM, 0);

    if (socketFd < 0)
    {
        throw std::runtime_error(
            "Socket creation failed"
        );
    }

    sockaddr_in address{};

    address.sin_family = AF_INET;

    address.sin_port = htons(port);

    if (
        inet_pton(

            AF_INET,

            "127.0.0.1",

            &address.sin_addr

        ) != 1
    )
    {
        close(socketFd);

        throw std::runtime_error(
            "Invalid server address"
        );
    }

    if (
        connect(

            socketFd,

            reinterpret_cast<sockaddr*>(
                &address
            ),

            sizeof(address)

        ) < 0
    )
    {
        close(socketFd);

        throw std::runtime_error(
            "Cannot connect to Python server"
        );
    }

    return socketFd;
}


// =================================================
// SEND JSON MESSAGE
// =================================================

void SendMessage(
    int socketFd,
    const json& message
)
{
    std::string data =
        message.dump() + "\n";

    size_t totalSent = 0;

    while (totalSent < data.size())
    {
        ssize_t result = send(

            socketFd,

            data.data() + totalSent,

            data.size() - totalSent,

            MSG_NOSIGNAL
        );

        if (
            result < 0
            &&
            errno == EINTR
        )
        {
            continue;
        }

        if (result <= 0)
        {
            throw std::runtime_error(
                "IPC send failed"
            );
        }

        totalSent +=
            static_cast<size_t>(result);
    }
}


// =================================================
// RECEIVE JSON MESSAGE
// =================================================

json ReceiveMessage(int socketFd)
{
    std::string data;

    char character;

    while (true)
    {
        ssize_t result = recv(

            socketFd,

            &character,

            1,

            0
        );

        if (
            result < 0
            &&
            errno == EINTR
        )
        {
            continue;
        }

        if (result == 0)
        {
            throw std::runtime_error(
                "Python disconnected"
            );
        }

        if (result < 0)
        {
            throw std::runtime_error(
                "IPC receive failed"
            );
        }

        if (character == '\n')
        {
            break;
        }

        data.push_back(character);

        if (data.size() > MAX_MESSAGE_SIZE)
        {
            throw std::runtime_error(
                "IPC message too large"
            );
        }
    }

    return json::parse(data);
}


// =================================================
// SIMULATION FINISHED CHECK
// =================================================

bool IsFinished()
{
    return

        configured

        &&

        Simulator::Now().GetSeconds()

        >= simulationDuration - 1e-9;
}


// =================================================
// CURRENT STATE
// =================================================

json GetState()
{
    return {

        {"simulation_time_s",

            Simulator::Now().GetSeconds()},

        {"events_processed",

            eventsProcessed},

        {"finished",

            IsFinished()},

        {"metrics",

            network.GetMetrics()},

        {"snapshot",

            network.GetSnapshot()}
    };
}


// =================================================
// INITIALIZE
// =================================================

void HandleInit(
    int socketFd,
    const json& payload
)
{
    if (configured)
    {
        throw std::runtime_error(
            "Simulation already configured"
        );
    }

    simulationDuration =

        payload.at("duration_s")
               .get<double>();

    if (

        !std::isfinite(simulationDuration)

        ||

        simulationDuration <= 0

        ||

        simulationDuration > 3600
    )
    {
        throw std::runtime_error(
            "Invalid simulation duration"
        );
    }

    const auto& scenario =
        payload.at("scenario");

    double scenarioDuration =

        scenario.at("simulation")
                .at("duration_s")
                .get<double>();

    if (
        std::abs(

            scenarioDuration

            -

            simulationDuration

        ) > 1e-9
    )
    {
        throw std::runtime_error(
            "Scenario duration mismatch"
        );
    }

    network.Configure(scenario);

    configured = true;

    Simulator::Schedule(

        MilliSeconds(100),

        &Heartbeat
    );

    SendMessage(

        socketFd,

        {

            {"type", "READY"},

            {"payload", GetState()}
        }
    );
}


// =================================================
// STEP SIMULATION
// =================================================

void HandleStep(
    int socketFd,
    const json& payload
)
{
    if (!configured)
    {
        throw std::runtime_error(
            "Simulation not configured"
        );
    }

    double delta =

        payload.at("delta_time_s")
               .get<double>();

    if (

        !std::isfinite(delta)

        ||

        delta < 1e-6

        ||

        delta > 10.0
    )
    {
        throw std::runtime_error(
            "Invalid simulation step"
        );
    }

    if (!IsFinished())
    {
        double remaining =

            simulationDuration

            -

            Simulator::Now().GetSeconds();

        double step = std::min(

            delta,

            remaining
        );

        if (step > 0)
        {
            Simulator::Stop(
                Seconds(step)
            );

            Simulator::Run();
        }
    }

    SendMessage(

        socketFd,

        {

            {"type", "STATE"},

            {"payload", GetState()}
        }
    );
}


// =================================================
// ACTION HANDLER
// =================================================

void HandleAction(
    int socketFd,
    const json& payload
)
{
    if (!configured)
    {
        throw std::runtime_error(
            "Simulation not configured"
        );
    }

    if (IsFinished())
    {
        throw std::runtime_error(
            "Simulation already finished"
        );
    }

    if (!network.UsesCustomRouting())
    {
        throw std::runtime_error(
            "Native routing does not accept actions"
        );
    }

    const auto& actions =
        payload.at("actions");

    json result =
        network.ApplyActions(actions);

    result["routing_tables"] =
        network.GetRoutingSnapshot();

    SendMessage(

        socketFd,

        {

            {"type", "ACTION_ACK"},

            {"payload", result}
        }
    );
}


// =================================================
// MAIN
// =================================================

int main(int argc, char* argv[])
{
    uint32_t port = 0;

    CommandLine commandLine(__FILE__);

    commandLine.AddValue(

        "port",

        "Python IPC server port",

        port
    );

    commandLine.Parse(argc, argv);

    if (port == 0 || port > 65535)
    {
        std::cerr

            << "Invalid IPC port"

            << std::endl;

        return 1;
    }

    int socketFd = -1;

    try
    {
        socketFd = ConnectToServer(

            static_cast<uint16_t>(port)
        );

        bool running = true;

        while (running)
        {
            json message =
                ReceiveMessage(socketFd);

            std::string type =
                message.at("type")
                       .get<std::string>();

            json payload =
                message.value(

                    "payload",

                    json::object()
                );


            // INIT

            if (type == "INIT")
            {
                HandleInit(

                    socketFd,

                    payload
                );
            }


            // STEP

            else if (type == "STEP")
            {
                HandleStep(

                    socketFd,

                    payload
                );
            }


            // ACTION

            else if (type == "ACTION")
            {
                try
                {
                    HandleAction(

                        socketFd,

                        payload
                    );
                }

                catch (const std::exception& error)
                {
                    // Invalid actions are recoverable.
                    // Keep the simulation process alive.

                    SendMessage(

                        socketFd,

                        {

                            {"type", "ERROR"},

                            {"payload", {

                                {"message",

                                    error.what()}
                            }}
                        }
                    );
                }
            }


            // STOP

            else if (type == "STOP")
            {
                if (configured)
                {
                    auto finalState = GetState();

                    finalState["finished"] = true;

                    network.Stop();

                    SendMessage(

                        socketFd,

                        {

                            {"type", "FINISHED"},

                            {"payload",

                                finalState}
                        }
                    );
                }
                else
                {
                    SendMessage(

                        socketFd,

                        {

                            {"type", "FINISHED"},

                            {"payload", {

                                {"simulation_time_s", 0.0},

                                {"events_processed", 0},

                                {"finished", true},

                                {"metrics", json::object()},

                                {"snapshot", json::object()}
                            }}
                        }
                    );
                }

                running = false;
            }


            else
            {
                throw std::runtime_error(
                    "Unknown IPC message type: "
                    + type
                );
            }
        }

        Simulator::Destroy();

        close(socketFd);

        return 0;
    }

    catch (const std::exception& error)
    {
        std::cerr

            << "MANET IPC ERROR: "

            << error.what()

            << std::endl;

        if (socketFd >= 0)
        {
            try
            {
                SendMessage(

                    socketFd,

                    {

                        {"type", "ERROR"},

                        {"payload", {

                            {"message",

                                error.what()}
                        }}
                    }
                );
            }

            catch (...)
            {
            }
        }

        if (configured)
        {
            network.Stop();
        }

        Simulator::Destroy();

        if (socketFd >= 0)
        {
            close(socketFd);
        }

        return 1;
    }
}