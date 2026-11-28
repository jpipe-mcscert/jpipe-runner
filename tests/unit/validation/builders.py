"""Minimal in-memory validation contexts, for the rule tests (layer 1, tests/README.md).

A case builds a small model and a few steps, and asserts what one rule reports: codes,
severities and elements, never messages.
"""

import json
from collections.abc import Iterable, Mapping
from pathlib import Path

from jpipe_runner import loader
from jpipe_runner.diagnostics import Severity
from jpipe_runner.model import Element, Justification, Kind, Relation
from jpipe_runner.outcomes import Outcome, Pass
from jpipe_runner.steps import Artifact, Input, Produced, Step, StepRegistry
from jpipe_runner.validation import Rule, ValidationContext

Reported = tuple[str, Severity, str | None]

# Models composed by jPipe 4.0.0, kept verbatim: `jpipe process -i <name>.jd -m <model>
# -f JSON`. Refine is the `composed` scenario's; assemble.jd is jpipe-examples'
# release-example/assemble.jd; dominance.jd unifies an evidence with a sub-conclusion;
# chain.jd refines a refined model.
COMPOSED = {
    "refine": Path(__file__).parents[2] / "e2e" / "scenarios" / "composed" / "justification.json",
    "assemble": Path(__file__).parent / "fixtures" / "assemble.json",
    "dominance": Path(__file__).parent / "fixtures" / "dominance.json",
    "chain": Path(__file__).parent / "fixtures" / "chain.json",
}

EVIDENCE, STRATEGY = Kind.EVIDENCE, Kind.STRATEGY
SUB_CONCLUSION, CONCLUSION = Kind.SUB_CONCLUSION, Kind.CONCLUSION


def element(element_id: str, kind: Kind, *aliases: str) -> Element:
    return Element(element_id, element_id, kind, aliases)


def model(*elements: Element, relations: Iterable[tuple[str, str]] = ()) -> Justification:
    """A model named ``m``. ``relations`` go from supporter to supported."""
    return Justification("m", elements, (Relation(s, t) for s, t in relations))


def composed(name: str, *, origins: bool = True) -> Justification:
    """One of the ``COMPOSED`` models; without ``origins``, as a jPipe older than 4.0.0
    compiled it."""
    document = json.loads(COMPOSED[name].read_text(encoding="utf-8"))
    if not origins:
        for compiled in document["elements"]:
            compiled.pop("origins", None)
    return loader.loads(json.dumps(document))


def step(
    kind: Kind,
    *ids: str,
    consumes: Iterable[str] | Mapping[str, str | Produced] = (),
    produces: Iterable[str] = (),
    observes: Mapping[str, str] | None = None,
    name: str = "f",
) -> Step:
    """A step as its decorator would declare it, without the decorator's checks."""

    def function(**_: object) -> Outcome:
        return Pass()

    function.__qualname__ = name
    artifacts = tuple(Artifact(n, path) for n, path in (observes or {}).items())
    return Step(kind, ids, function, inputs(consumes), tuple(produces), artifacts)


def inputs(consumes: Iterable[str] | Mapping[str, str | Produced]) -> tuple[Input, ...]:
    """What a step consumes, from a list of variables or a map of its parameters."""
    if not isinstance(consumes, Mapping):
        return tuple(Input(name, name) for name in consumes)
    return tuple(
        Input(parameter, source.variable, source.ids)
        if isinstance(source, Produced)
        else Input(parameter, source)
        for parameter, source in consumes.items()
    )


def context(justification: Justification, *steps: Step) -> ValidationContext:
    return ValidationContext.of(justification, StepRegistry(steps))


def reported(rule: Rule, ctx: ValidationContext) -> list[Reported]:
    """What ``rule`` reports on ``ctx``, as (code, severity, element)."""
    return [(d.code, d.severity, d.element) for d in rule.check(ctx)]
