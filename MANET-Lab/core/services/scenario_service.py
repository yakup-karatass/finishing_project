from pathlib import Path

from core.models.scenario import ScenarioConfig


class ScenarioService:

    @staticmethod
    def save(scenario: ScenarioConfig, path: str):

        file_path = Path(path)

        file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        file_path.write_text(
            scenario.model_dump_json(indent=4),
            encoding="utf-8"
        )

    @staticmethod
    def load(path: str) -> ScenarioConfig:

        file_path = Path(path)

        data = file_path.read_text(
            encoding="utf-8"
        )

        return ScenarioConfig.model_validate_json(
            data
        )