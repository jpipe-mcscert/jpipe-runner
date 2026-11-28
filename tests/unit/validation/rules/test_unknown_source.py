"""V08E `UnknownSource`: reports what the dataflow table found under its code (ADR-0031).

Resolution itself is tested in tests/unit/test_binding.py, and the dataflow in
tests/unit/test_dataflow.py.
"""

import pytest

from jpipe_runner import Produced
from jpipe_runner.diagnostics import Severity
from jpipe_runner.rules import UnknownSource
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
        pytest.param([consuming("m:x")], [("V08E", Severity.ERROR, "m:s")], id="a typo"),
        pytest.param([consuming("b:e")], [], id="a unique tail"),
        pytest.param([consuming("e")], [], id="a shared tail: V09E"),
        pytest.param([step(EVIDENCE, "m:x")], [], id="a step's own id: left out"),
        pytest.param(
            [consuming(("other:x", "elsewhere:x"))],
            [("V08E", Severity.ERROR, "m:s")],
            id="no id for this model",
        ),
        pytest.param([consuming(("other:x", "b:e"))], [], id="one id for this model"),
    ],
)
def test_a_by_designating_no_element_is_reported(
    steps: list[Step], expected: list[Reported]
) -> None:
    assert reported(UnknownSource(), context(MODEL, *PRODUCERS, *steps)) == expected
