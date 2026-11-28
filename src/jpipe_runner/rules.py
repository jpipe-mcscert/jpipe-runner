"""The validation rules: every check run on a step library against its model (#119).

Each rule is a class, written to be audited by a human: ``code``, ``severity`` and
``summary`` say what it reports, and its docstring says what it checks, why, and how to
fix what it reports. ``docs/rules.md`` is generated from this module (ADR-0010, #128).

``RULES`` is the rule set every run uses. Its codes are ``VnnE`` and ``VnnW``: validation,
a number, and the severity (ADR-0040). ``RETIRED`` lists the codes no rule reports any
more: a code never changes meaning, so a retired one is never reused.
"""

from collections.abc import Iterator, Mapping
from difflib import SequenceMatcher

from jpipe_runner import binding, dataflow
from jpipe_runner.binding import Binding
from jpipe_runner.dataflow import Consumption
from jpipe_runner.diagnostics import Diagnostic, Severity
from jpipe_runner.model import Element, Kind
from jpipe_runner.validation import Rule, RuleSet, ValidationContext

_CLOSE = 0.8
"""How alike an id left out of the model and an element's id are, at least, for V04E to name
the first as a likely typo of the second (difflib's ratio)."""


class _FromBindingTable(Rule):
    """Reports what binding found under this rule's code: the ids of the steps (ADR-0007)."""

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        return (d for d in ctx.bindings.diagnostics if d.code == self.code)


class _FromDataflowTable(Rule):
    """Reports what the dataflow found under this rule's code: the ids that name the source
    of a consumed value, with `Produced(variable, by=id)` (ADR-0031)."""

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        return (d for d in ctx.dataflow.diagnostics if d.code == self.code)


class AmbiguousBinding(_FromBindingTable):
    """A step's id is a tail of the ids of several elements, so it designates none of them.

    An id designates an element when it is the element's id or one of its aliases, that id
    qualified by the justification's name, or a strictly shorter tail of either, cut at
    `:` ([ADR-0007](adr/0007-binding-resolution.md)). An exact match always wins. A tail that
    ends the ids of two elements is not resolved to either: the runner never guesses which
    element a step implements. A tail unique today can become ambiguous when the model
    grows, or is composed with another. An id that designates no element is not reported:
    a step library may implement more than one model, and the step is left out of this one
    ([ADR-0041](adr/0041-a-step-library-may-implement-more-than-the-model.md)).

    **Fix:** use a longer id, which designates one element, such as the id the compiler
    exports.
    """

    code = binding.AMBIGUOUS_BINDING
    severity = Severity.ERROR
    summary = "A step's id designates several elements."


class ConflictingBinding(_FromBindingTable):
    """An element is bound by several steps.

    Binding is one to one: an element is implemented by at most one function. Two
    functions for one claim would give it two verdicts, and the runner never picks one.
    The element is left unbound, and so are the steps that claim it. A step whose ids
    designate several elements is the opposite mistake, reported by `V03E`.

    After `refine`, the hook and the refinement's conclusion are one element, which
    answers to both ids: binding both, in two steps, is a conflict, not a cross-check.

    **Fix:** keep one function per element: remove the element's id from the others. When
    two elements are checked the same way, share the code in a helper, not the step.
    """

    code = binding.CONFLICTING_BINDING
    severity = Severity.ERROR
    summary = "An element is bound by several steps."


class UnknownSource(_FromDataflowTable):
    """The id a step gives as `by`, in `Produced(variable, by=id)`, designates no element of
    the model.

    `by` names the part of the argument a consumed value comes from: its producer, or an
    element the producer supports ([ADR-0031](adr/0031-variables-resolve-among-supporters.md)).
    It designates an element as a step's own ids do
    ([ADR-0007](adr/0007-binding-resolution.md)). A step that serves several models gives
    `by` one id for each, `by=("release:tests", "service:tests")`, and the ids meant for
    other models are left out, as its own are
    ([ADR-0042](adr/0042-a-by-names-a-source-in-each-model.md)). But a `by` belongs to a
    step that is bound, and runs in this model: when none of its ids designates an element,
    nothing says which value the step receives.

    **Fix:** name an element of the model in `by`, by the id the compiler exports, or a
    unique tail of it. A step that serves several models gives one id for each.
    """

    code = dataflow.UNKNOWN_SOURCE
    severity = Severity.ERROR
    summary = "A step's `by` designates no element of the model."


