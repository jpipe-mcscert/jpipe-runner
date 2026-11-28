"""V04E `UnboundElement`: every evidence and strategy has a step."""

import pytest

from jpipe_runner.diagnostics import Severity
from jpipe_runner.rules import UnboundElement
from jpipe_runner.steps import Step
from tests.unit.validation.builders import (
    CONCLUSION,
    EVIDENCE,
    STRATEGY,
    SUB_CONCLUSION,
    Reported,
    context,
    element,
    model,
    reported,
    step,
)

MODEL = model(
    element("m:e", EVIDENCE),
    element("m:s", STRATEGY),
    element("m:sc", SUB_CONCLUSION),
    element("m:c", CONCLUSION),
    relations=[("m:e", "m:s"), ("m:s", "m:sc"), ("m:sc", "m:c")],
)
ERROR = Severity.ERROR


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        pytest.param([], [("V04E", ERROR, "m:e"), ("V04E", ERROR, "m:s")], id="no step"),
        pytest.param([step(EVIDENCE, "m:e")], [("V04E", ERROR, "m:s")], id="no strategy step"),
        pytest.param(
            [step(EVIDENCE, "m:e"), step(STRATEGY, "m:s")],
            [],
            id="sub-conclusion and conclusion are optional",
        ),
        pytest.param(
            [step(EVIDENCE, "m:e", name="f"), step(EVIDENCE, "e", name="g"), step(STRATEGY, "s")],
            [],
            id="claimed twice: V03E",
        ),
        pytest.param(
            [step(EVIDENCE, "m:e", "m:s")],
            [],
            id="one step claiming both: V15E",
        ),
    ],
)
def test_an_evidence_or_strategy_without_a_step_is_reported(
    steps: list[Step], expected: list[Reported]
) -> None:
    assert reported(UnboundElement(), context(MODEL, *steps)) == expected


TWO_TESTS = model(
    element("m:unit:tests", EVIDENCE),
    element("m:system:tests", EVIDENCE),
    element("m:c", CONCLUSION),
    relations=[("m:unit:tests", "m:c"), ("m:system:tests", "m:c")],
)


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        pytest.param([step(EVIDENCE, "tests")], [], id="either meant: V02E"),
        pytest.param(
            [step(EVIDENCE, "tests", "unit:tests"), step(EVIDENCE, "m:system:tests", name="g")],
            [],
            id="each bound",
        ),
        pytest.param(
            [step(EVIDENCE, "tests", "unit:tests")],
            [],
            id="one bound by another id: V02E for the other",
        ),
    ],
)
def test_an_element_an_ambiguous_id_may_mean_is_reported_by_v02e_only(
    steps: list[Step], expected: list[Reported]
) -> None:
    assert reported(UnboundElement(), context(TWO_TESTS, *steps)) == expected
