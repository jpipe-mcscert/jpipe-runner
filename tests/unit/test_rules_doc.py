"""docs/rules.md is what the rules generate, and documents every code the package reports."""

import re

from jpipe_runner.diagnostics import CODE, declared_severity
from jpipe_runner.rules import RETIRED, RULES
from tests.conftest import REPO_ROOT
from tests.rules_doc import FORMER_CODES, OTHER_CODES, PAGE, PHASES, UPDATE_HINT, render, write

PACKAGE = REPO_ROOT / "src" / "jpipe_runner"
_QUOTED = re.compile(r"""["']([LIVE]\d{2}[EW])["']""")
_DOCUMENTED = {rule.code for rule in RULES} | {code for code, *_ in OTHER_CODES}


def test_the_page_is_generated_from_the_rules(update_goldens: bool) -> None:
    if update_goldens:
        write(PAGE, RULES)
    assert PAGE.read_text(encoding="utf-8") == render(RULES), (
        f"{PAGE} is out of date: run `{UPDATE_HINT}` and review the diff"
    )


def test_every_code_the_package_defines_is_documented() -> None:
    defined = {code for path in PACKAGE.rglob("*.py") for code in _QUOTED.findall(path.read_text())}
    assert defined <= _DOCUMENTED | set(RETIRED)


def test_no_code_is_both_a_rule_and_reported_elsewhere() -> None:
    assert not {rule.code for rule in RULES} & {code for code, *_ in OTHER_CODES}


def test_a_retired_code_is_never_reused() -> None:
    assert not _DOCUMENTED & set(RETIRED)


def test_a_code_ends_with_the_severity_it_is_declared_with() -> None:
    declared = [(rule.code, rule.severity) for rule in RULES]
    declared += [(code, severity) for code, _, severity, *_ in OTHER_CODES]
    assert [(code, declared_severity(code)) for code, _ in declared] == declared


def test_a_number_is_used_once_in_its_phase_whatever_the_severity() -> None:
    numbers = [code[:-1] for code in _DOCUMENTED | set(RETIRED)]
    assert sorted(numbers) == sorted(set(numbers))


def test_validation_reports_v_codes_only_and_the_rest_report_none() -> None:
    assert {rule.code[0] for rule in RULES} == {"V"}
    assert {code[0] for code, *_ in OTHER_CODES} == set(PHASES) - {"V"}


def test_the_numbers_of_a_phase_have_no_gap() -> None:
    by_phase: dict[str, list[int]] = {}
    for code in _DOCUMENTED | set(RETIRED):
        found = CODE.fullmatch(code)
        assert found is not None, code
        by_phase.setdefault(found["phase"], []).append(int(found["number"]))
    assert {phase: sorted(numbers) for phase, numbers in by_phase.items()} == {
        phase: list(range(1, len(numbers) + 1)) for phase, numbers in by_phase.items()
    }


def test_every_former_code_names_codes_that_exist() -> None:
    formers = [former for former, _ in FORMER_CODES]
    assert formers == [f"JP{n:03d}" for n in range(1, len(formers) + 1)]
    replacements = [code for _, codes in FORMER_CODES for code in codes]
    assert set(replacements) <= _DOCUMENTED
    assert len(replacements) == len(set(replacements))
