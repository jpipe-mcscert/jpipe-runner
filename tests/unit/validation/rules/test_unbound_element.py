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
            id="claimed twice: V02E",
        ),
        pytest.param(
            [step(EVIDENCE, "m:e", "m:s")],
            [],
            id="one step claiming both: V03E",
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
        pytest.param([step(EVIDENCE, "tests")], [], id="either meant: V01E"),
        pytest.param(
            [step(EVIDENCE, "tests", "unit:tests"), step(EVIDENCE, "m:system:tests", name="g")],
            [],
            id="each bound",
        ),
        pytest.param(
            [step(EVIDENCE, "tests", "unit:tests")],
            [("V04E", ERROR, "m:system:tests")],
            id="its step bound by another id: the other has no step",
        ),
    ],
)
def test_an_element_an_ambiguous_id_may_mean_is_left_to_v01e_if_its_step_binds_none(
    steps: list[Step], expected: list[Reported]
) -> None:
    assert reported(UnboundElement(), context(TWO_TESTS, *steps)) == expected


TESTS = model(
    element("m:tests", EVIDENCE), element("m:c", CONCLUSION), relations=[("m:tests", "m:c")]
)


def _fix(*steps: Step) -> str | None:
    (diagnostic,) = UnboundElement().check(context(TESTS, *steps))
    return diagnostic.fix


def test_the_fix_names_an_id_left_out_that_looks_like_a_typo_of_the_elements() -> None:
    fix = _fix(step(EVIDENCE, "m:test", name="f"))
    assert fix is not None
    assert fix.endswith(
        "Or correct the id a step gives it, which designates nothing: "
        f"{step(EVIDENCE, 'm:test', name='f').name} gives 'm:test'."
    )


@pytest.mark.parametrize(
    "steps",
    [
        pytest.param([step(EVIDENCE, "other:release", name="f")], id="an id unlike it"),
        pytest.param([step(STRATEGY, "m:test", name="f")], id="a step of another kind"),
    ],
)
def test_the_fix_names_no_id_unlike_the_elements(steps: list[Step]) -> None:
    assert _fix(*steps) == 'Write its step: @evidence("m:tests").'
