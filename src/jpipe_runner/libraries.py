"""Libraries: importing a run's step libraries, and forgetting them after it (ADR-0020).

``imported`` is a context manager. Inside it, the libraries are imported, each as a module
named after its file (``steps.py`` is ``steps``), or, when several have that file name,
after its file and the end of its directory that tells them apart (``tested/steps.py`` is
``tested_steps``, ADR-0043), registered in ``sys.modules``, and the
``python_path`` entries are first on ``sys.path``: the steps run inside it, so that what
they import when called is found as it was when they were imported. On exit, ``sys.path``
is restored exactly, whatever happened, and the libraries are dropped from
``sys.modules``, with the modules imported from the ``python_path`` entries, so that two
runs in one process share nothing (ADR-0009).

A library that cannot be imported is never skipped, nor reported as a bare traceback
(v3, #75). Each problem becomes a diagnostic, and they are raised together in a
``StepLibraryLoadError``: ``I01E`` when a step library's file name cannot be its module's name,
before anything is imported, then, for each library whose import raised, ``I03E`` when the
authoring API refused one of its declarations (a ``DeclarationError``), and ``I02E`` for
anything else. The import of a library stops at its first refused declaration.
"""

import importlib.abc
import importlib.machinery
import importlib.util
import logging
import os
import sys
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from os import PathLike
from pathlib import Path
from traceback import TracebackException
from types import ModuleType

from jpipe_runner.diagnostics import (
    DeclarationError,
    Diagnostic,
    DiagnosticsError,
    Severity,
    user_traceback,
)

UNUSABLE_STEP_LIBRARY_NAME = "I01E"
STEP_LIBRARY_IMPORT_FAILED = "I02E"
DECLARATION_REFUSED = "I03E"

_LOG = logging.getLogger(__name__)

_RENAME = "Rename the step library's file: its name, without '.py', is the name of its module."
_RENAME_APART = (
    "Rename the step library's file, or the directory that tells it apart from the step "
    "libraries of the same file name: its module is named after both."
)


class StepLibraryLoadError(DiagnosticsError):
    """Step libraries that cannot be imported. It carries every problem, as diagnostics:
    the ``I02E`` or ``I03E`` of a step library whose import raised carries its traceback."""


@contextmanager
def imported(
    libraries: Iterable[str | PathLike[str]], python_path: Iterable[str | PathLike[str]] = ()
) -> Iterator[tuple[ModuleType, ...]]:
    """The modules of ``libraries``, imported with ``python_path`` first on ``sys.path``.

    Raises ``FileNotFoundError`` if a library is not a file, ``NotADirectoryError`` if a
    ``python_path`` entry is not a directory, and ``StepLibraryLoadError`` if a library cannot
    be imported. A library given twice is imported once.
    """
    # A library given twice, however its path is spelled, is imported once.
    files: list[Path] = []
    for library in map(Path, libraries):
        if library.resolve() not in {file.resolve() for file in files}:
            files.append(library)
    for file in files:
        if not file.is_file():
            raise FileNotFoundError(f"no step library at {file}")
    entries = list(dict.fromkeys(Path(entry).resolve() for entry in python_path))
    for entry in entries:
        if not entry.is_dir():
            raise NotADirectoryError(f"the python path {entry} is not a directory")

    names = module_names(files)
    # A step library told apart from another is importable by its module's name from the
    # start, whatever the order the libraries are given in (ADR-0043).
    finder = _TheirNames({name: file for file, name in names.items() if name != file.stem})
    saved_path, saved_modules = list(sys.path), set(sys.modules)
    sys.path[:0] = [str(entry) for entry in entries]
    try:
        # Checked before the finder is in place, which would find the names it is given.
        if problems := list(_unusable_names(names)):
            raise StepLibraryLoadError(problems)
        sys.meta_path.insert(0, finder)
        yield _import_all(names)
    finally:
        if finder in sys.meta_path:
            sys.meta_path.remove(finder)
        sys.path[:] = saved_path
        _forget(set(sys.modules) - saved_modules, set(names.values()), entries)


class _TheirNames(importlib.abc.MetaPathFinder):
    """Finds the step libraries named after their directories, by those names: no
    directory of ``sys.path`` holds a file called ``tested_steps.py``."""

    def __init__(self, files: dict[str, Path]) -> None:
        self._files = files

    def find_spec(
        self, fullname: str, path: object = None, target: object = None
    ) -> importlib.machinery.ModuleSpec | None:
        file = self._files.get(fullname)
        return (
            None
            if file is None
            else importlib.util.spec_from_file_location(fullname, file.resolve())
        )


