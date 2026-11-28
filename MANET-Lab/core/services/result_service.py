import csv
import json

from pathlib import Path
from os import environ
from datetime import datetime, timezone
from uuid import uuid4

from core.models.metrics import SimulationMetrics


class ResultService:

    ROOT = (
        Path(__file__).resolve().parents[2]
        / "results"
    )

    @classmethod
    def results_root(cls):
        override = environ.get("MANET_RESULTS_PATH")
        return Path(override).expanduser() if override else cls.ROOT

    @staticmethod
    def metrics_to_dict(
        metrics: SimulationMetrics
    ):

        data = metrics.model_dump(
            mode="json"
        )

        data["pdr_percent"] = (
            metrics.pdr_percent
        )

        data["goodput_kbps"] = (
            metrics.goodput_kbps
        )

        data["routing_overhead"] = (
            metrics.routing_overhead
        )

        return data

    @classmethod
    def save_experiment(
        cls,
        scenario,
        final_metrics,
        metrics_history,
        extra_config=None,
        stopped=False
    ):

        now = datetime.now(timezone.utc)

        timestamp = now.strftime(
            "%Y%m%d_%H%M%S"
        )

        unique_id = uuid4().hex[:8]

        experiment_id = (

            f"{timestamp}_"

            f"{scenario.simulation.algorithm_id}_"

            f"{unique_id}"
        )

        directory = cls.results_root() / experiment_id

        directory.mkdir(
            parents=True,
            exist_ok=False
        )

        scenario_path = directory / "scenario.json"

        scenario_path.write_text(

            scenario.model_dump_json(indent=4),

            encoding="utf-8"
        )

        metadata = {

            "experiment_id": experiment_id,

            "created_at": now.isoformat(),

            "scenario_name": scenario.name,

            "simulator":
                scenario.simulation.simulator.value,

            "algorithm":
                scenario.simulation.algorithm_id,

            "seed":
                scenario.simulation.seed,

            "node_count":
                scenario.node_count,

            "malicious_count":
                scenario.malicious_count,

            "status":
                "stopped" if stopped else "completed",

            "extra_config":
                extra_config or {}
        }

        cls.write_json(

            directory / "metadata.json",

            metadata
        )

        cls.write_json(

            directory / "summary.json",

            cls.metrics_to_dict(final_metrics)
        )

        rows = [

            cls.metrics_to_dict(metrics)

            for metrics in metrics_history
        ]

        if rows:

            with (
                directory / "metrics.csv"
            ).open(

                "w",

                newline="",

                encoding="utf-8"

            ) as file:

                writer = csv.DictWriter(

                    file,

                    fieldnames=list(rows[0].keys())
                )

                writer.writeheader()

                writer.writerows(rows)

        return directory

    @staticmethod
    def write_json(path, data):

        path.write_text(

            json.dumps(
                data,
                indent=4,
                ensure_ascii=False
            ),

            encoding="utf-8"
        )

    @classmethod
    def list_experiments(cls):
        root = cls.results_root()

        if not root.exists():
            return []

        experiments = []

        for directory in sorted(

            root.iterdir(),

            reverse=True
        ):

            if not directory.is_dir():
                continue

            metadata_path = (
                directory / "metadata.json"
            )

            summary_path = (
                directory / "summary.json"
            )

            if (
                not metadata_path.exists()
                or not summary_path.exists()
            ):
                continue

            try:

                metadata = json.loads(

                    metadata_path.read_text(
                        encoding="utf-8"
                    )
                )

                summary = json.loads(

                    summary_path.read_text(
                        encoding="utf-8"
                    )
                )

                experiments.append({

                    "metadata": metadata,

                    "summary": summary,

                    "path": directory
                })

            except (OSError, ValueError):

                continue

        return experiments