class AmbiguousSource(_FromDataflowTable):
    """An id a step gives as `by`, in `Produced(variable, by=id)`, is a tail of the ids of
    several elements, so it designates none of them.

    As for a step's own ids (`V01E`), an exact match always wins, and a tail that ends the
    ids of two elements is not resolved to either: the runner never guesses which part of
    the argument a value comes from. A tail unique today can become ambiguous when the
    model grows, or is composed with another.

    **Fix:** use a longer id in `by`, which designates one element, such as the id the
    compiler exports.
    """

    code = dataflow.AMBIGUOUS_SOURCE
    severity = Severity.ERROR
    summary = "An id of a step's `by` designates several elements."


class DivergentSourceIds(_FromDataflowTable):
    """The ids a step gives as `by`, in `Produced(variable, by=(id, ...))`, designate
    different elements of the model.

    A step that serves several models gives `by` one id for each
    ([ADR-0042](adr/0042-a-by-names-a-source-in-each-model.md)): in each model, the ids
    meant for others designate no element, and are left out. Two ids that designate
    different elements of one model leave the source of the value undecided, and the
    runner never picks one. A step's own ids that designate different elements are the
    same mistake, reported by `V03E`.

    **Fix:** give `by` one id for each model the step serves, so that in each model they
    all designate the same element.
    """

    code = dataflow.DIVERGENT_SOURCE_IDS
    severity = Severity.ERROR
    summary = "The ids of a step's `by` designate several elements."


class DivergentStepIds(_FromBindingTable):
    """A step's ids designate several elements, so it binds none of them.

    A step may give several ids, such as an element's id and one of its aliases, but they
    must all designate the same element: a function implements exactly one element. One
    function for two claims would produce its variables twice, and give the same verdict
    to two claims the argument keeps apart. The step is left unbound, and so are the
    elements it designates. Several steps that claim one element is the opposite mistake,
    reported by `V02E`.

    **Fix:** write one function per element. When two elements are checked the same way,
    share the code in a helper, not the step.
    """

    code = binding.DIVERGENT_IDS
    severity = Severity.ERROR
    summary = "A step's ids designate several elements."


class UnboundElement(Rule):
    """An evidence or a strategy of the model has no step.

    Evidence and strategies are where an argument is checked: an evidence's step observes
    the world, a strategy's judges what its supporters found. Without a step, the claim
    they stand for would be accepted unchecked. Conclusions and sub-conclusions are
    optional: an unbound one takes its status from what supports it. An element left
    unbound by a binding problem is reported by that problem instead: `V01E` when an id
    that may mean it designates several elements, and its step binds none, `V02E` when
    several steps claim it, and `V03E` when a step whose ids designate several elements
    does.

    A step whose id is a typo of the element's designates nothing, and is left out of the
    model ([ADR-0041](adr/0041-a-step-library-may-implement-more-than-the-model.md)): the
    fix then names that id.

    **Fix:** write its step, `@evidence("id")` or `@strategy("id")`, or correct the id of
    the step that was meant for it.
    """

    code = "V04E"
    severity = Severity.ERROR
    summary = "An evidence or a strategy has no step."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for element in ctx.justification:
            if element.kind not in (Kind.EVIDENCE, Kind.STRATEGY):
                continue
            if (
                ctx.bindings.step_for(element.id) is None
                and element.id not in ctx.bindings.contested
            ):
                fix = f'Write its step: {element.kind.decorator}("{element.id}").'
                if mistyped := _mistyped(element, ctx):
                    fix += (
                        f" Or correct the id a step gives it, which designates nothing: {mistyped}."
                    )
                yield self.diagnostic(
                    f"the {element.kind} {element.label!r} has no step, so nothing checks it",
                    element=element.id,
                    fix=fix,
                )


