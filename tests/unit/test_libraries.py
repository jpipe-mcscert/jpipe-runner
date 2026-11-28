"""Importing step libraries: module names, sys.path, sys.modules, and I02E/I01E (#120)."""

import json
import sys
from pathlib import Path

import pytest

from jpipe_runner.diagnostics import DeclarationError, Severity
from jpipe_runner.libraries import (
    DECLARATION_REFUSED,
    STEP_LIBRARY_IMPORT_FAILED,
    UNUSABLE_STEP_LIBRARY_NAME,
    StepLibraryLoadError,
    imported,
    module_names,
)
from jpipe_runner.steps import StepRegistry, step_of

STEP = """\
from pathlib import Path
from jpipe_runner import Pass, evidence

@evidence("m:e", observes={"log": "log.txt"}, produces=["ok"])
def checked(log: Path):
    return Pass(ok=True)
"""


def _write(directory: Path, name: str, source: str) -> Path:
    file = directory / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(source, encoding="utf-8")
    return file


def _codes(error: pytest.ExceptionInfo[StepLibraryLoadError]) -> list[str]:
    return [diagnostic.code for diagnostic in error.value.diagnostics]


def test_a_library_is_a_module_named_after_its_file_while_the_run_lasts(tmp_path: Path) -> None:
    library = _write(tmp_path, "release_steps.py", STEP)

    with imported([library]) as modules:
        assert [module.__name__ for module in modules] == ["release_steps"]
        assert sys.modules["release_steps"] is modules[0]
        registry = StepRegistry.from_modules(modules)
        assert registry.steps[0].name == "release_steps.checked"

    assert "release_steps" not in sys.modules


def test_libraries_are_imported_in_order_and_once(tmp_path: Path) -> None:
    b = _write(tmp_path, "b.py", "")
    a = _write(tmp_path, "a.py", "")

    with imported([b, a, b]) as modules:
        assert [module.__name__ for module in modules] == ["b", "a"]


def test_a_library_can_define_a_dataclass(tmp_path: Path) -> None:
    source = "from dataclasses import dataclass\n\n@dataclass\nclass Point:\n    x: int\n"
    library = _write(tmp_path, "shapes.py", source)

    with imported([library]) as (module,):
        assert module.Point(1).x == 1


def test_the_python_path_comes_first_while_the_run_lasts(tmp_path: Path) -> None:
    library = _write(tmp_path, "lib/steps.py", "")
    helpers = tmp_path / "helpers"
    helpers.mkdir()
    saved = sys.path
    before = list(sys.path)

    with imported([library], python_path=[helpers]):
        assert sys.path[0] == str(helpers.resolve())

    assert sys.path is saved
    assert sys.path == before


def test_sys_path_is_restored_exactly_after_an_exception_and_a_step_that_changed_it(
    tmp_path: Path,
) -> None:
    library = _write(tmp_path, "steps.py", "")
    before = list(sys.path)

    with pytest.raises(RuntimeError):
        _run_a_step_that_changes_sys_path_and_fails(library, tmp_path)

    assert sys.path == before


def _run_a_step_that_changes_sys_path_and_fails(library: Path, python_path: Path) -> None:
    with imported([library], python_path=[python_path]):
        sys.path.append("/somewhere/a/step/added")
        sys.path.remove(str(python_path.resolve()))
        raise RuntimeError("a step failed")


def test_helpers_imported_from_the_python_path_are_forgotten_after_the_run(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "root_helper.py", "NUMBER = 1\n")
    _write(tmp_path, "pkg/sub.py", "NUMBER = 2\n")
    _write(tmp_path, "late_helper.py", "NUMBER = 3\n")
    source = "from root_helper import NUMBER\nfrom pkg.sub import NUMBER as OTHER\n"
    library = _write(tmp_path, "pkg/math_steps.py", source)

    with imported([library], python_path=[tmp_path]):
        import late_helper  # type: ignore[import-not-found]  # noqa: F401

        assert {"root_helper", "pkg", "pkg.sub", "late_helper"} <= sys.modules.keys()

    assert not {"root_helper", "pkg", "pkg.sub", "late_helper", "math_steps"} & set(sys.modules)


