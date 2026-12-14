import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_file: Path
    host: str = "127.0.0.1"
    port: int = 8000

    @classmethod
    def from_environment(cls) -> "Settings":
        default_data_file = Path(__file__).resolve().parent.parent / "data.json"
        configured_data_file = Path(
            os.environ.get("APP_DATA_FILE", str(default_data_file))
        ).expanduser()
        data_file = configured_data_file.resolve()

        try:
            port = int(os.environ.get("APP_PORT", "8000"))
        except ValueError as error:
            raise ValueError("APP_PORT must be an integer.") from error
        if not 1 <= port <= 65535:
            raise ValueError("APP_PORT must be between 1 and 65535.")

        return cls(
            data_file=data_file,
            host=os.environ.get("APP_HOST", "127.0.0.1"),
            port=port,
        )
