"""Artifacts: what an evidence observes, observed just before its step is called.

An evidence declares the artifacts it observes (ADR-0018), each an ``Observable``
(ADR-0028): a file, a glob of files, a value in a JSON file, an environment variable, or
one a step library defines. Before calling its step, the runner asks each one what it is
now. What it answers is recorded, and passed to the step.

An artifact that cannot be reached, a missing or unreadable file, a glob that matches
nothing, a variable that is not set, is reported with ``R01E``, and the step is not
called: an observed artifact is never optional. An observable that raises, or answers
anything but a sighting, is code of the step library that is broken: it is reported with
``R06E``, and the step is not called either.
"""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import Any

from jpipe_runner.diagnostics import Diagnostic, Severity
from jpipe_runner.observables import HIDDEN, Context, Observation, Sighting, described
from jpipe_runner.records import snapshot
from jpipe_runner.steps import Artifact

UNREACHABLE_ARTIFACT = "R01E"
BROKEN_OBSERVABLE = "R06E"

_BROKEN_FIX = "Correct the observable: observe() returns a Sighting, and raises nothing."


@dataclass(frozen=True)
class Observed:
    """The artifacts of one evidence, observed: what was recorded, what to pass to the step,
    and a diagnostic for each artifact that could not be reached (``R01E``), or whose
    observable is broken (``R06E``)."""

    observations: tuple[Observation, ...]
    arguments: Mapping[str, Any]
    """What the step receives, by parameter name. Complete only when ``reachable``."""
    diagnostics: tuple[Diagnostic, ...]
    sources: tuple[tuple[str, bool], ...] = ()
    """Each artifact, as the report names it in ``sources``, and whether it was reached, in
    the order the step declares them."""

    @property
    def reachable(self) -> bool:
        """Whether every artifact was reached, so that the step can be called."""
        return not self.diagnostics


def observe(artifacts: Iterable[Artifact], context: Context, element: str) -> Observed:
    """Observe ``artifacts``, declared by the evidence bound to ``element``, from ``context``."""
    observations: list[Observation] = []
    arguments: dict[str, Any] = {}
    diagnostics: list[Diagnostic] = []
    sources: list[tuple[str, bool]] = []
    for artifact in artifacts:
        declared = described(artifact.observable, context)
        sighting, code = _sighted(artifact, declared, context)
        arguments[artifact.name] = sighting.value
        observations.extend(_recorded(each, context.root) for each in sighting.observations)
        diagnostics.extend(_unreachable(artifact, sighting, element, code))
        reached = all(observation.reachable for observation in sighting.observations)
        sources.append((declared, reached))
    return Observed(
        tuple(observations), MappingProxyType(arguments), tuple(diagnostics), tuple(sources)
    )


def _recorded(observation: Observation, root: Path) -> Observation:
    """``observation`` with its value as it is now (``records.snapshot``): the step
    receives the value itself, and what it does to it must not change what the report
    records."""
    if observation.value is HIDDEN:
        return observation
    # SonarCloud types dataclasses.replace as returning any dataclass (S5886); mypy --strict
    # checks the type.
    return replace(observation, value=snapshot(observation.value, root))  # NOSONAR


def _sighted(artifact: Artifact, declared: str, context: Context) -> tuple[Sighting, str]:
    """What ``artifact``, which the report names ``declared``, is now, and the code of what
    keeps it from being reached. An observable is code of the step library: one that
    raises, or answers anything but a sighting, is broken (``R06E``), and could not be
    observed."""
    what = f"{type(artifact.observable).__name__}"
    try:
        sighting = artifact.observable.observe(context)
    # Whatever a library's observable raises, even SystemExit, as a step's call does.
    except (Exception, SystemExit) as error:  # NOSONAR
        problem = f"could not be observed: it raised {type(error).__name__}: {error}"
        return Sighting.unreachable(declared, f"a {what}", problem, _BROKEN_FIX), BROKEN_OBSERVABLE
    if not isinstance(sighting, Sighting):
        problem = f"could not be observed: it returned {type(sighting).__name__}, not a Sighting"
        return Sighting.unreachable(declared, declared, problem, _BROKEN_FIX), BROKEN_OBSERVABLE
    return sighting, UNREACHABLE_ARTIFACT


def _unreachable(
    artifact: Artifact, sighting: Sighting, element: str, code: str
) -> Iterator[Diagnostic]:
    for observation in sighting.observations:
        if (obstacle := observation.obstacle) is not None:
            yield Diagnostic(
                code,
                Severity.ERROR,
                f"{obstacle.what}, observed as {artifact.name!r}, {obstacle.problem}",
                element=element,
                fix=obstacle.fix,
            )
