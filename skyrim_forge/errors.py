from __future__ import annotations

import errno
import os
from typing import Any, Iterable


class ForgeError(RuntimeError):
    """Base Forge error.

    `fix` (one concrete next step) and `accepted_roots` (the configured folders a refused path
    would have been allowed under) are optional structured details; the CLI emits them as extra
    JSON keys beside `message`. str(error) stays the message alone, so MCP output keeps its shape.
    """

    def __init__(self, *args: Any, fix: str = "", accepted_roots: Iterable[Any] | None = None) -> None:
        super().__init__(*args)
        self.fix = fix
        self.accepted_roots = [str(root) for root in accepted_roots] if accepted_roots is not None else None


class ConfigurationError(ForgeError):
    pass


class ValidationError(ForgeError):
    pass


class SafetyError(ForgeError):
    pass


class ToolError(ForgeError):
    pass


class ApprovalError(SafetyError):
    pass


def not_found(path: Any) -> FileNotFoundError:
    """A FileNotFoundError that says what is missing in words; `.filename` keeps the bare path."""
    return FileNotFoundError(errno.ENOENT, "File or folder not found", os.fspath(path) if isinstance(path, os.PathLike) else str(path))


# Plain words for the OSError kinds a user can cause; anything else falls back to strerror.
_OS_WORDS = (
    (FileNotFoundError, "File or folder not found"),
    (FileExistsError, "Already exists; Forge does not overwrite it"),
    (IsADirectoryError, "Expected a file but found a folder"),
    (NotADirectoryError, "Expected a folder but found a file"),
    (PermissionError, "Permission denied"),
)


def describe(exc: BaseException) -> str:
    """One readable sentence for an exception, never a bare path.

    `FileNotFoundError(path)` (one path-like argument, no errno) and `OSError(errno, strerror,
    filename)` both become "<what went wrong>: <path>". Other messages pass through unchanged.
    """
    if isinstance(exc, OSError):
        words = next((text for kind, text in _OS_WORDS if isinstance(exc, kind)), "")
        if exc.filename is not None:
            label = words or exc.strerror or type(exc).__name__
            target = os.fspath(exc.filename) if isinstance(exc.filename, os.PathLike) else str(exc.filename)
            if exc.filename2 is not None:
                target += f" -> {exc.filename2}"
            return f"{label}: {target}"
        if len(exc.args) == 1 and isinstance(exc.args[0], os.PathLike):
            return f"{words or type(exc).__name__}: {os.fspath(exc.args[0])}"
    return str(exc)