def test_modules_imported_from_elsewhere_stay_cached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = tmp_path / "site"
    _write(site, "installed_package.py", "")
    monkeypatch.syspath_prepend(str(site))
    library = _write(tmp_path / "lib", "steps.py", "import installed_package\n")

    with imported([library], python_path=[tmp_path / "lib"]):
        pass

    assert "installed_package" in sys.modules
    monkeypatch.delitem(sys.modules, "installed_package")


def test_libraries_with_one_file_name_are_named_after_their_directories(tmp_path: Path) -> None:
    source = (
        "from jpipe_runner import Pass, evidence\n"
        "@evidence('m:e', observes={'log': 'x.log'}, produces=['x'])\n"
        "def checked(log):\n    return Pass(x=1)\n"
    )
    files = [
        _write(tmp_path, "tested/steps.py", source),
        _write(tmp_path, "documented/steps.py", source),
        _write(tmp_path, "release.py", ""),
    ]

    with imported(files) as modules:
        assert [module.__name__ for module in modules] == [
            "tested_steps",
            "documented_steps",
            "release",
        ]
        assert "steps" not in sys.modules
        assert step_of(modules[0].checked).name == "tested_steps.checked"  # type: ignore[union-attr]

    assert not {"tested_steps", "documented_steps", "release"} & set(sys.modules)


@pytest.mark.parametrize(
    ("paths", "names"),
    [
        pytest.param(["a/steps.py", "b/steps.py"], ["a_steps", "b_steps"], id="one directory"),
        pytest.param(
            ["a/x/steps.py", "b/x/steps.py", "c/steps.py"],
            ["a_x_steps", "b_x_steps", "c_steps"],
            id="as few directories as tell each apart",
        ),
        pytest.param(["a/steps.py", "b/other.py"], ["steps", "other"], id="no clash"),
    ],
)
def test_a_module_is_named_after_the_fewest_directories_that_tell_it_apart(
    tmp_path: Path, paths: list[str], names: list[str]
) -> None:
    files = [tmp_path / path for path in paths]
    assert list(module_names(files).values()) == names


@pytest.mark.parametrize("order", [1, -1], ids=["imported first", "imported later"])
def test_a_library_told_apart_is_imported_by_its_name_once_whatever_the_order(
    tmp_path: Path, order: int
) -> None:
    files = [
        _write(tmp_path, "tested/steps.py", "from documented_steps import VALUE\n"),
        _write(tmp_path, "documented/steps.py", "VALUE = object()\n"),
    ][::order]

    with imported(files) as modules:
        tested, documented = sorted(modules, key=lambda module: module.__name__)[::-1]
        assert (tested.__name__, documented.__name__) == ("tested_steps", "documented_steps")
        assert tested.VALUE is documented.VALUE

    assert not {"tested_steps", "documented_steps"} & set(sys.modules)
    assert not any(type(finder).__name__ == "_TheirNames" for finder in sys.meta_path)


def test_a_library_importing_a_name_that_clashes_is_i02e(tmp_path: Path) -> None:
    files = [
        _write(tmp_path, "tested/steps.py", "import steps\n"),
        _write(tmp_path, "documented/steps.py", ""),
    ]

    with pytest.raises(StepLibraryLoadError) as error, imported(files):
        pass

    assert _codes(error) == [STEP_LIBRARY_IMPORT_FAILED]
    assert "No module named 'steps'" in error.value.diagnostics[0].message


def test_a_module_on_the_python_path_with_a_clashing_name_is_another_module(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "helpers/steps.py", "")
    files = [_write(tmp_path, "a/steps.py", ""), _write(tmp_path, "b/steps.py", "")]

    with imported(files, python_path=[tmp_path / "helpers"]) as modules:
        assert [module.__name__ for module in modules] == ["a_steps", "b_steps"]


def test_a_library_told_apart_but_on_the_python_path_under_its_file_name_is_i01e(
    tmp_path: Path,
) -> None:
    files = [_write(tmp_path, "tested/steps.py", ""), _write(tmp_path, "documented/steps.py", "")]

    with (
        pytest.raises(StepLibraryLoadError) as error,
        imported(files, python_path=[tmp_path / "tested"]),
    ):
        pass

    assert _codes(error) == [UNUSABLE_STEP_LIBRARY_NAME]
    assert "it is also found as 'steps'" in error.value.diagnostics[0].message


def test_a_library_given_twice_by_two_paths_is_imported_once(tmp_path: Path) -> None:
    library = _write(tmp_path, "a/steps.py", "")

    with imported([library, tmp_path / "a" / ".." / "a" / "steps.py"]) as modules:
        assert [module.__name__ for module in modules] == ["steps"]


