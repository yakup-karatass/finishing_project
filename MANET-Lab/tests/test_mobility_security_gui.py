import os
import json
from time import monotonic, sleep

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pyqtgraph")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent, Qt

from gui.pages.simulation_page import SimulationPage
from gui.pages.benchmark_page import BenchmarkPage
from gui.pages.campaign_results import CampaignResults
from gui.pages.topology_page import TopologyPage
from gui.widgets.telemetry_panel import TelemetryPanel
from gui.widgets.live_topology_view import LiveTopologyView
from run_ns3_custom_routing import create_custom_scenario
from simulators.ns3.simulator import NS3Simulator
from tests.test_ns3_observations import create_snapshot


@pytest.fixture(scope="session")
def qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


@pytest.fixture
def make_widget(qt_app):
    widgets = []

    def create(widget_class, *args):
        widget = widget_class(*args)
        widgets.append(widget)
        return widget

    yield create
    for widget in reversed(widgets):
        widget.close()
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def select(widget, value):
    index = widget.findData(value)
    assert index >= 0
    widget.setCurrentIndex(index)


def test_benchmark_page_launches_and_opens_mock_campaign(make_widget, qt_app, tmp_path, monkeypatch):
    monkeypatch.setenv("MANET_RESULTS_PATH", str(tmp_path / "results"))
    data = create_custom_scenario().model_dump(mode="json")
    data["simulation"].update(simulator="mock", duration_s=2)
    for flow in data["traffic"]["flows"]:
        flow.update(start_time_s=0.2, end_time_s=1.8)
    (tmp_path / "case.json").write_text(json.dumps(data), encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "shared_app": False,
        "scenarios": [{"name": "check", "scenario": "case.json", "range_m": 80}],
        "algorithms": ["random_routing"], "seeds": [42, 43],
    }), encoding="utf-8")
    benchmark = make_widget(BenchmarkPage)
    benchmark.set_manifest(manifest)
    benchmark.plugins.setText("algorithms.benchmark_example:ExampleDirectAlgorithm")
    benchmark.start()
    deadline = monotonic() + 20
    while benchmark.running and monotonic() < deadline:
        qt_app.processEvents()
        sleep(0.01)
    qt_app.processEvents()
    if benchmark.running:
        benchmark.process.kill()
        benchmark.process.waitForFinished(5000)
        pytest.fail("Mock benchmark timed out")
    assert benchmark.status.text() == "Campaign complete", benchmark.log.toPlainText()
    assert benchmark.progress.value() == 4
    assert benchmark.open_button.isEnabled()
    results = make_widget(CampaignResults)
    results.refresh()
    assert results.table.rowCount() == 2
    assert {row["algorithm"] for row in results.rows} == {"random_routing", "example_direct"}
    assert results.export_button.isEnabled()


def test_configuration_reaches_ns3_scenario(make_widget):
    base = create_custom_scenario()
    topology = make_widget(TopologyPage)
    topology.topology.load_nodes(base.nodes)
    topology.seed_input.setValue(42)
    page = make_widget(SimulationPage, topology)
    panel = page.config_panel
    select(panel.simulator_input, "ns3")
    assert not panel.attack_input.isEnabled()
    select(panel.algorithm_input, "etx_routing")
    select(panel.attack_input, "grayhole")
    select(panel.mobility_input, "random_waypoint")
    assert panel.pause_time.isEnabled()
    assert panel.attackers.count() == 2
    panel.attackers.item(0).setCheckState(Qt.CheckState.Checked)
    panel.attack_start.setValue(10)
    panel.attack_end.setValue(25)
    panel.drop_probability.setValue(0.35)
    panel.area_width.setValue(650)
    panel.node_power.setChecked(True)
    panel.min_power.setValue(10)
    panel.initial_energy.setValue(100)
    panel.queue_capacity.setValue(40)
    scenario = page.build_scenario()
    NS3Simulator().configure(scenario)
    assert scenario.attack.malicious_node_ids == [1]
    assert scenario.attack.end_time_s == 25
    assert scenario.attack.packet_drop_probability == pytest.approx(0.35)
    assert scenario.mobility.model.value == "random_waypoint"
    assert scenario.mobility.area_width_m == 650
    assert scenario.network.tx_power_control_enabled
    assert scenario.network.min_tx_power_dbm == 10
    assert scenario.network.energy_initial_j == 100
    assert scenario.network.max_queue_packets == 40
    assert topology.build_scenario().nodes[1].role.value == "normal"
    select(panel.algorithm_input, "olsr")
    assert page.build_scenario().attack.malicious_node_ids == []


def snapshot_for_gui():
    snapshot = create_snapshot()
    for index, node in enumerate(snapshot["nodes"]):
        node.update(x=50 + 50 * index, y=50, speed_mps=1, velocity_x=1,
                    velocity_y=0, velocity_z=0)
    snapshot["mobility"] = {"area_width_m": 650, "area_height_m": 400}
    snapshot["neighbor_tables"][0]["neighbors"][0].update(first_seen_s=2, received_hello=9)
    snapshot["security"] = {"attack_type": "blackhole", "active": True,
                            "nodes": [{"node_id": 1, "active": True, "dropped_packets": 8}]}
    snapshot["routing_tables"] = [{"node_id": 0,
                                   "routes": [{"destination_id": 2, "next_hop_id": 1}]}]
    snapshot["forwarding_evidence"] = [{"observer_id": 0, "neighbor_id": 1,
                                        "overheard": 9, "unobserved": 0, "pending": 1, "age_s": 0.2}]
    return snapshot


def test_telemetry_renders_local_estimates_and_operator_details(make_widget):
    panel = make_widget(TelemetryPanel)
    snapshot = snapshot_for_gui()
    snapshot["nodes"][0].update(queue_length=2, telemetry={
        "queue_capacity_packets": 2, "queue_peak_packets": 2,
        "queue_failed_enqueue_reports": 3, "queue_expired_reports": 1,
    })
    panel.update_snapshot(snapshot)
    panel.select_node(0)
    assert panel.values["routes"].text() == "N2 → N1"
    assert panel.values["queue"].text() == "2 / 2 packets"
    assert panel.values["queue_peak"].text() == "2"
    assert panel.values["queue_enqueue_failures"].text() == "3"
    assert panel.values["queue_expired"].text() == "1"
    columns = {panel.table.horizontalHeaderItem(i).text(): i for i in range(panel.table.columnCount())}
    assert float(panel.table.item(0, columns["Trust"]).text()) > 0.8
    assert float(panel.table.item(0, columns["Stability"]).text()) > 0
    assert panel.table.item(0, columns["Forwarding observations"]).text() == "9"
    panel.select_node(1)
    assert panel.values["attack"].text() == "Active · 8 drops"
    assert panel.values["velocity"].text() == "1.00, 0.00, 0.00"


def test_live_topology_renders_attack_and_link_loss(make_widget):
    view = make_widget(LiveTopologyView)
    snapshot = snapshot_for_gui()
    view.update_snapshot(snapshot)
    view._render()
    assert view.graphics_scene.sceneRect().width() == 650
    assert any("attack active" in item.toolTip() for item in view.graphics_scene.items())
    snapshot["neighbor_tables"] = []
    snapshot["simulation_time_s"] += 0.1
    view.update_snapshot(snapshot)
    view._render()
    assert any(getattr(item, "pen", lambda: None)() is not None
               and item.pen().style() == Qt.PenStyle.DotLine
               for item in view.graphics_scene.items())
