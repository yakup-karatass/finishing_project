#pragma once
#include <cstdlib>
#include <string>

#include "ns3/energy-module.h"
#include "ns3/wifi-module.h"
#include "ns3/double.h"
#include "ns3/simulator.h"
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <map>
#include <stdexcept>

// The simulator retains one PHY and optionally one energy source per node.
class ManetResources
{
    using Json = nlohmann::json;
    using Phy = ns3::Ptr<ns3::WifiPhy>;
    using Source = ns3::Ptr<ns3::energy::BasicEnergySource>;
    using Radio = ns3::Ptr<ns3::WifiRadioEnergyModel>;
    std::map<uint32_t, Phy> m_phys;
    std::map<uint32_t, Source> m_sources;
    std::map<uint32_t, Radio> m_radios;
    bool m_powerEnabled = false;
    double m_minimum = 0;
    double m_maximum = 25;
    double m_initialEnergy = 0;

    static void OnRadioEnergyChanged(ns3::WifiRadioEnergyModel* radio, ns3::WifiPhy* phy,
                                     double, double)
    {
        // This trace fires before ChangeState commits the new radio state.
        // Defer the check to avoid re-entering the energy model from its trace.
        ns3::Simulator::ScheduleNow([radio = Radio(radio), phy = Phy(phy)] {
            if (radio->GetCurrentState() == ns3::WifiPhyState::OFF && !phy->IsStateOff())
                phy->SetOffMode();
        });
    }

public:
    void Install(const Json& network, const Json& configs,
                 const ns3::NodeContainer& nodes, const ns3::NetDeviceContainer& devices)
    {
        m_powerEnabled = network.value("tx_power_control_enabled", false);
        m_minimum = network.value("min_tx_power_dbm", 0.0);
        m_maximum = network.value("max_tx_power_dbm", 25.0);
        if (!std::isfinite(m_minimum) || !std::isfinite(m_maximum) ||
            m_minimum < -30 || m_maximum > 30 || m_minimum > m_maximum)
            throw std::runtime_error("Invalid TX power limits");
        const auto initialEnergy = network.value("energy_initial_j", Json(nullptr));
        for (uint32_t i = 0; i < devices.GetN(); ++i)
        {
            const auto& config = configs.at(i);
            const auto id = config.at("node_id").get<uint32_t>();
            auto wifi = ns3::DynamicCast<ns3::WifiNetDevice>(devices.Get(i));
            m_phys.emplace(id, wifi->GetPhy());
            if (m_powerEnabled)
            {
                const double power = config.value("tx_power_dbm", network.at("tx_power_dbm").get<double>());
                ValidatePower(id, power);
                SetPower(id, power);
            }
        }
        if (initialEnergy.is_null()) return;
        m_initialEnergy = initialEnergy.get<double>();
        if (!std::isfinite(m_initialEnergy) || m_initialEnergy < 0.1)
            throw std::runtime_error("Initial radio energy must be at least 0.1 J");
        const double globalPower = network.at("tx_power_dbm").get<double>();
        if (!m_powerEnabled && (!std::isfinite(globalPower) || globalPower < -30 || globalPower > 30))
            throw std::runtime_error("Radio energy requires fixed TX power between -30 and 30 dBm");
        // With 30 dBm output and 10% PA efficiency, draw stays below 15 W.
        // Limit integration to 5% of a battery per tick so ns-3's 10%
        // shutdown threshold is evaluated before the source could overdraw.
        const auto update = ns3::Seconds(std::min(0.1, m_initialEnergy * 0.05 / 15.0));
        ns3::BasicEnergySourceHelper sourceHelper;
        sourceHelper.Set("BasicEnergySourceInitialEnergyJ", ns3::DoubleValue(m_initialEnergy));
        sourceHelper.Set("BasicEnergySupplyVoltageV", ns3::DoubleValue(3.0));
        sourceHelper.Set("PeriodicEnergyUpdateInterval", ns3::TimeValue(update));
        auto sources = sourceHelper.Install(nodes);
        ns3::WifiRadioEnergyModelHelper radioHelper;
        radioHelper.SetTxCurrentModel("ns3::LinearWifiTxCurrentModel",
                                     "Voltage", ns3::DoubleValue(3.0));
        auto radios = radioHelper.Install(devices, sources);
        for (uint32_t i = 0; i < devices.GetN(); ++i)
        {
            auto id = configs.at(i).at("node_id").get<uint32_t>();
            m_sources.emplace(id,
                              ns3::DynamicCast<ns3::energy::BasicEnergySource>(sources.Get(i)));
            auto radio = ns3::DynamicCast<ns3::WifiRadioEnergyModel>(radios.Get(i));
            auto phy = m_phys.at(id);
            if (!radio || !radio->TraceConnectWithoutContext(
                    "TotalEnergyConsumption", ns3::MakeBoundCallback(
                        &ManetResources::OnRadioEnergyChanged, ns3::PeekPointer(radio),
                        ns3::PeekPointer(phy))))
                throw std::runtime_error("Wi-Fi radio energy trace is unavailable");
            m_radios.emplace(id, radio);
            {const char* v=std::getenv(("LAB_ENERGY_"+std::to_string(id)).c_str()); if(v) m_sources.at(id)->SetInitialEnergy(std::atof(v));}
        }
    }

    void ValidatePower(uint32_t node, double power) const
    {
        if (!m_powerEnabled) throw std::runtime_error("TX power control is disabled");
        if (!m_phys.count(node) || !std::isfinite(power) || power < m_minimum || power > m_maximum)
            throw std::runtime_error("TX power is outside the configured node limits");
    }

    void SetPower(uint32_t node, double power)
    {
        const auto& phy = m_phys.at(node);
        phy->SetAttribute("TxPowerStart", ns3::DoubleValue(power));
        phy->SetAttribute("TxPowerEnd", ns3::DoubleValue(power));
    }

    bool PowerEnabled() const { return m_powerEnabled; }
    bool EnergyEnabled() const { return !m_sources.empty(); }

    double GetPower(uint32_t node) const
    {
        ns3::DoubleValue power;
        m_phys.at(node)->GetAttribute("TxPowerStart", power);
        return power.Get();
    }

    void AddNodeState(uint32_t node, Json& state)
    {
        if (m_powerEnabled) state["tx_power_dbm"] = GetPower(node);
        if (EnergyEnabled())
        {
            state["remaining_energy_j"] = m_sources.at(node)->GetRemainingEnergy();
            state["radio_off"] = m_phys.at(node)->IsStateOff();
            state["radio_energy_model_off"] =
                m_radios.at(node)->GetCurrentState() == ns3::WifiPhyState::OFF;
        }
    }

    double TotalConsumed()
    {
        double total = 0;
        for (const auto& [id, source] : m_sources)
        {
            total += m_initialEnergy - source->GetRemainingEnergy();
        }
        return std::max(0.0, total);
    }
};
