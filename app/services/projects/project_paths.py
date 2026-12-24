import re
from pathlib import Path

PROJECT_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
PROJECT_VERSION_PATTERN = re.compile(r"^v[1-9][0-9]{0,8}$")
PROJECT_FILE_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,200}$")
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
}


def is_link(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def valid_project_name(name: str) -> bool:
    return isinstance(name, str) and bool(PROJECT_NAME_PATTERN.fullmatch(name)) and name.upper() not in _WINDOWS_RESERVED


def valid_project_filename(name: str) -> bool:
    return (
        isinstance(name, str)
        and bool(PROJECT_FILE_PATTERN.fullmatch(name))
        and name not in {".", ".."}
        and not name.endswith(".")
        and name.split(".", 1)[0].upper() not in _WINDOWS_RESERVED
    )


def resolve_project_path(
    project: str,
    version: str | None = None,
    file_name: str | None = None,
    root: str | Path = "generated",
) -> Path | None:
    if not valid_project_name(project):
        return None
    parts = [project]
    if version is not None:
        if not isinstance(version, str) or not PROJECT_VERSION_PATTERN.fullmatch(version):
            return None
        parts.append(version)
    if file_name is not None:
        if not valid_project_filename(file_name):
            return None
        parts.append(file_name)

    try:
        root_path = Path(root)
        if is_link(root_path):
            return None
        base = root_path.resolve()
        raw_candidate = base.joinpath(*parts)
        cursor = base
        for part in parts:
            cursor = cursor / part
            if is_link(cursor):
                return None
        candidate = raw_candidate.resolve()
        if candidate == base or base not in candidate.parents:
            return None
        if file_name is not None:
            expected_parent = base.joinpath(*parts[:-1]).resolve()
            if candidate.parent != expected_parent:
                return None
        return candidate
    except (OSError, RuntimeError, ValueError):
        return None
