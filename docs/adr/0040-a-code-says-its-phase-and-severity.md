---
status: accepted
date: 2026-11-26
decision-makers: Sébastien Mosser
---

# ADR-0040: A diagnostic code says its phase and its severity

## Context and Problem Statement

Every problem the runner reports is a diagnostic with a code
([ADR-0010](0010-diagnostics-as-data-rules-as-objects.md)), `JPnnn`, numbered in the
order the codes were created. By 4.5.0 there were 27, one of them retired (`JP010`). An
audit of the codes and of the places that emit them found four problems:

- **The number does not say when a code is reported.** Loading the model was `JP001` to
  `JP004`, validation `JP005` to `JP016`, a step's run `JP017`, validation again `JP018`,
  a step's run `JP019`, importing the step libraries `JP020` and `JP021`, a step's run
  `JP022` to `JP024`, validation `JP025` to `JP027`. Nothing in a code told a reader
  whether the model was refused, a step library was, or a step failed.
- **The code does not say how serious it is.** Whether `JP011` stops a run, or only warns,
  had to be looked up.
- **Five codes covered two problems each, with different fixes.** `JP001` was a file that
  is not a model, and also a well-formed template, which cannot be run. `JP006` was a
  step's id that designates several elements, and also the `by` of a consumption that
  does: the step is fixed in one case, the consumption it declares in the other. `JP007`
  was an element claimed by several steps, and also a step whose ids designate several
  elements.
  `JP019` was an artifact that cannot be reached, and also an observable of the library
  that raised. `JP020` was a library that crashed on import, and also every declaration
  the authoring API refuses: a decorator without an id, a signature that does not match
  what the step consumes, a bad path given to `File`. These are the most common authoring
  mistakes, and they had no code of their own.
- **One code was reported in another phase than its cause.** `JP026`, a template chain
  that names an element the model does not have, is found when the model is loaded, but
  was a validation rule, because the loader could only refuse a model.

How should a code be written, so that it says where a problem was found and how serious
it is, and what becomes of the codes already published?

## Decision Drivers

- **A code identifies a problem.** Tests, reports and users rely on it, never on the
  message ([ADR-0010](0010-diagnostics-as-data-rules-as-objects.md)).
- **A code is read by people.** In a terminal, a CI log or a report, its reader should
  know without a lookup whether the model, the library or a step is at fault, and whether
  the run stopped.
- **One code, one problem, one fix.**
- **The report is the machine-readable contract**
  ([ADR-0011](0011-json-report-is-the-machine-readable-contract.md)): a change to what a
  field holds is a new major version of its schema.

## Considered Options

1. Keep `JPnnn`, document each code's phase and severity in `docs/rules.md`, and give new
   codes to the problems that share one.
2. `PnnS`: a letter for the phase, a number within the phase, a letter for the severity.
3. `JP-PnnS`: the same, behind the `JP` prefix.

## Decision Outcome

Chosen option: **2, `PnnS`**, because it is the only one that lets a reader tell, from the
code alone, where the problem was found and whether it stopped the run.

- **The phase** is the letter of the stage that reports the problem, in the order a run
  goes through them: `L` loading the model, `I` importing the step libraries, `V`
  validation, `R` running a step. A model or a step library refused at `L` or `I` stops
  everything; an error at `V` stops the run before any step; an error at `R` fails one
  element. A step's phase is `R`, for its run, not `E` for its execution: `E` is a
  severity, and `E01E` would read as an error twice.
- **The number** is unique within its phase, whatever the severity: `V06E` and `V06W`
  never both exist. Within a phase, the codes are numbered in the order the runner checks
  them; a code added later takes the next free number.
- **The severity** is the last letter, `E` for an error and `W` for a warning. It is the
  severity the code is declared with. A strict run reports a warning as an error: the
  diagnostic's `severity` says `error`, and its code keeps its `W`, so that one problem
  always has one code. If a code's severity is ever changed, the number stays, and the
  letter follows: `V12W` would become `V12E`. No code reports `info`; a letter for it is
  left to the decision that introduces one.

The five codes that covered two problems are split, and each new code takes the next free
number of its phase: a template is `L06E`, a step whose ids designate several elements
`V15E`, a `by` that designates several elements `V16E`, a broken observable `R06E`, and a
declaration the authoring API refuses `I03E`. `JP015` had the same two cases for an id
that designates no element: only its `by` stays a problem, as `V01E`
([ADR-0041](0041-a-step-library-may-implement-more-than-the-model.md)).
The decorators and observables raise a `DeclarationError` for it, a `TypeError`, so that
code that catches `TypeError` still does. The template chain's warning becomes `L05W`:
the model carries it, and validation reports it first, with its own diagnostics, so that a
strict run still counts it as an error.

Every code is renumbered at once, in 4.6.0, and `docs/rules.md` gives each former `JPnnn`
the codes that replaced it. The rule that a code never changes meaning holds within each
scheme: a `JPnnn` keeps the meaning it had, in the reports that give it, and no code of
the new scheme is ever reused. This amends
[ADR-0010](0010-diagnostics-as-data-rules-as-objects.md), whose rules now have `V` codes
whose last letter must be their severity.

### Consequences

- Good, because a code says where to look, and whether the run stopped, without a lookup.
- Good, because each code has one cause and one fix, and the most common authoring
  mistakes, refused declarations, have their own code instead of reading as a crash.
- Good, because a test checks that every code ends with the severity it is declared with,
  for the rules and for the codes reported outside validation alike: the two can no longer
  disagree.
- Bad, because every published code changes. The report's schema is version 3.0, since
  the format of `code` changed, and the events' schema 2.0, since they carry the report's
  diagnostics. A consumer that matches codes, such as the GitHub Action
  (`jpipe-ci-actions`) or the VS Code extension, must learn the new ones.
- Bad, because a report saved by an earlier runner gives the former codes. `impact` and
  `status` still read it, as they never read a code. An incremental run does not reuse
  it, since it would replay codes of the former scheme: everything runs again, once.
- Neutral, because the accepted ADRs keep the codes they were written with: they record
  decisions as they were taken, and `docs/rules.md` maps each former code to its
  replacements.

### Confirmation

- `validation.RuleSet` refuses a rule whose code is not `VnnE` or `VnnW`, or whose last
  letter is not its severity.
- `tests/unit/test_rules_doc.py` checks that every code ends with its declared severity,
  that a number is used once per phase, that the numbers of a phase have no gap, that
  validation reports only `V` codes, and that every former code maps to codes that exist.
- `report.schema.json` requires `^[LIVR][0-9]{2}[EW]$`.

## Pros and Cons of the Options

### 1. Keep `JPnnn`

- Good, because no consumer has to change.
- Bad, because the phase and the severity of a code stay in a table that its reader must
  look up.
- Bad, because the split codes would take numbers after `JP027`, adding to the disorder.

### 2. `PnnS`

- Good, because four characters say the phase, the problem and the severity.
- Bad, because a bare code such as `R01E` is less distinctive in a search than one with a
  prefix.

### 3. `JP-PnnS`

- Good, because the prefix names the tool, and makes the code easy to search for.
- Bad, because it is twice as long, in every line of the text report, for a tool whose
  output already says what it is.

## More Information

- [ADR-0010](0010-diagnostics-as-data-rules-as-objects.md), amended by this record.
- [ADR-0011](0011-json-report-is-the-machine-readable-contract.md): the report's schema
  version 3.0.
- [`docs/rules.md`](../rules.md) lists every code, and the former codes with their
  replacements.