def test_a_symbolic_link_is_named_after_its_own_directory(tmp_path: Path) -> None:
    vendor = [_write(tmp_path, "vendor/a/steps.py", ""), _write(tmp_path, "vendor/b/steps.py", "")]
    links = [tmp_path / "tested" / "steps.py", tmp_path / "documented" / "steps.py"]
    for link, target in zip(links, vendor, strict=True):
        link.parent.mkdir()
        try:
            link.symlink_to(target)
        except OSError:  # pragma: no cover - a file system without symbolic links
            pytest.skip("symbolic links are not supported here")

    assert list(module_names(links).values()) == ["tested_steps", "documented_steps"]


def test_directories_are_counted_from_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "my-checkout"
    project.mkdir()
    monkeypatch.chdir(project)

    names = module_names([Path("steps.py"), Path("sub/steps.py")])

    assert list(names.values()) == ["steps", "sub_steps"]


def test_a_library_told_apart_whose_name_a_python_path_module_has_is_i01e(
    tmp_path: Path,
) -> None:
    _write(tmp_path, "pp/tested_steps.py", "REAL = True\n")
    files = [_write(tmp_path, "tested/steps.py", ""), _write(tmp_path, "documented/steps.py", "")]

    with (
        pytest.raises(StepLibraryLoadError) as error,
        imported(files, python_path=[tmp_path / "pp"]),
    ):
        pass

    assert _codes(error) == [UNUSABLE_STEP_LIBRARY_NAME]
    assert "'tested_steps' is already the name of a module" in error.value.diagnostics[0].message
    assert not any(type(finder).__name__ == "_TheirNames" for finder in sys.meta_path)


def test_a_missing_library_is_a_file_not_found_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError), imported([tmp_path / "missing.py"]):
        pass


def test_a_python_path_that_is_not_a_directory_is_refused(tmp_path: Path) -> None:
    library = _write(tmp_path, "steps.py", "")

    with pytest.raises(NotADirectoryError), imported([library], python_path=[library]):
        pass


@pytest.mark.parametrize(
    ("names", "sources"),
    [
        pytest.param(["json.py"], [""], id="an imported module's name"),
        pytest.param(["my-a/steps.py", "b/steps.py"], ["", ""], id="a directory not a name"),
        pytest.param(["my-steps.py"], [""], id="not an identifier"),
    ],
)
def test_a_library_that_cannot_have_its_file_name_is_i01e_and_nothing_is_imported(
    tmp_path: Path, names: list[str], sources: list[str]
) -> None:
    marker = tmp_path / "imported"
    libraries = [
        _write(tmp_path, name, f"open({str(marker)!r}, 'w').close()\n{source}")
        for name, source in zip(names, sources, strict=True)
    ]

    with pytest.raises(StepLibraryLoadError) as error, imported(libraries):
        pass

    assert _codes(error) == [UNUSABLE_STEP_LIBRARY_NAME]
    assert error.value.diagnostics[0].severity is Severity.ERROR
    assert not marker.exists()


def test_a_name_found_on_the_python_path_is_i01e(tmp_path: Path) -> None:
    _write(tmp_path, "helpers/steps.py", "")
    library = _write(tmp_path, "lib/steps.py", "")

    with (
        pytest.raises(StepLibraryLoadError) as error,
        imported([library], python_path=[tmp_path / "helpers"]),
    ):
        pass

    assert _codes(error) == [UNUSABLE_STEP_LIBRARY_NAME]
    assert error.value.diagnostics[0].message == (
        f"{library}: 'steps' is already the name of a module, at "
        f"{(tmp_path / 'helpers/steps.py').resolve()}"
    )


def test_a_package_found_on_the_python_path_is_i01e_at_its_directory(tmp_path: Path) -> None:
    _write(tmp_path, "helpers/steps/__init__.py", "")
    namespace = tmp_path / "helpers/tools"
    namespace.mkdir()
    libraries = [_write(tmp_path, "lib/steps.py", ""), _write(tmp_path, "lib/tools.py", "")]

    with (
        pytest.raises(StepLibraryLoadError) as error,
        imported(libraries, python_path=[tmp_path / "helpers"]),
    ):
        pass

    assert [d.message for d in error.value.diagnostics] == [
        f"{libraries[0]}: 'steps' is already the name of a package, at "
        f"{(tmp_path / 'helpers/steps').resolve()}",
        f"{libraries[1]}: 'tools' is already the name of a package, at {namespace.resolve()}",
    ]


