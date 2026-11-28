"""The examples of docs/authoring.md run as written, and the output it quotes is real.

Every ``python`` block of the page is executed, in order, in one namespace, so a later
example may use what an earlier one declared. A block that stops working with the API it
documents fails here. The diagnostics the page quotes are recomputed, by running the
examples' steps, or by validating the libraries of the composed scenarios it describes, and
each mistake of its table raises the message the table shows.
"""

import ast
import json
import re
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from jpipe_runner import Outcome, Pass, evidence, libraries, loader, strategy
from jpipe_runner.diagnostics import Diagnostic
from jpipe_runner.engine import Status
from jpipe_runner.outcomes import NotAnOutcomeError, as_outcome
from jpipe_runner.rules import RULES, UnreadInput
from jpipe_runner.steps import StepRegistry, step_of
from jpipe_runner.validation import ValidationContext
from tests.anchored import run
from tests.conftest import REPO_ROOT

PAGE = (REPO_ROOT / "docs" / "authoring.md").read_text(encoding="utf-8")
BLOCKS = re.findall(r"^```python\n(.*?)^```", PAGE, re.MULTILINE | re.DOTALL)

# The module name the page shows for its examples' steps.
MODULE = "steps"

SCENARIOS = REPO_ROOT / "tests" / "e2e" / "scenarios"


def _examples() -> dict[str, Any]:
    namespace: dict[str, Any] = {"__name__": MODULE}
    for block in BLOCKS:
        exec(compile(block, "docs/authoring.md", "exec"), namespace)
    return namespace


def test_the_page_has_examples() -> None:
    assert len(BLOCKS) >= 5


def test_every_example_runs() -> None:
    assert _examples()


def test_the_page_quotes_what_a_pass_without_a_declared_value_reports(tmp_path: Path) -> None:
    examples = _examples()
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "junit.xml").write_text(
        '<testsuite tests="3" failures="0"/>', encoding="utf-8"
    )
    model = {
        "name": "release",
        "type": "justification",
        "elements": [
            {"id": "release:c", "type": "conclusion", "label": "Ready"},
            {"id": "release:s", "type": "strategy", "label": "Every test passed"},
            {"id": "release:e1", "type": "evidence", "label": "The test suite ran"},
        ],
        "relations": [
            {"source": "release:s", "target": "release:c"},
            {"source": "release:e1", "target": "release:s"},
        ],
    }
    functions = (examples["the_test_suite_ran"], examples["every_test_passed"])
    registry = StepRegistry(step for step in map(step_of, functions) if step is not None)

    result = run(loader.loads(json.dumps(model)), registry, root=tmp_path)

    assert result.result("release:s").status is Status.SKIP
    (diagnostic,) = result.diagnostics
    assert _quoted(diagnostic) in PAGE


def test_the_page_quotes_what_a_step_that_never_reads_an_input_reports() -> None:
    model = loader.loads(
        json.dumps(
            {
                "name": "release",
                "type": "justification",
                "elements": [{"id": "release:s", "type": "strategy", "label": "Gates pass"}],
                "relations": [],
            }
        )
    )
    step = step_of(_examples()["the_gates_pass"])
    assert step is not None
    registry = StepRegistry([step])

    (diagnostic,) = UnreadInput().check(ValidationContext.of(model, registry))

    assert _quoted(diagnostic) in PAGE


def _quoted(diagnostic: Diagnostic) -> str:
    """A diagnostic as the page quotes it: itself, then its fix."""
    return f"```\n{diagnostic}\n  fix: {diagnostic.fix}\n```"


def _library(path: Path, edit: Callable[[str], str] = str) -> types.ModuleType:
    """The library at ``path``, after ``edit``, as a module named after its file."""
    module = types.ModuleType(path.stem)
    exec(compile(edit(path.read_text(encoding="utf-8")), str(path), "exec"), module.__dict__)
    return module