def _mistyped(element: Element, ctx: ValidationContext) -> str:
    """The ids left out of the model (ADR-0041) that look like a typo of ``element``'s:
    given by a step of its kind, and close to one of its ids, cut to as many segments."""
    found = []
    for step, designator in ctx.bindings.left_out:
        if step.kind is not element.kind:
            continue
        segments = designator.count(":") + 1
        ids = {":".join(each.split(":")[-segments:]) for each in element.ids}
        if any(SequenceMatcher(None, designator, each).ratio() >= _CLOSE for each in ids):
            found.append(f"{step.name} gives {designator!r}")
    return ", ".join(found)


class RefinedElement(Rule):
    """A step is bound to an element whose kind composition changed, with the kind the
    element had in the model the step was written for.

    Composition changes kinds: `refine` merges the hook evidence and the refinement's
    conclusion into one sub-conclusion, `assemble` turns the conclusion of each source into
    a sub-conclusion, and unification merges an evidence into a sub-conclusion with the
    same label. The compiler names each composed element's origins, the element as it was
    in each model it was composed from, with its kind there
    ([ADR-0036](adr/0036-a-step-runs-on-the-kind-it-was-written-for.md)). A step whose id
    designates one of them, and whose kind is that origin's, was written against the model
    before it was composed. It keeps binding, to an element that is now argued in full
    below it, and runs after that argument, as an independent cross-check of the same
    claim. It is reported so that the change is seen. It is not an error, because the same
    library often still serves the model it was written for, where the element has its
    old kind, and composing models must not turn a library that ran into one that does not.

    **Fix:** none, when the step is meant as a cross-check. When the library serves only
    the composed model, declare the step with the element's kind, which may also consume
    what the sub-argument produces.
    """

    code = "V06W"
    severity = Severity.WARNING
    summary = "A step keeps the kind its element had before composition changed it."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for bound in ctx.bindings:
            if bound.step.kind is bound.element.kind:
                continue
            if (origin := bound.origin) is not None:
                yield self.diagnostic(
                    f"{bound.step.name} is declared as {bound.step.kind}, for {origin.id!r} in "
                    f"{origin.model!r}, which composition made the {bound.element.kind} "
                    f"{bound.element.id!r}: it runs as a cross-check of the argument below it",
                    element=bound.element.id,
                    fix="Nothing to do for a cross-check. If the library serves only the "
                    f"composed model, declare the step with {bound.element.kind.decorator}.",
                )


class MissingProducer(Rule):
    """A step consumes a variable that no step produces.

    Every value a step receives is produced by another step: there is no other source
    ([ADR-0008](adr/0008-drop-external-variable-injection.md)). A step that binds no
    element never runs, so what it declares does not count.

    **Fix:** produce the variable in a step that supports the consumer, or remove it from
    `consumes` and from the function's parameters.
    """

    code = "V11E"
    severity = Severity.ERROR
    summary = "A step consumes a variable that no step produces."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for consumed in _distinct(ctx):
            if not consumed.producers:
                variable = consumed.input.variable
                yield self.diagnostic(
                    f"{consumed.consumer.step.name} consumes {variable!r}, which no step produces",
                    element=consumed.consumer.element.id,
                    fix=f"Produce {variable!r} in a step that supports this one.",
                )