@pytest.mark.parametrize(
    ("name", "described"),
    [
        pytest.param("sys", "a built-in module", id="built-in, imported"),
        pytest.param("json", f"a package, at {Path(json.__file__).parent}", id="imported package"),
    ],
)
def test_a_name_python_already_has_is_i01e_and_says_what_has_it(
    tmp_path: Path, name: str, described: str
) -> None:
    library = _write(tmp_path, f"{name}.py", "")

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    assert error.value.diagnostics[0].message == (
        f"{library}: {name!r} is already the name of {described}"
    )


def test_a_built_in_module_not_imported_yet_is_i01e(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Found by its spec, whose origin is the word 'built-in', not a file.
    monkeypatch.delitem(sys.modules, "_imp")
    library = _write(tmp_path, "_imp.py", "")

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    assert error.value.diagnostics[0].message == (
        f"{library}: '_imp' is already the name of a built-in module"
    )


def test_the_library_itself_on_the_python_path_is_no_conflict(tmp_path: Path) -> None:
    library = _write(tmp_path, "steps.py", "")

    with imported([library], python_path=[tmp_path]) as (module,):
        assert module.__name__ == "steps"


@pytest.mark.parametrize(
    ("source", "exception"),
    [
        pytest.param("import no_such_module_anywhere\n", "ModuleNotFoundError", id="import"),
        pytest.param("def broken(:\n", "SyntaxError", id="syntax"),
        pytest.param("x = undefined_name\n", "NameError", id="name"),
        pytest.param("import sys\nsys.exit(2)\n", "SystemExit", id="exit"),
        pytest.param("raise TypeError('mine')\n", "TypeError", id="a TypeError of its own"),
    ],
)
def test_a_library_that_raises_on_import_is_i02e_at_its_line(
    tmp_path: Path, source: str, exception: str
) -> None:
    library = _write(tmp_path, "failing_steps.py", source)

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    (diagnostic,) = error.value.diagnostics
    assert (diagnostic.code, diagnostic.severity) == (STEP_LIBRARY_IMPORT_FAILED, Severity.ERROR)
    assert exception in diagnostic.message
    assert str(library) in diagnostic.message
    assert "failing_steps" not in sys.modules


def test_the_traceback_of_a_failed_import_starts_in_the_library(tmp_path: Path) -> None:
    source = "from jpipe_runner import evidence\n\n@evidence()\ndef f():\n    pass\n"
    library = _write(tmp_path, "declared.py", source)

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    (diagnostic,) = error.value.diagnostics
    trace = diagnostic.traceback
    assert trace is not None
    assert [frame.filename for frame in trace.stack] == [str(library.resolve())]
    assert "DeclarationError:" in "".join(trace.format_exception_only())


_IMPORTS = "from jpipe_runner import File, Produced, evidence, strategy\n\n"


@pytest.mark.parametrize(
    ("declaration", "line"),
    [
        pytest.param("@evidence()\ndef f():\n    pass\n", 3, id="no id"),
        pytest.param(
            '@evidence("e", observes={"log": "a.log"})\ndef f():\n    pass\n',
            3,
            id="an observed artifact without a parameter",
        ),
        pytest.param(
            '@evidence("e", observes={"log": File("")})\ndef f(log):\n    pass\n',
            3,
            id="an observable given no path",
        ),
        pytest.param(
            'x = 1\n@strategy("s", consumes="ok")\ndef f(ok):\n    pass\n',
            4,
            id="consumes given as a string",
        ),
        pytest.param(
            '@strategy("s", consumes={"ok": Produced("ok", by="")})\ndef f(ok):\n    pass\n',
            3,
            id="a producer named by an empty id",
        ),
    ],
)
def test_a_declaration_the_authoring_api_refuses_is_i03e_at_its_line(
    tmp_path: Path, declaration: str, line: int
) -> None:
    library = _write(tmp_path, "declared.py", _IMPORTS + declaration)

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    (diagnostic,) = error.value.diagnostics
    assert (diagnostic.code, diagnostic.severity) == (DECLARATION_REFUSED, Severity.ERROR)
    assert diagnostic.message.startswith(f"{library} at line {line} declares what")
    assert diagnostic.traceback is not None


def test_a_refused_declaration_is_still_a_type_error() -> None:
    assert issubclass(DeclarationError, TypeError)


def test_a_refused_declaration_and_a_crash_are_told_apart(tmp_path: Path) -> None:
    refused = _write(tmp_path, "refused.py", _IMPORTS + "@evidence()\ndef f():\n    pass\n")
    crashed = _write(tmp_path, "crashed.py", "1 / 0\n")

    with pytest.raises(StepLibraryLoadError) as error, imported([refused, crashed]):
        pass

    assert _codes(error) == [DECLARATION_REFUSED, STEP_LIBRARY_IMPORT_FAILED]


def test_every_library_is_tried_and_every_failure_reported(tmp_path: Path) -> None:
    first = _write(tmp_path, "first.py", "import no_such_module_anywhere\n")
    fine = _write(tmp_path, "fine.py", "")
    second = _write(tmp_path, "second.py", "1 / 0\n")

    with pytest.raises(StepLibraryLoadError) as error, imported([first, fine, second]):
        pass

    assert _codes(error) == [STEP_LIBRARY_IMPORT_FAILED, STEP_LIBRARY_IMPORT_FAILED]
    assert error.value.diagnostics[0].fix is not None
    assert all(d.traceback is not None for d in error.value.diagnostics)
    assert "fine" not in sys.modules


def test_an_interrupt_is_not_a_failed_import(tmp_path: Path) -> None:
    library = _write(tmp_path, "interrupted.py", "raise KeyboardInterrupt\n")

    with pytest.raises(KeyboardInterrupt), imported([library]):
        pass


def test_a_failure_in_a_helper_is_located_in_the_helper(tmp_path: Path) -> None:
    helper = _write(tmp_path, "helpers/broken_helper.py", "VALUE = 1 / 0\n")
    library = _write(tmp_path, "uses_helper.py", "import broken_helper\n")

    with (
        pytest.raises(StepLibraryLoadError) as error,
        imported([library], python_path=[tmp_path / "helpers"]),
    ):
        pass

    assert error.value.diagnostics[0].message.endswith(
        f"ZeroDivisionError at {helper.resolve()}, line 1: division by zero"
    )


def test_where_an_import_failed_comes_before_the_exception_s_own_sentence(
    tmp_path: Path,
) -> None:
    library = _write(tmp_path, "worded.py", "X = 1; raise ValueError('a whole sentence.')\n")

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    assert error.value.diagnostics[0].message == (
        f"{library} cannot be imported: ValueError at line 1: a whole sentence."
    )


def test_an_import_failure_without_a_message_ends_where_it_was_raised(tmp_path: Path) -> None:
    library = _write(tmp_path, "silent.py", "raise RuntimeError\n")

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    assert error.value.diagnostics[0].message == (
        f"{library} cannot be imported: RuntimeError at line 1"
    )


def test_a_file_that_is_not_python_source_is_i02e(tmp_path: Path) -> None:
    library = _write(tmp_path, "steps.txt", "")

    with pytest.raises(StepLibraryLoadError) as error, imported([library]):
        pass

    assert _codes(error) == [STEP_LIBRARY_IMPORT_FAILED]


def test_a_library_another_one_imported_first_is_not_run_twice(tmp_path: Path) -> None:
    runs = tmp_path / "runs.txt"
    record = f"with open({str(runs)!r}, 'a') as log:\n    log.write('once\\n')\n"
    first = _write(tmp_path, "first_steps.py", "from second_steps import checked\n")
    second = _write(tmp_path, "second_steps.py", record + STEP)

    with imported([first, second], python_path=[tmp_path]) as modules:
        assert modules[1] is sys.modules["second_steps"]
        assert len(StepRegistry.from_modules(modules)) == 1

    assert runs.read_text(encoding="utf-8") == "once\n"
    assert "second_steps" not in sys.modules


def test_a_namespace_package_from_the_python_path_is_forgotten(tmp_path: Path) -> None:
    (tmp_path / "helpers" / "namespace_only").mkdir(parents=True)
    library = _write(tmp_path, "steps.py", "import namespace_only\n")

    with imported([library], python_path=[tmp_path / "helpers"]):
        assert "namespace_only" in sys.modules

    assert "namespace_only" not in sys.modules
