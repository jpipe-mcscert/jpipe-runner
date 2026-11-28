"""Diagnostics: what the runner reports about a model, a step library or a run.

A diagnostic is data. Its ``code`` is the contract that tests, reports and users rely on;
its ``message`` is written for humans and may be reworded at any time. A diagnostic about
an exception carries its traceback. Severity is real
(#118). An ``ERROR`` in loading or validation stops the run before any step executes;
while the steps run, an ``ERROR`` fails the element it is about, and the run goes on. A
``WARNING`` is reported and changes nothing else.

A code says where and how badly (ADR-0040): ``PnnS``, the phase that reports it (``L``
loading the model, ``I`` importing the step libraries, ``V`` validation, ``R`` running a
step), a number unique within the phase, and the severity it is declared with (``E``
error, ``W`` warning). A strict run reports a ``W`` code as an error: the code keeps the
severity it is declared with.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from traceback import FrameSummary, StackSummary, TracebackException

_PACKAGE = Path(__file__).resolve().parent


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


# ASCII: a code's number is two ASCII digits, not any Unicode digit.
CODE = re.compile(r"(?P<phase>[LIVR])(?P<number>\d{2})(?P<severity>[EW])", re.ASCII)
"""A diagnostic's code: its phase, its number within the phase, its declared severity."""

_DECLARED = {"E": Severity.ERROR, "W": Severity.WARNING}


def declared_severity(code: str) -> Severity:
    """The severity ``code`` is declared with, as its last letter says. Raises
    ``ValueError`` if ``code`` is not a code."""
    if (found := CODE.fullmatch(code)) is None:
        raise ValueError(f"{code!r} is not a diagnostic code, such as 'V08E'")
    return _DECLARED[found["severity"]]


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: Severity
    message: str
    element: str | None = None
    """The id of the element the diagnostic is about, if it is about one."""
    fix: str | None = None
    """What to do about it, when there is something specific to say."""
    traceback: TracebackException | None = field(default=None, compare=False, repr=False)
    """The exception behind it, when there is one: a step that raised (``R02E``), a library
    that failed to import (``I02E``) or declared a step it refused (``I03E``). Trimmed to
    the user's frames by ``user_traceback``. It is not part of what makes two diagnostics
    equal."""

    def __str__(self) -> str:
        where = f" [{self.element}]" if self.element else ""
        return f"{self.code} {self.severity}{where}: {self.message}"


def user_traceback(error: BaseException) -> TracebackException:
    """``error``'s traceback, as the author of a step library needs it.

    The frames of the runner and of ``importlib`` are left out, so the traceback starts in
    the library: what remains is where the author can act. It is kept structured, frame
    by frame, and holds no reference to the frames' variables.
    """
    trace = TracebackException.from_exception(error)
    trace.stack = StackSummary.from_list([f for f in trace.stack if _in_user_code(f)])
    return trace


class DeclarationError(TypeError):
    """A step library declares a step, an observable or an input that the authoring API
    refuses, as it is imported: reported as ``I03E``, not as a library that crashed."""


class DiagnosticsError(Exception):
    """What cannot go on, for every problem found: each a diagnostic, and the message
    their lines."""

    def __init__(self, diagnostics: Iterable[Diagnostic]) -> None:
        self.diagnostics = tuple(diagnostics)
        super().__init__("\n".join(str(diagnostic) for diagnostic in self.diagnostics))


def shown_path(filename: str, root: Path) -> str:
    """``filename`` as a report shows it: relative to ``root`` in POSIX form when it is a file
    under ``root``, so that it reads the same on every machine; unchanged otherwise."""
    if filename.startswith("<"):  # <string>, <frozen importlib._bootstrap>: not a file
        return filename
    relative = under_root(Path(filename), root)
    return filename if relative is None else relative


def under_root(path: Path, root: Path) -> str | None:
    """``path`` relative to ``root``, in POSIX form, once both are resolved, so that a
    directory reached through a link is the one it links to; ``None`` if it is not under
    ``root``, on another drive included, or cannot be resolved, as a symbolic link loop
    cannot before Python 3.13."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except (OSError, RuntimeError, ValueError):
        return None


def _in_user_code(frame: FrameSummary) -> bool:
    if frame.filename.startswith("<frozen importlib"):
        return False
    return not Path(frame.filename).resolve().is_relative_to(_PACKAGE)
