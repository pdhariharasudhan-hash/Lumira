import json
import math
import os
import tempfile
import time
from copy import deepcopy
from pathlib import Path
from threading import RLock
from typing import Any, Callable


class PersistenceIntegrityError(ValueError):
    pass


class AtomicJsonStore:
    _lock = RLock()

    def __init__(self, path: str | Path):
        self.path = Path(path)

    @staticmethod
    def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON object key")
            result[key] = value
        return result

    @staticmethod
    def _finite_number(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Non-finite JSON number")
        return number

    @classmethod
    def _decode(cls, raw: str) -> Any:
        return json.loads(raw, object_pairs_hook=cls._unique_object,
                          parse_float=cls._finite_number, parse_constant=cls._finite_number)

    def _read_unlocked(self, default: Any) -> Any:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return deepcopy(default)
        except (OSError, UnicodeError) as exc:
            raise PersistenceIntegrityError(f"Cannot read valid JSON from {self.path}") from exc
        try:
            return self._decode(raw)
        except (ValueError, RecursionError) as exc:
            raise PersistenceIntegrityError(
                f"Cannot read valid JSON from {self.path}"
            ) from exc

    def read(self, default: Any = None) -> Any:
        with self._lock:
            return self._read_unlocked(default)

    def initialize_if_missing(self, default: Any) -> bool:
        """Initialize once without replacing an existing document in this process."""
        with self._lock:
            if self.path.exists() or self.path.is_symlink():
                return False
            self._write_unlocked(deepcopy(default))
            return True

    def write(self, value: Any) -> None:
        with self._lock:
            self._write_unlocked(value)

    def update(
        self,
        mutator: Callable[[Any], Any],
        default: Any = None,
    ) -> Any:
        with self._lock:
            document = self._read_unlocked(default)
            result = mutator(document)
            self._write_unlocked(document)
            return result

    def _write_unlocked(self, value: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                try:
                    json.dump(value, temporary_file, indent=2, ensure_ascii=False, allow_nan=False)
                except (TypeError, ValueError, RecursionError) as exc:
                    raise PersistenceIntegrityError("Stored data must be finite, JSON-compatible values") from exc
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            # Verify the serialized bytes before replacing the previous document.
            # JSON key coercion can otherwise write duplicate object keys.
            try:
                self._decode(temporary_path.read_text(encoding="utf-8"))
            except (ValueError, RecursionError) as exc:
                raise PersistenceIntegrityError("Stored data must be unambiguous, finite JSON") from exc
            # Windows scanners and concurrent processes can briefly retain a
            # sharing lock on a file; os.replace then reports either a sharing
            # violation (32/33) or access denied (5). Retry only those
            # transient codes, never an arbitrary write failure. The old
            # document remains intact.
            for attempt in range(5):
                try:
                    os.replace(temporary_path, self.path)
                    break
                except OSError as exc:
                    if getattr(exc, "winerror", None) not in (5, 32, 33) or attempt == 4:
                        raise
                    time.sleep(0.025 * (2 ** attempt))
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()