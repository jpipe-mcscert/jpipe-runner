"""V17E `DivergentSourceIds`: reports what the dataflow table found under its code (ADR-0031).

Resolution itself is tested in tests/unit/test_binding.py, and the dataflow in
tests/unit/test_dataflow.py.
"""

import pytest

from jpipe_runner import Produced
from jpipe_runner.diagnostics import Severity
from jpipe_runner.rules import DivergentSourceIds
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


def consuming(by: str | tuple[str, ...]) -> Step:
    return step(STRATEGY, "m:s", consumes={"x": Produced("x", by=by)})


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        pytest.param(
            [consuming(("m:a:e", "m:b:e"))], [("V17E", Severity.ERROR, "m:s")], id="two elements"
        ),
        pytest.param([consuming(("other:e", "m:b:e"))], [], id="one meant for another model"),
        pytest.param([consuming(("b:e", "m:b:e"))], [], id="two ids of one element"),
        pytest.param([consuming(("other:e", "elsewhere:e"))], [], id="none: V08E"),
    ],
)
def test_ids_of_by_designating_different_elements_are_reported(
    steps: list[Step], expected: list[Reported]
) -> None:
    assert reported(DivergentSourceIds(), context(MODEL, *PRODUCERS, *steps)) == expected
