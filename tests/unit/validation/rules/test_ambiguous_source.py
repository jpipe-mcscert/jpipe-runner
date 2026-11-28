"""V16E `AmbiguousSource`: reports what the dataflow table found under its code (ADR-0031).

Resolution itself is tested in tests/unit/test_binding.py, and the dataflow in
tests/unit/test_dataflow.py.
"""

import pytest

from jpipe_runner import Produced
from jpipe_runner.diagnostics import Severity
from jpipe_runner.rules import AmbiguousSource
from jpipe_runner.steps import Step
from tests.unit.validation.builders import (
    CONCLUSION,
    EVIDENCE,
    STRATEGY,
    Reported,
    context,
    element,
    model,
    reported,
    step,
)

MODEL = model(
    element("m:a:e", EVIDENCE),
    element("m:b:e", EVIDENCE),
    element("m:s", STRATEGY),
    element("m:c", CONCLUSION),
    relations=[("m:a:e", "m:s"), ("m:b:e", "m:s"), ("m:s", "m:c")],
)
PRODUCERS = (step(EVIDENCE, "m:a:e", produces=["x"]), step(EVIDENCE, "m:b:e", produces=["x"]))


def consuming(by: str) -> Step:
    return step(STRATEGY, "m:s", consumes={"x": Produced("x", by=by)})


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        pytest.param([consuming("e")], [("V16E", Severity.ERROR, "m:s")], id="a shared tail"),
        pytest.param([consuming("b:e")], [], id="a unique tail"),
        pytest.param([consuming("m:x")], [], id="no element: V01E"),
        pytest.param([step(EVIDENCE, "e")], [], id="a step's own id: V02E"),
    ],
)
def test_a_by_designating_several_elements_is_reported(
    steps: list[Step], expected: list[Reported]
) -> None:
    assert reported(AmbiguousSource(), context(MODEL, *PRODUCERS, *steps)) == expected