def module_names(files: Iterable[Path]) -> dict[Path, str]:
    """The name of each library's module: its file's name without ``.py``, or, for the
    libraries whose file names are the same, that name after the shortest end of the
    library's directory that tells it apart from the others, joined by ``_`` (#205):
    ``tested/steps.py`` and ``documented/steps.py`` are ``tested_steps`` and
    ``documented_steps``."""
    files = list(files)
    by_stem: dict[str, list[Path]] = {}
    for file in files:
        by_stem.setdefault(file.stem, []).append(file)
    names: dict[Path, str] = {}
    for file in files:
        same = by_stem[file.stem]
        names[file] = file.stem if len(same) == 1 else _told_apart(file, same)
    return names


def _told_apart(file: Path, same: list[Path]) -> str:
    """``file``'s name, after the fewest of its directories that no other of ``same``
    ends with. Its directories are counted from the working directory, the run's root, so
    that a step library has the same name on every machine; one with no directory there,
    or with none that tells it apart, keeps its file's name."""
    mine = _directories(file)
    for count in range(1, len(mine) + 1):
        ending = mine[-count:]
        if all(_directories(other)[-count:] != ending for other in same if other != file):
            return "_".join((*ending, file.stem))
    return file.stem


def _directories(file: Path) -> tuple[str, ...]:
    """The directories of ``file`` from the working directory, as given, symbolic links
    included: the ones the author sees. A file outside it counts them from the root."""
    absolute = Path(os.path.abspath(file)).parent
    root = Path.cwd()
    if absolute.is_relative_to(root):
        return absolute.relative_to(root).parts
    return absolute.parts[1:]


def _unusable_names(names: dict[Path, str]) -> Iterator[Diagnostic]:
    """A diagnostic for each library that cannot be imported under its module's name."""
    by_name: dict[str, list[Path]] = {}
    for file, name in names.items():
        by_name.setdefault(name, []).append(file)
    for name, same in by_name.items():
        fix = _RENAME if name == same[0].stem else _RENAME_APART
        if name != same[0].stem and (found := _found_as(same[0])) is not None:
            # Imported again under its file's name, its steps would be declared twice.
            yield _unusable(
                f"{same[0]}: named {name!r}, since another step library has its file name, "
                f"it is also found as {same[0].stem!r}, at {found}, on the python path",
                "Rename the step library's file, or leave its directory out of the python "
                "path: a step library is imported once, under one name.",
            )
            continue
        if not name.isidentifier():
            yield _unusable(f"{same[0]}: {name!r} is not a Python identifier", fix)
        elif len(same) > 1:
            paths = ", ".join(map(str, same))
            yield _unusable(f"{len(same)} step libraries are named {name!r}: {paths}", fix)
        elif (other := _other_module(name, same[0])) is not None:
            yield _unusable(f"{same[0]}: {name!r} is already the name of {other}", fix)


def _found_as(file: Path) -> str | None:
    """Where the module of ``file``'s own name is found, if it is ``file`` itself."""
    try:
        spec = importlib.util.find_spec(file.stem)
    except (ImportError, ValueError):
        return None
    if spec is None or not spec.has_location or spec.origin is None:
        return None
    return spec.origin if Path(spec.origin).resolve() == file.resolve() else None


def _other_module(name: str, file: Path) -> str | None:
    """What else ``name`` designates as a module, if anything but ``file``: ``a module,
    at <its file>``, ``a package, at <its directory>``, or ``a built-in module``."""
    if (module := sys.modules.get(name)) is not None:
        return _described(getattr(module, "__file__", None), getattr(module, "__path__", None))
    spec = importlib.util.find_spec(name)
    if spec is None:
        return None
    # The origin of a built-in or frozen module is a word ('built-in'), not a file.
    origin = spec.origin if spec.has_location else None
    if origin is not None and Path(origin).resolve() == file.resolve():
        return None
    return _described(origin, spec.submodule_search_locations)


def _described(origin: str | None, locations: Iterable[str] | None) -> str:
    """A module, from its file (``None`` if it has none) and, for a package, the
    directories its modules are found in."""
    if locations is not None:
        where = Path(origin).parent if origin is not None else next(iter(locations), None)
        return "a package" + (f", at {where}" if where is not None else "")
    if origin is not None:
        return f"a module, at {origin}"
    return "a built-in module"