class UnconsumedOutput(Rule):
    """A step produces a variable that no step consumes.

    A value nothing reads is either computed for nothing, or meant for a step that forgot
    to consume it. An evidence that produces nothing anyone consumes is reported by
    `V10E` instead.

    **Fix:** consume the variable where it is needed, or stop producing it.
    """

    code = "V14W"
    severity = Severity.WARNING
    summary = "A step produces a variable that no step consumes."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for bound in ctx.bindings:
            if _evidence_without_use(bound, ctx):
                continue
            for variable in bound.step.produces:
                if not ctx.dataflow.users(bound.element.id, variable):
                    yield self.diagnostic(
                        f"{bound.step.name} produces {variable!r}, which no step consumes",
                        element=bound.element.id,
                        fix=f"Consume {variable!r} where it is needed, or stop producing it.",
                    )


class EvidenceProducesNothing(Rule):
    """An evidence step produces no value that another step consumes.

    Evidence observes the world and reports what it observed, as values, for the
    strategies above it to judge. An evidence that only passes or fails hands its
    strategy a verdict without the facts behind it, and a strategy cannot reason about
    what it is not given. Placeholder steps (`return Pass()`) are the usual cause.

    **Fix:** produce what the evidence observed (a count, a measure, a version), and
    consume it in the strategy that judges it.
    """

    code = "V10E"
    severity = Severity.ERROR
    summary = "An evidence produces no value that another step consumes."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for bound in ctx.bindings:
            if not _evidence_without_use(bound, ctx):
                continue
            produced = ", ".join(map(repr, bound.step.produces))
            what = (
                f"produces {produced}, which no step consumes" if produced else "produces nothing"
            )
            yield self.diagnostic(
                f"the evidence {bound.step.name} {what}",
                element=bound.element.id,
                fix="Produce what the evidence observed, and consume it in its strategy.",
            )


class StrategyIgnoresUpstreamOutput(Rule):
    """A strategy does not consume a variable that one of its supporters produces for
    another step.

    A strategy is the reasoning that turns what its supporters found into a claim. A value
    produced right below it and read only further up skips that reasoning: the strategy
    judges without looking at it. A value nobody consumes is reported by `V14W` or
    `V10E` instead. A value counts as read further up when a step above draws on that
    supporter's value, not merely on a variable of the same name.

    **Fix:** consume the variable in the strategy, or produce it where it is used.
    """

    code = "V15W"
    severity = Severity.WARNING
    summary = "A strategy ignores a value its supporters produce for another step."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for bound in ctx.bindings:
            if bound.element.kind is not Kind.STRATEGY:
                continue
            for supporter, variable in _produced_below(bound, ctx):
                users = ctx.dataflow.users(supporter, variable)
                if users and all(u.consumer.element.id != bound.element.id for u in users):
                    yield self.diagnostic(
                        f"{bound.step.name} ignores {variable!r}, which its supporter "
                        f"{supporter!r} produces",
                        element=bound.element.id,
                        fix=f"Consume {variable!r} in this strategy.",
                    )


class ConsumedBeforeProduced(Rule):
    """A step consumes a variable that no step supporting it produces.

    Steps run supporters first, and a step whose supporter fails or skips is skipped in
    turn. A value is therefore certain to exist when a step runs only if its producer
    supports that step, directly or not. Coming first in some order is not enough: a
    producer on another branch may fail and leave the consumer without its value. A step
    that consumes what it produces is the extreme case. So a consumed variable is looked
    for among the consumer's supporters only
    ([ADR-0031](adr/0031-variables-resolve-among-supporters.md)), and at or below the
    element named by `by`, when the step names one with `Produced(variable, by=id)`.

    **Fix:** produce the variable in a step that supports its consumer, or move the
    consumer above the producer in the argument. With `by`, name an element at or above
    the producer, among the consumer's supporters.
    """

    code = "V12E"
    severity = Severity.ERROR
    summary = "A step consumes a variable that no step supporting it produces."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for consumed in _distinct(ctx):
            if consumed.designated and consumed.producers and not consumed.candidates:
                yield self.diagnostic(
                    _unsupported(consumed),
                    element=consumed.consumer.element.id,
                    fix=f"Produce {consumed.input.variable!r} in a step that supports this one.",
                )


