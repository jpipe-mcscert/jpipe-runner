"""V03E `DivergentStepIds`: reports what the binding table found under its code (ADR-0007).

Resolution itself is tested in tests/unit/test_binding.py.
"""

import pytest

from jpipe_runner.diagnostics import Severity
from jpipe_runner.rules import DivergentStepIds
from jpipe_runner.steps import Step
from tests.unit.validation.builders import (
    CONCLUSION,
    EVIDENCE,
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
    element("m:c", CONCLUSION),
    relations=[("m:a:e", "m:c"), ("m:b:e", "m:c")],
)


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        pytest.param(
            [step(EVIDENCE, "a:e", "b:e")],
            [("V03E", Severity.ERROR, None)],
            id="one step, two elements",
        ),
        pytest.param([step(EVIDENCE, "a:e", "m:a:e")], [], id="two ids of one element"),
        pytest.param(
            [step(EVIDENCE, "a:e", name="f"), step(EVIDENCE, "m:a:e", name="g")],
            [],
            id="one element, two steps: V02E",
        ),
    ],
)
def test_a_step_binds_one_element(steps: list[Step], expected: list[Reported]) -> None:
    assert reported(DivergentStepIds(), context(MODEL, *steps)) == expected
