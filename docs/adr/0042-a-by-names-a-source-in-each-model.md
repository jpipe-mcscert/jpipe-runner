---
status: accepted
date: 2026-11-28
decision-makers: Sébastien Mosser
---

# ADR-0042: A `by` names the source of a value in each model the step serves

## Context and Problem Statement

A step library may implement more than one model
([ADR-0041](0041-a-step-library-may-implement-more-than-the-model.md)): a step gives one id
per model, `@strategy("release:gate", "service:gate")`, and in each model the ids it does
not have are left out. A step that consumes a variable several of its supporters produce
names where the value comes from with `Produced(variable, by=id)`
([ADR-0031](0031-variables-resolve-among-supporters.md)). That `by` took a single id, which
had to designate an element of the model the run checks (`V08E`).

So a step shared between models could not name its source in each of them (#207). With
`by="release:tests"`, the run passed against `release`, and stopped against `service`:

```
V08E error [service:gate]: steps.the_coverage_is_enough: 'release:tests', which names the producer of 'coverage' it consumes, designates no element of 'service'
```

The only way out was an unqualified tail that both models have, `by="tests"`, which exists
only when the models happen to use the same ids.

How does a shared step name the source of a value in each model it serves?

## Decision Drivers

- **A step library may serve several models** (ADR-0041), its narrowing included.
- **The source of a value is never guessed** (ADR-0031): a `by` that names nothing, or
  several elements, stays an error.
- **One rule for every id a step gives**: its own, and its `by`.

## Considered Options

1. Document it: a shared step's `by` must be a tail both models have.
2. `by` takes several ids, one for each model, as a step's decorator does.
3. Leave out a `by` qualified by a model the step is left out of, and resolve the value
   without narrowing.

## Decision Outcome

Chosen option: **2, several ids**, because it applies to `by` the rule ADR-0041 set for a
step's own ids, and keeps every narrowing explicit.

- **`Produced(variable, by=...)` takes an id, or a tuple of ids**, one for each model the
  step serves: `Produced("coverage", by=("release:tests", "service:tests"))`. An id given
  twice is refused when the library is imported (`I03E`).
- **In a model, the ids that designate no element are left out**, as a step's own are.
- **None of them designating an element is still `V08E`** `UnknownSource`: the step runs
  in this model, and nothing says which value it receives. Its fix says that a step that
  serves several models gives one id for each.
- **An id that designates several elements is still `V09E`** `AmbiguousSource`, even when
  another id designates one, as an ambiguous id of a step is `V01E` even when its other
  ids bind it.
- **Ids that designate different elements of one model are `V17E`**
  `DivergentSourceIds`, an error: the runner never picks one. It is the mistake `V03E`
  reports for a step's own ids, with the same fix, one id per model, so it takes its own
  code ([ADR-0040](0040-a-code-says-its-phase-and-severity.md)).

This amends [ADR-0031](0031-variables-resolve-among-supporters.md), whose `by` took one id,
and [ADR-0041](0041-a-step-library-may-implement-more-than-the-model.md), whose `by` had to
designate an element of every model the step runs in.

### Consequences

- Good, because one step library serves several models with its narrowings, whatever
  their ids.
- Good, because a step and its `by` follow one rule: one id per model, the others left out.
- Neutral, because a `by` with one id behaves as before, and the report is unchanged: it
  records the element a value came from, not the ids that named it.
- Bad, because a typo in the id meant for another model goes unreported until the step
  runs in that model, as for a step's own ids.

### Confirmation

- `tests/unit/test_steps.py` checks what `Produced` accepts and refuses.
- `tests/unit/test_dataflow.py` checks that the ids meant for other models are left out,
  and the rule tests of `V08E`, `V09E` and `V17E` check what each reports.
- `tests/unit/test_authoring_doc.py` runs the shared step of `docs/authoring.md` against
  both its models.

## Pros and Cons of the Options

### 1. Document it

- Good, because nothing changes.
- Bad, because models whose ids differ cannot share a step that narrows.

### 2. Several ids

- Good, because it mirrors the decorators, and every narrowing stays written down.
- Bad, because `by` takes two forms, a string or a tuple.

### 3. Leave out a `by` of another model

- Good, because authors change nothing.
- Bad, because a narrowing silently disappears, and the ambiguity it resolved comes back,
  as `V13E`, in the model it was left out of.

## More Information

- #207, where the problem was found, in the local review of #206.
- [ADR-0031](0031-variables-resolve-among-supporters.md) and
  [ADR-0041](0041-a-step-library-may-implement-more-than-the-model.md), amended by this
  record.
