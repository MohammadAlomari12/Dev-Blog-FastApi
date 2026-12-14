import json
import logging
import os
import stat
import tempfile
from collections.abc import Callable
from pathlib import Path
from threading import RLock
from typing import TypeVar

from app.data.json_stream import read_array_page as read_streaming_array_page
from app.exceptions import DataStoreError

logger = logging.getLogger(__name__)
Result = TypeVar("Result")


class JsonFile:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = RLock()

    def read(self) -> dict[str, object]:
        with self._lock:
            return self._read_unlocked()

    def read_array_page(
        self,
        *,
        array_field: str,
        retained_fields: set[str],
        offset: int,
        limit: int,
        parse_item: Callable[[object], Result],
        matches: Callable[[Result], bool] | None = None,
    ) -> tuple[dict[str, object], list[Result], int]:
        with self._lock:
            try:
                with self.path.open("r", encoding="utf-8") as file:
                    return read_streaming_array_page(
                        file,
                        array_field=array_field,
                        retained_fields=retained_fields,
                        offset=offset,
                        limit=limit,
                        parse_item=parse_item,
                        matches=matches,
                    )
            except FileNotFoundError as error:
                logger.error("Configured JSON data file is missing.")
                raise DataStoreError("Data store unavailable.") from error
            except json.JSONDecodeError as error:
                logger.error("Configured JSON data file contains invalid JSON.")
                raise DataStoreError("Data store unavailable.") from error
            except OSError as error:
                logger.exception("Could not read the configured JSON data file.")
                raise DataStoreError("Data store unavailable.") from error

    def update(
        self,
        change: Callable[
            [dict[str, object]], tuple[dict[str, object], Result]
        ],
    ) -> Result:
        with self._lock:
            document = self._read_unlocked()
            updated_document, result = change(document)
            self._write_unlocked(updated_document)
            return result

    def _read_unlocked(self) -> dict[str, object]:
        try:
            with self.path.open("r", encoding="utf-8") as file:
                document = json.load(file)
        except FileNotFoundError as error:
            logger.error("Configured JSON data file is missing.")
            raise DataStoreError("Data store unavailable.") from error
        except json.JSONDecodeError as error:
            logger.error("Configured JSON data file contains invalid JSON.")
            raise DataStoreError("Data store unavailable.") from error
        except OSError as error:
            logger.exception("Could not read the configured JSON data file.")
            raise DataStoreError("Data store unavailable.") from error

        if not isinstance(document, dict):
            logger.error("Configured JSON data file must contain an object.")
            raise DataStoreError("Data store unavailable.")
        return document

    def _write_unlocked(self, document: dict[str, object]) -> None:
        temporary_path: Path | None = None
        try:
            existing_mode = (
                stat.S_IMODE(self.path.stat().st_mode) & 0o777
                if self.path.exists()
                else None
            )
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as file:
                temporary_path = Path(file.name)
                json.dump(document, file, indent=2, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            if existing_mode is not None:
                os.chmod(temporary_path, existing_mode)
            os.replace(temporary_path, self.path)
        except (OSError, TypeError, ValueError) as error:
            logger.exception("Could not write the configured JSON data file.")
            raise DataStoreError("Data store unavailable.") from error
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