class IncompatibleKind(Rule):
    """A step's decorator declares another kind than its element's, and composition does
    not explain it.

    A step runs only on an element of the kind it is declared with: its signature is built
    for that kind of element, a `@strategy` consuming its supporters' values and an
    `@evidence` observing the world. The one exception is an element whose kind
    composition changed, bound by a step written against the model it came from (`V06W`).
    Anything else is an authoring mistake, including a step bound by the element's
    composed id with the kind the element had before: that step was written against the
    composed model, where the element has its new kind
    ([ADR-0036](adr/0036-a-step-runs-on-the-kind-it-was-written-for.md)).

    The runner reads what composition changed from each element's origins, which jPipe
    exports since 4.0.0. In a model compiled by an older jPipe, every difference of kind
    is this error.

    **Fix:** use the decorator of the element's kind, or bind the step to the element it
    was written for. If the model was composed by a jPipe older than 4.0.0, recompile it.
    """

    code = "V05E"
    severity = Severity.ERROR
    summary = "A step's kind differs from its element's, and composition does not explain it."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        composed = any(element.origins for element in ctx.justification)
        for bound in ctx.bindings:
            step, element = bound.step, bound.element
            if step.kind is element.kind or bound.origin is not None:
                continue
            fix = f"Declare it with {element.kind.decorator}"
            if written := next((o for o in element.origins if o.kind is step.kind), None):
                fix += (
                    f", or bind it by the id the element had in {written.model!r}: {written.id!r}"
                )
            elif not composed and _composable(bound):
                fix += ". If the model was composed by a jPipe older than 4.0.0, recompile it"
            yield self.diagnostic(
                f"{step.name} is declared as {step.kind}, but is bound to "
                f"the {element.kind} {element.id!r}",
                element=element.id,
                fix=f"{fix}.",
            )


class EvidenceObservesNothing(Rule):
    """An evidence step declares no artifact that it observes.

    Evidence is where an argument touches the world: a test report, a changelog, a
    configuration file. An evidence that observes nothing checks nothing in the world,
    whatever it returns. Placeholder steps (`return Pass()`) and skeletons left unfilled
    are the usual cause. In an assurance case, fake evidence is worse than missing
    evidence: it looks like a check. Declaring the artifacts also lets the runner check
    that they exist, record them, and archive them with the report
    ([ADR-0018](adr/0018-evidence-declares-observed-artifacts.md)).

    **Fix:** declare what the evidence observes, and take it as a parameter:
    `@evidence("id", observes={"changelog": "CHANGELOG.md"})`.
    """

    code = "V07E"
    severity = Severity.ERROR
    summary = "An evidence observes no artifact."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for bound in ctx.bindings:
            if bound.step.kind is Kind.EVIDENCE and not bound.step.observes:
                yield self.diagnostic(
                    f"the evidence {bound.step.name} observes no artifact, so it checks "
                    f"nothing in the world",
                    element=bound.element.id,
                    fix='Declare what it observes: observes={"name": "path/to/artifact"}.',
                )


class AmbiguousConsumption(Rule):
    """Several steps that support a step produce a variable it consumes.

    A step receives a variable from the one step among its supporters that produces it
    ([ADR-0031](adr/0031-variables-resolve-among-supporters.md)). Two steps may produce
    the same name, as libraries written apart for separate models do: each consumer then
    receives the value from its own sub-argument. A step that both support, such as the
    strategy `assemble` adds above them, sees both, and the runner never guesses which
    one it means, nor picks the nearer.

    **Fix:** name the part of the argument the value comes from, with
    `consumes={"parameter": Produced("variable", by="id")}`: `by` designates the producer,
    or an element it supports, such as the conclusion of its sub-argument. To take both
    values, map two parameters to the same variable, each with its own `by`.
    """

    code = "V13E"
    severity = Severity.ERROR
    summary = "Several steps that support a step produce a variable it consumes."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for consumed in _distinct(ctx):
            if len(consumed.candidates) > 1:
                variable = consumed.input.variable
                ids = ", ".join(repr(p.element.id) for p in consumed.candidates)
                yield self.diagnostic(
                    f"{consumed.consumer.step.name} consumes {variable!r}, which "
                    f"{len(consumed.candidates)} of its supporters produce: {ids}",
                    element=consumed.consumer.element.id,
                    fix=_naming(consumed, ctx),
                )


