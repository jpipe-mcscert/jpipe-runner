"""``docs/rules.md``, generated from the rules (#128, ADR-0010, ADR-0040).

The page is the reference of every diagnostic code. Validation rules are rendered from
their classes: code, name, severity and summary in the table, then each docstring. The
codes reported outside validation, when a model or a library is loaded or a step runs,
are listed below from the constants that define them, then the retired codes, from
``rules.RETIRED``, and the codes of the earlier scheme, ``JPnnn``, with what replaced each.
``poetry run pytest --update-goldens`` rewrites the page; ``tests/unit/test_rules_doc.py``
fails when it is out of date.
"""

import inspect
from pathlib import Path

from jpipe_runner import (
    artifacts,
    binding,
    dataflow,
    engine,
    libraries,
    loader,
    model,
    outcomes,
)
from jpipe_runner.diagnostics import Severity
from jpipe_runner.rules import RETIRED
from jpipe_runner.validation import Rule, RuleSet
from tests.conftest import REPO_ROOT

PAGE = REPO_ROOT / "docs" / "rules.md"
UPDATE_HINT = "poetry run pytest --update-goldens"

PHASES = ("L", "I", "V", "R")
"""The phases, in the order a run goes through them."""

# The codes reported outside validation: (code, name, severity, when, summary).
_LOADING, _IMPORTING, _RUNNING = (
    "loading the model",
    "importing the step libraries",
    "running a step",
)
OTHER_CODES = (
    (
        loader.SCHEMA_CONFORMANCE,
        "SchemaConformance",
        Severity.ERROR,
        _LOADING,
        "The file is not UTF-8 JSON in the compiler's format.",
    ),
    (
        model.DUPLICATE_ID,
        "UniqueElementId",
        Severity.ERROR,
        _LOADING,
        "An id or alias designates several elements.",
    ),
    (
        model.DANGLING_RELATION,
        "RelationEndpointsExist",
        Severity.ERROR,
        _LOADING,
        "A relation names an element that does not exist.",
    ),
    (
        model.CYCLE,
        "Acyclic",
        Severity.ERROR,
        _LOADING,
        "The relations form a cycle: an element supports itself, directly or not.",
    ),
    (
        model.DANGLING_TEMPLATE_CHAIN,
        "DanglingTemplateChain",
        Severity.WARNING,
        _LOADING,
        "The template chain the compiler wrote names an element that does not exist: the "
        "model is loaded, and its diagram drawn without its templates. Compiling it again "
        "fixes it.",
    ),
    (
        loader.NOT_RUNNABLE,
        "NotRunnable",
        Severity.ERROR,
        _LOADING,
        "The file is a template, or has an abstract support: run a justification that "
        "implements the template instead.",
    ),
    (
        libraries.UNUSABLE_STEP_LIBRARY_NAME,
        "UnusableStepLibraryName",
        Severity.ERROR,
        _IMPORTING,
        "A step library's module cannot have the name of its file (and of its directory, "
        "when step libraries have the same file name): another step library or a module has "
        "it, or it is not a Python identifier.",
    ),
    (
        libraries.STEP_LIBRARY_IMPORT_FAILED,
        "StepLibraryImportFailed",
        Severity.ERROR,
        _IMPORTING,
        "A step library raised an exception when it was imported.",
    ),
    (
        libraries.DECLARATION_REFUSED,
        "DeclarationRefused",
        Severity.ERROR,
        _IMPORTING,
        "A step library declares what the authoring API refuses: a decorator without an "
        "id, a parameter that is neither consumed nor observed, an observable given a bad "
        "path. The step library's import stops at the first.",
    ),
    (
        artifacts.UNREACHABLE_ARTIFACT,
        "UnreachableArtifact",
        Severity.ERROR,
        _RUNNING,
        "An artifact an evidence observes is missing, unreadable or not a regular file, a "
        "glob matches no file, or a variable is not set: the step is not called.",
    ),
    (
        engine.STEP_RAISED,
        "StepRaised",
        Severity.ERROR,
        _RUNNING,
        "A step raised an exception. The traceback is kept.",
    ),
    (
        outcomes.NOT_AN_OUTCOME,
        "NotAnOutcome",
        Severity.ERROR,
        _RUNNING,
        "A step returned something other than `Pass`, `Fail` or `Skip`.",
    ),
    (
        engine.DECLARED_VALUE_MISSING,
        "DeclaredValueMissing",
        Severity.ERROR,
        _RUNNING,
        "A step returned `Pass` without a value it declares it produces: nothing it "
        "returned is kept.",
    ),
    (
        engine.UNDECLARED_VALUE,
        "UndeclaredValue",
        Severity.WARNING,
        _RUNNING,
        "A step returned `Pass` with a value it does not declare: the value is dropped, "
        "and the step keeps its status.",
    ),
    (
        artifacts.BROKEN_OBSERVABLE,
        "BrokenObservable",
        Severity.ERROR,
        _RUNNING,
        "An observable of the step library raised, or answered something other than a "
        "`Sighting`: the step is not called.",
    ),
)

