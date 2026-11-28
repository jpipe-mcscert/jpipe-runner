# Diagnostic codes

<!-- Generated from src/jpipe_runner/rules.py by `poetry run pytest --update-goldens`. Do not edit. -->

Every problem the runner reports is a [diagnostic](concepts.md#diagnostic) with a code,
which never changes meaning. Its message is written for humans and may be reworded, so
scripts and tests rely on the code
([ADR-0040](adr/0040-a-code-says-its-phase-and-severity.md)).

A code reads `PnnS`: the phase that reports it, a number unique within the phase, and the
severity it is declared with.

| Letter | Phase | What an error does |
|---|---|---|
| `L` | loading the model | The model is refused, and nothing runs. |
| `I` | importing the step libraries | The step libraries are refused, and nothing runs. |
| `V` | validation | No step runs. Validation still reports every problem it finds. |
| `R` | running a step | The element fails, and the run goes on: what it supports is skipped. |

The last letter is `E` for an **error** and `W` for a **warning**, which is reported and
changes nothing else. A strict run counts warnings as errors: a `W` code is then reported
with the severity `error`, and keeps its code.

## Validation rules

Before running anything, the runner checks the step library against the model with the
rules below, and reports every problem it finds at once
([ADR-0010](adr/0010-diagnostics-as-data-rules-as-objects.md)).

No rule can be disabled.

| Code | Rule | Severity | Reports |
|---|---|---|---|
| [V01E](#v01e-ambiguousbinding) | `AmbiguousBinding` | error | A step's id designates several elements. |
| [V02E](#v02e-conflictingbinding) | `ConflictingBinding` | error | An element is bound by several steps. |
| [V03E](#v03e-divergentstepids) | `DivergentStepIds` | error | A step's ids designate several elements. |
| [V04E](#v04e-unboundelement) | `UnboundElement` | error | An evidence or a strategy has no step. |
| [V05E](#v05e-incompatiblekind) | `IncompatibleKind` | error | A step's kind differs from its element's, and composition does not explain it. |
| [V06W](#v06w-refinedelement) | `RefinedElement` | warning | A step keeps the kind its element had before composition changed it. |
| [V07E](#v07e-evidenceobservesnothing) | `EvidenceObservesNothing` | error | An evidence observes no artifact. |
| [V08E](#v08e-unknownsource) | `UnknownSource` | error | A step's `by` designates no element of the model. |
| [V09E](#v09e-ambiguoussource) | `AmbiguousSource` | error | An id of a step's `by` designates several elements. |
| [V10E](#v10e-evidenceproducesnothing) | `EvidenceProducesNothing` | error | An evidence produces no value that another step consumes. |
| [V11E](#v11e-missingproducer) | `MissingProducer` | error | A step consumes a variable that no step produces. |
| [V12E](#v12e-consumedbeforeproduced) | `ConsumedBeforeProduced` | error | A step consumes a variable that no step supporting it produces. |
| [V13E](#v13e-ambiguousconsumption) | `AmbiguousConsumption` | error | Several steps that support a step produce a variable it consumes. |
| [V14W](#v14w-unconsumedoutput) | `UnconsumedOutput` | warning | A step produces a variable that no step consumes. |
| [V15W](#v15w-strategyignoresupstreamoutput) | `StrategyIgnoresUpstreamOutput` | warning | A strategy ignores a value its supporters produce for another step. |
| [V16W](#v16w-unreadinput) | `UnreadInput` | warning | A step never reads a value it consumes or an artifact it observes. |
| [V17E](#v17e-divergentsourceids) | `DivergentSourceIds` | error | The ids of a step's `by` designate several elements. |

### V01E `AmbiguousBinding`

Severity: **error**.

A step's id is a tail of the ids of several elements, so it designates none of them.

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

### V02E `ConflictingBinding`

Severity: **error**.

An element is bound by several steps.

Binding is one to one: an element is implemented by at most one function. Two
functions for one claim would give it two verdicts, and the runner never picks one.
The element is left unbound, and so are the steps that claim it. A step whose ids
designate several elements is the opposite mistake, reported by `V03E`.

After `refine`, the hook and the refinement's conclusion are one element, which
answers to both ids: binding both, in two steps, is a conflict, not a cross-check.

**Fix:** keep one function per element: remove the element's id from the others. When
two elements are checked the same way, share the code in a helper, not the step.

### V03E `DivergentStepIds`

Severity: **error**.

A step's ids designate several elements, so it binds none of them.

A step may give several ids, such as an element's id and one of its aliases, but they
must all designate the same element: a function implements exactly one element. One
function for two claims would produce its variables twice, and give the same verdict
to two claims the argument keeps apart. The step is left unbound, and so are the
elements it designates. Several steps that claim one element is the opposite mistake,
reported by `V02E`.

**Fix:** write one function per element. When two elements are checked the same way,
share the code in a helper, not the step.

### V04E `UnboundElement`

Severity: **error**.

An evidence or a strategy of the model has no step.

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

### V05E `IncompatibleKind`

Severity: **error**.

A step's decorator declares another kind than its element's, and composition does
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

### V06W `RefinedElement`

Severity: **warning**.

A step is bound to an element whose kind composition changed, with the kind the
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

### V07E `EvidenceObservesNothing`

Severity: **error**.

An evidence step declares no artifact that it observes.

Evidence is where an argument touches the world: a test report, a changelog, a
configuration file. An evidence that observes nothing checks nothing in the world,
whatever it returns. Placeholder steps (`return Pass()`) and skeletons left unfilled
are the usual cause. In an assurance case, fake evidence is worse than missing
evidence: it looks like a check. Declaring the artifacts also lets the runner check
that they exist, record them, and archive them with the report
([ADR-0018](adr/0018-evidence-declares-observed-artifacts.md)).

**Fix:** declare what the evidence observes, and take it as a parameter:
`@evidence("id", observes={"changelog": "CHANGELOG.md"})`.

### V08E `UnknownSource`

Severity: **error**.

The id a step gives as `by`, in `Produced(variable, by=id)`, designates no element of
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

### V09E `AmbiguousSource`

Severity: **error**.

An id a step gives as `by`, in `Produced(variable, by=id)`, is a tail of the ids of
several elements, so it designates none of them.

As for a step's own ids (`V01E`), an exact match always wins, and a tail that ends the
ids of two elements is not resolved to either: the runner never guesses which part of
the argument a value comes from. A tail unique today can become ambiguous when the
model grows, or is composed with another.

**Fix:** use a longer id in `by`, which designates one element, such as the id the
compiler exports.

### V10E `EvidenceProducesNothing`

Severity: **error**.

An evidence step produces no value that another step consumes.

Evidence observes the world and reports what it observed, as values, for the
strategies above it to judge. An evidence that only passes or fails hands its
strategy a verdict without the facts behind it, and a strategy cannot reason about
what it is not given. Placeholder steps (`return Pass()`) are the usual cause.

**Fix:** produce what the evidence observed (a count, a measure, a version), and
consume it in the strategy that judges it.

### V11E `MissingProducer`

Severity: **error**.

A step consumes a variable that no step produces.

Every value a step receives is produced by another step: there is no other source
([ADR-0008](adr/0008-drop-external-variable-injection.md)). A step that binds no
element never runs, so what it declares does not count.

**Fix:** produce the variable in a step that supports the consumer, or remove it from
`consumes` and from the function's parameters.

### V12E `ConsumedBeforeProduced`

Severity: **error**.

A step consumes a variable that no step supporting it produces.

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

### V13E `AmbiguousConsumption`

Severity: **error**.

Several steps that support a step produce a variable it consumes.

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

### V14W `UnconsumedOutput`

Severity: **warning**.

A step produces a variable that no step consumes.

A value nothing reads is either computed for nothing, or meant for a step that forgot
to consume it. An evidence that produces nothing anyone consumes is reported by
`V10E` instead.

**Fix:** consume the variable where it is needed, or stop producing it.

### V15W `StrategyIgnoresUpstreamOutput`

Severity: **warning**.

A strategy does not consume a variable that one of its supporters produces for
another step.

A strategy is the reasoning that turns what its supporters found into a claim. A value
produced right below it and read only further up skips that reasoning: the strategy
judges without looking at it. A value nobody consumes is reported by `V14W` or
`V10E` instead. A value counts as read further up when a step above draws on that
supporter's value, not merely on a variable of the same name.

**Fix:** consume the variable in the strategy, or produce it where it is used.

### V16W `UnreadInput`

Severity: **warning**.

A step never reads a value it consumes or an artifact it observes.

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

### V17E `DivergentSourceIds`

Severity: **error**.

The ids a step gives as `by`, in `Produced(variable, by=(id, ...))`, designate
different elements of the model.

A step that serves several models gives `by` one id for each
([ADR-0042](adr/0042-a-by-names-a-source-in-each-model.md)): in each model, the ids
meant for others designate no element, and are left out. Two ids that designate
different elements of one model leave the source of the value undecided, and the
runner never picks one. A step's own ids that designate different elements are the
same mistake, reported by `V03E`.

**Fix:** give `by` one id for each model the step serves, so that in each model they
all designate the same element.

## Codes reported outside validation

A model or a step library that cannot be loaded is not validated, and nothing runs.
While the steps run, an error fails the element it is about, and the run goes on:
what that element supports is skipped. A warning is reported, and changes nothing
else. A warning found while loading the model is reported with validation's
diagnostics, before them.

| Code | Name | Severity | Reported when | Reports |
|---|---|---|---|---|
| L01E | `SchemaConformance` | error | loading the model | The file is not UTF-8 JSON in the compiler's format. |
| L02E | `UniqueElementId` | error | loading the model | An id or alias designates several elements. |
| L03E | `RelationEndpointsExist` | error | loading the model | A relation names an element that does not exist. |
| L04E | `Acyclic` | error | loading the model | The relations form a cycle: an element supports itself, directly or not. |
| L05W | `DanglingTemplateChain` | warning | loading the model | The template chain the compiler wrote names an element that does not exist: the model is loaded, and its diagram drawn without its templates. Compiling it again fixes it. |
| L06E | `NotRunnable` | error | loading the model | The file is a template, or has an abstract support: run a justification that implements the template instead. |
| I01E | `UnusableStepLibraryName` | error | importing the step libraries | A step library's module cannot have the name of its file (and of its directory, when step libraries have the same file name): another step library or a module has it, or it is not a Python identifier. |
| I02E | `StepLibraryImportFailed` | error | importing the step libraries | A step library raised an exception when it was imported. |
| I03E | `DeclarationRefused` | error | importing the step libraries | A step library declares what the authoring API refuses: a decorator without an id, a parameter that is neither consumed nor observed, an observable given a bad path. The step library's import stops at the first. |
| R01E | `UnreachableArtifact` | error | running a step | An artifact an evidence observes is missing, unreadable or not a regular file, a glob matches no file, or a variable is not set: the step is not called. |
| R02E | `StepRaised` | error | running a step | A step raised an exception. The traceback is kept. |
| R03E | `NotAnOutcome` | error | running a step | A step returned something other than `Pass`, `Fail` or `Skip`. |
| R04E | `DeclaredValueMissing` | error | running a step | A step returned `Pass` without a value it declares it produces: nothing it returned is kept. |
| R05W | `UndeclaredValue` | warning | running a step | A step returned `Pass` with a value it does not declare: the value is dropped, and the step keeps its status. |
| R06E | `BrokenObservable` | error | running a step | An observable of the step library raised, or answered something other than a `Sighting`: the step is not called. |

## Retired codes

A code never changes meaning, so a code no rule reports any more is retired, and
never reused.

None yet.

## Codes before 4.6.0

Up to 4.5.0, a code was `JPnnn`, numbered in the order the codes were created, as
reports of schema 2.x and earlier give them. Each became the codes below. The four
that covered two problems were split in two.

| Before | Now | |
|---|---|---|
| JP001 | L01E, L06E | a template is `L06E` |
| JP002 | L02E |  |
| JP003 | L03E |  |
| JP004 | L04E |  |
| JP005 | V04E |  |
| JP006 | V01E, V09E | a `by` that designates several elements is `V09E` |
| JP007 | V02E, V03E | a step whose ids designate several elements is `V03E` |
| JP008 | V06W |  |
| JP009 | V11E |  |
| JP010 | none | `DuplicateProducer`, retired in 4.1.0: a consumed variable resolves among its consumer's supporters ([ADR-0031](adr/0031-variables-resolve-among-supporters.md)), and two producers one consumer can see are reported by `V13E`. |
| JP011 | V14W |  |
| JP012 | V10E |  |
| JP013 | V15W |  |
| JP014 | V12E |  |
| JP015 | V08E | only a `by` that designates no element: a step's own id that designates none is no longer reported, the step is left out ([ADR-0041](adr/0041-a-step-library-may-implement-more-than-the-model.md)) |
| JP016 | V05E |  |
| JP017 | R03E |  |
| JP018 | V07E |  |
| JP019 | R01E, R06E | a broken observable is `R06E` |
| JP020 | I02E, I03E | a declaration the authoring API refuses is `I03E` |
| JP021 | I01E |  |
| JP022 | R02E |  |
| JP023 | R04E |  |
| JP024 | R05W |  |
| JP025 | V13E |  |
| JP026 | L05W | reported when the model is loaded |
| JP027 | V16W |  |