def _naming(consumed: Consumption, ctx: ValidationContext) -> str:
    """The fix of a V13E: the entry of ``consumes`` to write for each parameter that
    receives the ambiguous variable, leaving the step's other entries as they are, and the
    ids its ``by`` gives for the other models the step serves (ADR-0042)."""
    variable, by = consumed.input.variable, frozenset(consumed.input.by)
    example = consumed.candidates[0].element.id
    elsewhere = _elsewhere(consumed.input.by, ctx)
    source = (
        f'"{example}"'
        if not elsewhere
        else "(" + ", ".join(f'"{each}"' for each in (example, *elsewhere)) + ")"
    )
    parameters = [
        c.input.parameter
        for c in ctx.dataflow.of(consumed.consumer.element.id)
        if (c.input.variable, frozenset(c.input.by)) == (variable, by)
    ]
    entries = ", ".join(f'"{p}": Produced("{variable}", by={source})' for p in parameters)
    which = "the one it means" if len(parameters) == 1 else "the one each parameter means"
    fix = f"Name {which}, keeping the other entries of consumes: {entries}."
    step = consumed.consumer.step
    if not elsewhere and any(left is step for left, _ in ctx.bindings.left_out):
        fix += " A step that serves several models gives by=... one id for each."
    return fix


def _elsewhere(ids: tuple[str, ...], ctx: ValidationContext) -> tuple[str, ...]:
    """The ids of a ``by`` that designate no element of the model: meant for others."""
    found = []
    for each in ids:
        try:
            if ctx.bindings.resolver.resolve(each) is None:
                found.append(each)
        except binding.AmbiguousIdError:
            continue
    return tuple(found)


def _composable(bound: Binding) -> bool:
    """Whether composition can have made the step's kind the element's: an evidence or a
    conclusion turned into a sub-conclusion, the only change it makes."""
    return bound.element.kind is Kind.SUB_CONCLUSION and bound.step.kind in (
        Kind.EVIDENCE,
        Kind.CONCLUSION,
    )


def _listed(names: tuple[str, ...]) -> str:
    """``'a'``, or ``'a' and 'b'``, or ``'a', 'b' and 'c'``."""
    quoted = [repr(name) for name in names]
    return quoted[0] if len(quoted) == 1 else f"{', '.join(quoted[:-1])} and {quoted[-1]}"


def _them(names: tuple[str, ...]) -> str:
    return "it" if len(names) == 1 else "them"


def _distinct(ctx: ValidationContext) -> Iterator[Consumption]:
    """Each input of each bound step, once per source: two parameters that receive the same
    variable from the same place are one problem, when there is one."""
    # The ids of a by, in any order, name one source.
    seen: set[tuple[str, str, frozenset[str]]] = set()
    for consumed in ctx.dataflow:
        key = (consumed.consumer.element.id, consumed.input.variable, frozenset(consumed.input.by))
        if key not in seen:
            seen.add(key)
            yield consumed


def _unsupported(consumed: Consumption) -> str:
    """What a V12E says of ``consumed``: who produces its variable, if not a supporter."""
    step, variable, by = consumed.consumer.step.name, consumed.input.variable, consumed.designator
    named = consumed.reachable or consumed.producers
    ids = ", ".join(repr(p.element.id) for p in named)
    which = "which does not support it" if len(named) == 1 else "none of which supports it"
    if not consumed.input.by:
        return f"{step} consumes {variable!r}, produced by {ids}, {which}"
    if consumed.within is not None and not consumed.reachable:
        return (
            f"{step} consumes {variable!r} by {by!r}, but no step at or below "
            f"{consumed.within.id!r} produces it"
        )
    return f"{step} consumes {variable!r} by {by!r}, produced by {ids}, {which}"