def _unusable(message: str, fix: str) -> Diagnostic:
    return Diagnostic(UNUSABLE_STEP_LIBRARY_NAME, Severity.ERROR, message, fix=fix)


def _import_all(names: dict[Path, str]) -> tuple[ModuleType, ...]:
    """Import every library, in order. Raises ``StepLibraryLoadError`` if any raised."""
    modules: list[ModuleType] = []
    problems: list[Diagnostic] = []
    for file, name in names.items():
        try:
            modules.append(_import(file, name))
        # A library that calls sys.exit() is reported like any other that fails to import,
        # rather than end the run without a report (ADR-0020).
        except (Exception, SystemExit) as error:  # NOSONAR
            problems.append(_import_failed(file, error, user_traceback(error)))
    if problems:
        raise StepLibraryLoadError(problems)
    return tuple(modules)


def _import(file: Path, name: str) -> ModuleType:
    # Another library of the run may have imported this one already, from the python
    # path: it is the same module, and running it again would duplicate its steps.
    existing = sys.modules.get(name)
    if existing is not None and file.resolve() in _locations(existing):
        return existing
    spec = importlib.util.spec_from_file_location(name, file.resolve())
    if spec is None or spec.loader is None:
        raise ImportError(f"{file} cannot be imported as a Python module")
    module = importlib.util.module_from_spec(spec)
    # Registered before it runs, as an import would: a library that defines a dataclass,
    # or imports itself, looks itself up in sys.modules.
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[name]
        raise
    _LOG.debug("imported %s as the module %s", file, name)
    return module


def _import_failed(file: Path, error: BaseException, trace: TracebackException) -> Diagnostic:
    # A SyntaxError names its file and line itself; anything else is located at the
    # deepest frame of the library's code, which is where the author can act. Where comes
    # before the exception's own message, which may end a sentence.
    if isinstance(error, DeclarationError):
        return Diagnostic(
            DECLARATION_REFUSED,
            Severity.ERROR,
            # The message of a DeclarationError says what the declaration should be.
            f"{file}{_where(file, trace)} declares what the authoring API refuses: {error}",
            traceback=trace,
        )
    raised = type(error).__name__
    if not isinstance(error, SyntaxError):
        raised += _where(file, trace)
    message = str(error)
    fix = None
    if isinstance(error, ModuleNotFoundError):
        fix = (
            "Install the module in the environment jpipe-runner runs in, "
            "or pass the directory that holds it as a python path."
        )
    return Diagnostic(
        STEP_LIBRARY_IMPORT_FAILED,
        Severity.ERROR,
        f"{file} cannot be imported: {raised}" + (f": {message}" if message else ""),
        fix=fix,
        traceback=trace,
    )


def _where(file: Path, trace: TracebackException) -> str:
    """Where ``trace`` ends, in the library's code: `` at line n`` in ``file`` itself. Code
    Python generates, such as a dataclass's ``__init__`` (``<string>``), is nowhere the
    author can act, so its frames are passed over."""
    frames = [frame for frame in trace.stack if not frame.filename.startswith("<")]
    if not frames:
        return ""
    frame = frames[-1]
    if Path(frame.filename) == file.resolve():
        return f" at line {frame.lineno}"
    return f" at {frame.filename}, line {frame.lineno}"


def _forget(added: set[str], libraries: set[str], entries: list[Path]) -> None:
    """Drop from ``sys.modules`` the libraries, and the modules among ``added`` that were
    imported from a ``python_path`` entry. Other modules, such as third-party packages
    a step imported, stay cached: a C extension cannot be imported twice in a process."""
    # Without python path entries, no module was found in one: none is resolved.
    tops = {name.partition(".")[0] for name in added if entries and _from_entries(name, entries)}
    for name in added:
        if name in libraries or name.partition(".")[0] in tops:
            sys.modules.pop(name, None)


def _from_entries(name: str, entries: list[Path]) -> bool:
    """Whether the module ``name`` was found in one of ``entries``, as a top-level module
    or package of that entry."""
    top = name.partition(".")[0]
    return any(
        path.is_relative_to(entry) and path.relative_to(entry).parts[0].partition(".")[0] == top
        for path in _locations(sys.modules.get(name))
        for entry in entries
    )


def _locations(module: ModuleType | None) -> list[Path]:
    """Where ``module`` was found: its file, or for a namespace package, its directories."""
    file = getattr(module, "__file__", None)
    if isinstance(file, str):
        return [Path(file).resolve()]
    return [Path(directory).resolve() for directory in getattr(module, "__path__", ())]
