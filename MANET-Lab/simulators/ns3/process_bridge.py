import json
import subprocess

from pathlib import Path

from simulators.ns3.config import NS3Config

from core.models.metrics import SimulationMetrics


class NS3ProcessBridge:

    RESULT_PREFIX = "MANET_RESULT "

    def __init__(self, ns3_path=None):

        if ns3_path is None:

            ns3_path = (
                Path.home()
                / "tools"
                / "ns-3.47"
            )

        self.ns3_path = Path(
            ns3_path
        ).expanduser().resolve()

        self.executable = (
            self.ns3_path / "ns3"
        )

        if not self.executable.is_file():

            raise FileNotFoundError(
                f"ns-3 not found: {self.executable}"
            )

    def build_command(self, config: NS3Config):

        arguments = [

            "scratch/manet-basic",

            f"--protocol={config.protocol.value}",

            f"--nodes={config.node_count}",

            f"--duration={config.duration_s}",

            f"--distance={config.distance_m}",

            f"--range={config.communication_range_m}",

            f"--seed={config.seed}",

            f"--run={config.run}"
        ]

        simulation_command = " ".join(
            arguments
        )

        return [

            str(self.executable),

            "run",

            simulation_command
        ]

    def run(self, config: NS3Config):

        command = self.build_command(
            config
        )

        try:

            process = subprocess.run(

                command,

                cwd=self.ns3_path,

                capture_output=True,

                text=True,

                timeout=config.timeout_s,

                check=False
            )

        except subprocess.TimeoutExpired as error:

            raise RuntimeError(
                "ns-3 simulation timed out"
            ) from error

        if process.returncode != 0:

            raise RuntimeError(

                "ns-3 execution failed:\n"

                + process.stdout

                + "\n"

                + process.stderr
            )

        result = self.parse_output(
            process.stdout
        )

        return result

    @classmethod
    def parse_output(cls, output):

        for line in reversed(
            output.splitlines()
        ):

            if line.startswith(
                cls.RESULT_PREFIX
            ):

                json_data = line[
                    len(cls.RESULT_PREFIX):
                ]

                return json.loads(json_data)

        raise ValueError(
            "MANET_RESULT JSON was not found"
        )

    @staticmethod
    def to_metrics(result):

        return SimulationMetrics(

            simulation_time_s=(
                result["simulation_time_s"]
            ),

            packets_sent=(
                result["packets_sent"]
            ),

            packets_received=(
                result["packets_received"]
            ),

            packets_dropped=(
                result["packets_dropped"]
            ),

            received_payload_bytes=(
                result["received_payload_bytes"]
            ),

            average_delay_ms=(
                result.get("average_delay_ms")
            ),

            jitter_ms=(
                result.get("jitter_ms")
            ),

            average_hop_count=(
                result.get("average_hop_count")
            )
        )