---
status: accepted
date: 2026-11-28
decision-makers: Sébastien Mosser
---

# ADR-0041: A step library may implement more than the model it runs

## Context and Problem Statement

A step names the elements it implements by id (ADR-0007). Since 4.0.0, an id that
designates no element of the model has been an error (`JP015`, `V08E` in the scheme of
[ADR-0040](0040-a-code-says-its-phase-and-severity.md)). v3 ignored such an id silently,
so a typo meant a check never ran, and the error was there to catch that.

But a step library is not written for one model. A team keeps the steps that check its
releases in one library, and runs it against each model that argues from them: the
release of a library, of a service, of their composition. Each model uses some of the
steps, and the others designate nothing in it, on purpose. As an error, this stops every
run of a model that uses part of a library, and leaves its authors two ways out, both
wrong: a library per model, which copies the steps, or ids that designate something in
every model, which is no longer possible once models differ.

Should a step whose id designates no element of the model still be reported, and how is a
typo found if it is not?

## Decision Drivers

- **A step library is reusable**: running it against a model that uses part of it is
  normal, not a mistake.
- **A typo must not mean that a check silently never runs**, the v3 defect that `JP015`
  fixed.
- **A diagnostic is something to fix.** A warning that every run of a shared library
  reports, and that `--strict` turns into an error, is noise its reader learns to ignore.

## Considered Options

1. Keep the error.
2. A warning.
3. Nothing reported: the step is left out of the run, and `-v` logs it.

## Decision Outcome

Chosen option: **3, the step is left out**, because the typo it was meant to catch is
caught anyway, where it does harm.

- **An id that designates no element of the model is not a diagnostic.** The step is left
  out of the run if none of its ids designates an element, and binds by its other ids
  otherwise. With `-v`, the runner logs `steps.f: 'other:e1' designates no element of
  'release': left out`.
- **A typo is still found.** An evidence or a strategy is where an argument is checked,
  and one without a step is an error (`V04E`): the element whose id was mistyped is
  reported, by its id, and when a step's id left out of the model looks like a typo of
  the element's, close to one of its ids, the fix names it. Only a step for a
  conclusion or a sub-conclusion, whose step is optional, can be mistyped unnoticed: the
  element then takes its status from what supports it, as it would with no step at all.
- **The `by` of a consumption stays an error**, `V08E` `UnknownSource`, and one that
  designates several elements `V09E` `AmbiguousSource`. A `by` belongs to a step that is
  bound, and runs in this model: an id meant for another model is no excuse, since
  nothing else says which value the step receives. They took the codes of the binding
  rules before ([ADR-0031](0031-variables-resolve-among-supporters.md)), and get their own,
  as [ADR-0040](0040-a-code-says-its-phase-and-severity.md) gives each problem its code.

This amends [ADR-0007](0007-binding-resolution.md), whose `JP015` was an error.

### Consequences

- Good, because one step library serves every model that argues from its steps, without a
  diagnostic for the steps a model does not use.
- Good, because the typos that matter, on evidence and strategies, are still errors, and
  reported on the element that lost its check.
- Bad, because a typo in the id of a conclusion's or a sub-conclusion's step goes
  unreported, outside `-v`. Its step never runs, and the element's status comes from its
  supporters.
- Neutral, because a run that passed in 4.5.0 passes still: this only stops refusing runs.

### Confirmation

- `tests/unit/test_binding.py` checks that an id that designates no element is no
  diagnostic, but is listed as left out, and that the step's other ids still bind it.
- `tests/unit/test_cli.py` checks that a run with a step for another model passes, and
  that `-v` logs the step once.
- The rule tests of `V08E` and `V09E` check that only a `by` is reported.

## Pros and Cons of the Options

### 1. Keep the error

- Good, because no typo goes unreported.
- Bad, because a step library that implements more than the model cannot be run, which
  is the very use step libraries exist for.

### 2. A warning

- Good, because a typo stays visible in every run.
- Bad, because a shared library reports a warning for every step a model does not use, on
  every run, and `--strict` fails them.

### 3. Left out, logged at `-v`

- Good, because a run reports only what its author has to fix.
- Bad, because a mistyped id for a conclusion or a sub-conclusion is seen only with `-v`.

## More Information

- [ADR-0007](0007-binding-resolution.md), amended by this record.
- [ADR-0031](0031-variables-resolve-among-supporters.md): `by`, and the source of a value.
- [ADR-0040](0040-a-code-says-its-phase-and-severity.md): a code for each problem.