FORMER_CODES = (
    ("JP001", (loader.SCHEMA_CONFORMANCE, loader.NOT_RUNNABLE)),
    ("JP002", (model.DUPLICATE_ID,)),
    ("JP003", (model.DANGLING_RELATION,)),
    ("JP004", (model.CYCLE,)),
    ("JP005", ("V04E",)),
    ("JP006", (binding.AMBIGUOUS_BINDING, dataflow.AMBIGUOUS_SOURCE)),
    ("JP007", (binding.CONFLICTING_BINDING, binding.DIVERGENT_IDS)),
    ("JP008", ("V06W",)),
    ("JP009", ("V11E",)),
    ("JP010", ()),
    ("JP011", ("V14W",)),
    ("JP012", ("V10E",)),
    ("JP013", ("V15W",)),
    ("JP014", ("V12E",)),
    ("JP015", (dataflow.UNKNOWN_SOURCE,)),
    ("JP016", ("V05E",)),
    ("JP017", (outcomes.NOT_AN_OUTCOME,)),
    ("JP018", ("V07E",)),
    ("JP019", (artifacts.UNREACHABLE_ARTIFACT, artifacts.BROKEN_OBSERVABLE)),
    ("JP020", (libraries.STEP_LIBRARY_IMPORT_FAILED, libraries.DECLARATION_REFUSED)),
    ("JP021", (libraries.UNUSABLE_STEP_LIBRARY_NAME,)),
    ("JP022", (engine.STEP_RAISED,)),
    ("JP023", (engine.DECLARED_VALUE_MISSING,)),
    ("JP024", (engine.UNDECLARED_VALUE,)),
    ("JP025", ("V13E",)),
    ("JP026", (model.DANGLING_TEMPLATE_CHAIN,)),
    ("JP027", ("V16W",)),
)
"""Each code of the scheme before 4.6.0, ``JPnnn``, and the codes that replaced it: two when
it covered two problems, none when it was retired (ADR-0040)."""

_NOTES = {
    "JP001": "a template is `L06E`",
    "JP006": "a `by` that designates several elements is `V09E`",
    "JP007": "a step whose ids designate several elements is `V03E`",
    "JP015": "only a `by` that designates no element: a step's own id that designates none "
    "is no longer reported, the step is left out "
    "([ADR-0041](adr/0041-a-step-library-may-implement-more-than-the-model.md))",
    "JP019": "a broken observable is `R06E`",
    "JP020": "a declaration the authoring API refuses is `I03E`",
    "JP026": "reported when the model is loaded",
}

_RETIRED_BEFORE = {
    "JP010": "`DuplicateProducer`, retired in 4.1.0: a consumed variable resolves among its "
    "consumer's supporters ([ADR-0031](adr/0031-variables-resolve-among-supporters.md)), "
    "and two producers one consumer can see are reported by `V13E`."
}