def _validated(scenario: str, *modules: types.ModuleType) -> tuple[Diagnostic, ...]:
    justification = loader.load(SCENARIOS / scenario / "justification.json")
    registry = StepRegistry.from_modules(modules)
    return RULES.run(ValidationContext.of(justification, registry)).diagnostics


def test_the_page_quotes_two_libraries_with_one_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    for model in ("tested", "documented"):
        (tmp_path / model).mkdir()
        (tmp_path / model / "steps.py").write_text("", encoding="utf-8")
    with (
        pytest.raises(libraries.StepLibraryLoadError) as error,
        libraries.imported(["tested/steps.py", "documented/steps.py"]),
    ):
        pass
    (diagnostic,) = error.value.diagnostics
    assert _quoted(diagnostic) in PAGE


def test_the_page_quotes_an_assembled_model_without_its_strategy() -> None:
    assembled = SCENARIOS / "assembled"
    sources = (assembled / "tested_steps.py", assembled / "documented_steps.py")
    (diagnostic,) = _validated("assembled", *map(_library, sources))
    assert diagnostic.code == "V04E"
    assert _quoted(diagnostic) in PAGE


def test_the_page_quotes_the_step_of_the_assembled_strategy() -> None:
    source = (SCENARIOS / "assembled" / "readiness_steps.py").read_text(encoding="utf-8")
    (function,) = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)]
    first = min(decorator.lineno for decorator in function.decorator_list)
    assert "\n".join(source.splitlines()[first - 1 : function.end_lineno]) in PAGE


def test_the_page_quotes_a_consumption_two_supporters_could_provide() -> None:
    ambiguous = SCENARIOS / "ambiguous_consumption"
    names = ("tested_steps.py", "documented_steps.py", "readiness_steps.py")
    (diagnostic,) = _validated("ambiguous_consumption", *(_library(ambiguous / n) for n in names))
    assert diagnostic.code == "V13E"
    assert _quoted(diagnostic) in PAGE


def test_the_page_quotes_the_step_that_names_where_each_value_comes_from() -> None:
    source = (SCENARIOS / "shared_names" / "readiness_steps.py").read_text(encoding="utf-8")
    start = source.index("from jpipe_runner import")
    assert source[start:] in PAGE


def _gated(name: str, docs: str) -> str:
    """A model whose strategy ``gate`` judges two evidence, ``unit`` and ``docs``."""
    elements = [
        {"id": f"{name}:unit", "type": "evidence", "label": "The unit tests are covered"},
        {"id": f"{name}:{docs}", "type": "evidence", "label": "The documentation is covered"},
        {"id": f"{name}:gate", "type": "strategy", "label": "Both coverages clear the bar"},
        {"id": f"{name}:c", "type": "conclusion", "label": "Ready"},
    ]
    relations = [
        {"source": f"{name}:unit", "target": f"{name}:gate"},
        {"source": f"{name}:{docs}", "target": f"{name}:gate"},
        {"source": f"{name}:gate", "target": f"{name}:c"},
    ]
    return json.dumps(
        {"name": name, "type": "justification", "elements": elements, "relations": relations}
    )


@evidence("release:unit", "service:unit", observes={"report": "unit.txt"}, produces=["coverage"])
def _unit_coverage(report: Path) -> Outcome:
    return Pass(coverage=float(report.read_text(encoding="utf-8")))


@evidence(
    "release:docs", "service:api_docs", observes={"report": "docs.txt"}, produces=["coverage"]
)
def _docs_coverage(report: Path) -> Outcome:
    return Pass(coverage=float(report.read_text(encoding="utf-8")))


@pytest.mark.parametrize(("name", "docs"), [("release", "docs"), ("service", "api_docs")])
def test_the_step_that_serves_several_models_is_valid_in_each(name: str, docs: str) -> None:
    functions = (_unit_coverage, _docs_coverage, _examples()["both_coverages_clear_the_bar"])
    steps = [step for function in functions if (step := step_of(function)) is not None]
    assert len(steps) == len(functions)
    registry = StepRegistry(steps)

    report = RULES.run(ValidationContext.of(loader.loads(_gated(name, docs)), registry))

    assert report.errors == ()