def _produced_below(bound: Binding, ctx: ValidationContext) -> Iterator[tuple[str, str]]:
    """Each variable the steps of ``bound``'s direct supporters produce, with its supporter."""
    for supporter in ctx.justification.supporters(bound.element.id):
        if (below := ctx.bindings.step_for(supporter.id)) is not None:
            for variable in below.produces:
                yield supporter.id, variable


def _evidence_without_use(bound: Binding, ctx: ValidationContext) -> bool:
    """Whether ``bound`` is an evidence step none of whose values any step consumes."""
    return bound.step.kind is Kind.EVIDENCE and not any(
        ctx.dataflow.users(bound.element.id, variable) for variable in bound.step.produces
    )


class UnreadInput(Rule):
    """A step never reads a value it consumes or an artifact it observes.

    A step's declaration is what the argument claims: a strategy that consumes `coverage`
    judges from the coverage, and an evidence that observes `CHANGELOG.md` looks at it.
    The signature check makes each such input reach the function as a parameter; this rule
    checks that the function reads it. A step that never does claims a dependency it does
    not have, `StrategyIgnoresUpstreamOutput` (`V15W`) is satisfied by the declaration
    alone, and `jpipe-runner impact` reports the step as affected by changes that cannot
    affect it.

    The function's bytecode is read, not its source, so a step typed at a prompt or built
    by `exec` is checked too ([ADR-0037](adr/0037-a-step-reads-what-it-is-passed.md)). A
    parameter is read when the function, or a function nested in it, loads it; passing it
    to a helper counts, whatever the helper does with it. A step that takes an input only
    through `**kwargs` cannot be checked by name, and is reported too.

    **Fix:** read each input in the step, or remove it from `consumes` or `observes` and
    from the function's parameters. Name as a parameter each input taken through
    `**kwargs`.
    """

    code = "V16W"
    severity = Severity.WARNING
    summary = "A step never reads a value it consumes or an artifact it observes."

    def check(self, ctx: ValidationContext) -> Iterator[Diagnostic]:
        for bound in ctx.bindings:
            step = bound.step
            verb = "observes" if step.kind is Kind.EVIDENCE else "consumes"
            unread, unnamed = step.unread
            if unread:
                yield self.diagnostic(
                    f"{step.name} never reads {_listed(unread)}, which it {verb}: the "
                    f"argument claims a dependency the step does not have",
                    element=bound.element.id,
                    fix=f"Read {_them(unread)} in the step, or remove {_them(unread)} from "
                    f"{verb} and from the function's parameters.",
                )
            if unnamed:
                yield self.diagnostic(
                    f"{step.name} takes {_listed(unnamed)}, which it {verb}, only through "
                    f"**kwargs, so whether it reads {_them(unnamed)} cannot be checked",
                    element=bound.element.id,
                    fix=f"Name {_them(unnamed)} as parameters of the function.",
                )


RULES = RuleSet(
    [
        AmbiguousBinding(),
        ConflictingBinding(),
        DivergentStepIds(),
        UnboundElement(),
        IncompatibleKind(),
        RefinedElement(),
        EvidenceObservesNothing(),
        UnknownSource(),
        AmbiguousSource(),
        EvidenceProducesNothing(),
        MissingProducer(),
        ConsumedBeforeProduced(),
        AmbiguousConsumption(),
        UnconsumedOutput(),
        StrategyIgnoresUpstreamOutput(),
        UnreadInput(),
        DivergentSourceIds(),
    ]
)
"""Every rule, run on every validation."""

RETIRED: Mapping[str, tuple[str, str]] = {}
"""The codes no rule reports any more: for each, the rule's name and what replaced it. The
codes of the earlier scheme, ``JPnnn``, are listed with their replacements in
``docs/rules.md`` (ADR-0040)."""