_INTRODUCTION = f"""\
# Diagnostic codes

<!-- Generated from src/jpipe_runner/rules.py by `{UPDATE_HINT}`. Do not edit. -->

Every problem the runner reports is a [diagnostic](concepts.md#diagnostic) with a code,
which never changes meaning. Its message is written for humans and may be reworded, so
scripts and tests rely on the code
([ADR-0040](adr/0040-a-code-says-its-phase-and-severity.md)).

A code reads `PnnS`: the phase that reports it, a number unique within the phase, and the
severity it is declared with.

| Letter | Phase | What an error does |
|---|---|---|
| `L` | loading the model | The model is refused, and nothing runs. |
| `I` | importing the step libraries | The step libraries are refused, and nothing runs. |
| `V` | validation | No step runs. Validation still reports every problem it finds. |
| `R` | running a step | The element fails, and the run goes on: what it supports is skipped. |

The last letter is `E` for an **error** and `W` for a **warning**, which is reported and
changes nothing else. A strict run counts warnings as errors: a `W` code is then reported
with the severity `error`, and keeps its code.

## Validation rules

Before running anything, the runner checks the step library against the model with the
rules below, and reports every problem it finds at once
([ADR-0010](adr/0010-diagnostics-as-data-rules-as-objects.md)).

No rule can be disabled.
"""


def render(rules: RuleSet) -> str:
    """The text of ``docs/rules.md`` for ``rules``."""
    parts = [
        _INTRODUCTION,
        _rule_table(rules),
        *map(_rule_section, rules),
        _other_codes(),
        _retired_codes(),
        _former_codes(),
    ]
    return "\n".join(parts)


def in_pipeline_order(code: str) -> tuple[int, str]:
    """A key that sorts codes by phase, in the order a run goes through them, then by
    number."""
    return PHASES.index(code[0]), code[1:]


def _rule_table(rules: RuleSet) -> str:
    rows = [
        f"| [{rule.code}](#{_anchor(rule)}) | `{rule.name}` | {rule.severity} | {rule.summary} |"
        for rule in rules
    ]
    return "\n".join(["| Code | Rule | Severity | Reports |", "|---|---|---|---|", *rows, ""])


def _rule_section(rule: Rule) -> str:
    explanation = inspect.cleandoc(type(rule).__doc__ or "")
    return f"### {rule.code} `{rule.name}`\n\nSeverity: **{rule.severity}**.\n\n{explanation}\n"


def _anchor(rule: Rule) -> str:
    return f"{rule.code}-{rule.name}".lower()


def _other_codes() -> str:
    rows = [
        f"| {code} | `{name}` | {severity} | {when} | {summary} |"
        for code, name, severity, when, summary in sorted(
            OTHER_CODES, key=lambda row: in_pipeline_order(row[0])
        )
    ]
    return "\n".join(
        [
            "## Codes reported outside validation",
            "",
            "A model or a step library that cannot be loaded is not validated, and nothing runs.",
            "While the steps run, an error fails the element it is about, and the run goes on:",
            "what that element supports is skipped. A warning is reported, and changes nothing",
            "else. A warning found while loading the model is reported with validation's",
            "diagnostics, before them.",
            "",
            "| Code | Name | Severity | Reported when | Reports |",
            "|---|---|---|---|---|",
            *rows,
            "",
        ]
    )


def _retired_codes() -> str:
    rows = [f"| {code} | `{name}` | {why} |" for code, (name, why) in sorted(RETIRED.items())]
    table = ["| Code | Name | Why |", "|---|---|---|", *rows] if rows else ["None yet."]
    return "\n".join(
        [
            "## Retired codes",
            "",
            "A code never changes meaning, so a code no rule reports any more is retired, and",
            "never reused.",
            "",
            *table,
            "",
        ]
    )


def _former_codes() -> str:
    rows = []
    for former, codes in FORMER_CODES:
        now = ", ".join(codes) if codes else "none"
        note = _RETIRED_BEFORE.get(former, _NOTES.get(former, ""))
        rows.append(f"| {former} | {now} | {note} |")
    return "\n".join(
        [
            "## Codes before 4.6.0",
            "",
            "Up to 4.5.0, a code was `JPnnn`, numbered in the order the codes were created, as",
            "reports of schema 2.x and earlier give them. Each became the codes below. The four",
            "that covered two problems were split in two.",
            "",
            "| Before | Now | |",
            "|---|---|---|",
            *rows,
            "",
        ]
    )


def write(page: Path, rules: RuleSet) -> None:
    page.write_text(render(rules), encoding="utf-8")