def _without_the_hooks_step(source: str) -> str:
    start = source.index('@evidence("draft:tests"')
    return source[:start] + source[source.index('@evidence("draft:changelog"') :]


def test_the_page_quotes_a_refined_model_without_the_hooks_step() -> None:
    composed = SCENARIOS / "composed"
    draft = _library(composed / "draft_steps.py", _without_the_hooks_step)
    (diagnostic,) = _validated("composed", draft, _library(composed / "tested_steps.py"))
    assert diagnostic.code == "V11E"
    assert _quoted(diagnostic) in PAGE


def test_the_page_quotes_a_strategy_ignoring_what_a_merged_element_produces() -> None:
    unified = SCENARIOS / "unified"
    names = ("checked_steps.py", "argued_steps.py", "release_steps.py")
    found = _validated("unified", *(_library(unified / name) for name in names))
    (diagnostic,) = [d for d in found if d.code == "V15W"]
    assert _quoted(diagnostic) in PAGE


def test_the_page_quotes_what_a_step_returning_a_boolean_reports() -> None:
    with pytest.raises(NotAnOutcomeError) as error:
        as_outcome(True, "release:e1")

    assert _quoted(error.value.diagnostic) in PAGE


# --- Mistakes caught when the library is imported -------------------------------------------

MISTAKES = PAGE[
    PAGE.index("### Mistakes caught when the library is imported") : PAGE.index(
        "## Observing artifacts"
    )
]
_ROW = re.compile(r"^\| (?P<mistake>[^|]+?) \| `(?P<message>.+)` \|$", re.MULTILINE)


# Each row of the page's table, and a declaration that makes that mistake.
MISTAKE_CASES = {
    "no id": "evidence()",
    "`@evidence` without parentheses": "@evidence\ndef e(): ...",
    "a string instead of a list": 'evidence("x", produces="tests_pass")',
    "a name that is not an identifier": 'evidence("x", produces=["tests-pass"])',
    "a parameter that is not consumed": (
        '@strategy("s", consumes=["tests_pass"])\ndef gates(tests_pass, changelog_ok): ...'
    ),
    "an observed artifact that is not a parameter": (
        '@evidence("e", observes={"changelog": "CHANGELOG.md"})\n'
        "def the_changelog_is_up_to_date(): ..."
    ),
    "a list instead of a mapping": 'evidence("x", observes=["CHANGELOG.md"])',
    "an absolute path": 'evidence("x", observes={"a": "/home/me/CHANGELOG.md"})',
    "a directory": 'evidence("x", observes={"a": "src/"})',
    "`**` inside a name": 'evidence("x", observes={"a": "build/**.xml"})',
    "`..` after a wildcard": 'evidence("x", observes={"a": "build/*/../x.xml"})',
    "two step decorators on one function": (
        '@strategy("release:s")\n'
        '@evidence("release:e1", observes={"log": "log.txt"})\n'
        "def f(log): ..."
    ),
}


def test_the_table_has_a_row_per_mistake() -> None:
    assert {row["mistake"] for row in _ROW.finditer(MISTAKES)} == set(MISTAKE_CASES)


@pytest.mark.parametrize(
    ("mistake", "message"),
    [(row["mistake"], row["message"]) for row in _ROW.finditer(MISTAKES)],
    ids=lambda value: value[:40],
)
def test_each_mistake_raises_the_message_the_table_shows(mistake: str, message: str) -> None:
    with pytest.raises(TypeError) as error:
        exec(MISTAKE_CASES[mistake], {"evidence": evidence, "strategy": strategy})

    assert str(error.value).startswith(message.removesuffix(" …"))
