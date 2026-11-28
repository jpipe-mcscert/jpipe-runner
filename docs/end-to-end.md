# End to end: the release example

This page follows one example from the argument to its verdict: how a justification
written in jPipe becomes a model the runner reads, how a Python step library is attached
to it, and what the runner does with the two. The test suite runs the same example (and
others) for coverage. This page is meant to be read: [`tutorial.md`](tutorial.md) is the
short way through the same example, and [`concepts.md`](concepts.md) defines the words both
use.

Every stage on this page is what the runner does, with its real output: step 7 ends with
the command that runs them all.

The example is the release argument of the [jPipe tutorials](https://www.jpipe.org/tutorials/),
whose source lives in
[`jpipe-examples/release-example`](https://github.com/jpipe-mcscert/jpipe-examples/tree/main/release-example).
Its files are in [`tests/e2e/scenarios/release_example/`](../tests/e2e/scenarios/release_example/).

## 1. The argument

A team wants to ship version 2.0, and argues that it is ready in
[`release.jd`](../tests/e2e/scenarios/release_example/release.jd):

```
justification release {
  // The claim we want to establish
  conclusion c is "Version 2.0 is ready to ship"

  // The reasoning that connects evidence to the conclusion
  strategy s is "All release gates pass"
  s supports c

  // The supporting evidence (grounds)
  evidence e1 is "The test suite passes"
  e1 supports s

  evidence e2 is "The changelog is up to date"
  e2 supports s
}
```

```mermaid
flowchart BT
    e1["e1: The test suite passes"] --> s
    e2["e2: The changelog is up to date"] --> s
    s["s: All release gates pass"] --> c["c: Version 2.0 is ready to ship"]
```

Read bottom-up: two pieces of evidence support a strategy, which supports the conclusion.
On paper, the argument is only as good as the reader's trust in its evidence. The runner's
job is to back each piece of evidence, and each step of reasoning, with a check that is
actually run.

## 2. Compiling it

The runner does not read `.jd` files. The jPipe compiler does, and exports the model as
JSON ([ADR-0001](adr/0001-consume-compiler-json.md)):

```console
$ jpipe process -i release.jd -m release -f JSON -o justification.json
```

The result, [`justification.json`](../tests/e2e/scenarios/release_example/justification.json),
lists the elements and the relations between them:

```json
{
  "name": "release",
  "type": "justification",
  "elements": [
    { "id": "release:c",  "type": "conclusion", "label": "Version 2.0 is ready to ship" },
    { "id": "release:s",  "type": "strategy",   "label": "All release gates pass" },
    { "id": "release:e1", "type": "evidence",   "label": "The test suite passes" },
    { "id": "release:e2", "type": "evidence",   "label": "The changelog is up to date" }
  ],
  "relations": [
    { "source": "release:s",  "target": "release:c" },
    { "source": "release:e1", "target": "release:s" },
    { "source": "release:e2", "target": "release:s" }
  ]
}
```

(The compiler also writes an `escaped` field per element, which the runner ignores.) Every
id is qualified by the name of the justification: `e1` in the source is `release:e1` here.
These ids are how the step library will refer to the elements.

The compiler can also write the skeleton of a step library (`-f PYTHON`): one function per
element, already bound to its id, that raises `NotImplementedError` until it is filled in.
Since jPipe 3.0.0 that skeleton is written for jpipe-runner 4. The library below is
written in full, to show what goes into each step.

## 3. Reading the model

The runner loads the JSON and checks it before anything else. A file that is not the
compiler's format, an id used twice, or a relation to an element that does not exist is
refused, with every problem reported at once. The release model is valid. In the order the
runner will consider its elements, supporters first:

```
evidence     release:e1   The test suite passes
evidence     release:e2   The changelog is up to date
strategy     release:s    All release gates pass
conclusion   release:c    Version 2.0 is ready to ship
```

## 4. Writing the step library

Each piece of evidence, and the strategy, gets a Python function that checks it. The
library, [`steps.py`](../tests/e2e/scenarios/release_example/steps.py), observes files under
`mock/` instead of a real build: `mock/junit.xml` stands for the test suite's report, and
`mock/CHANGELOG.md` for the release's changelog.

```python
from pathlib import Path
from xml.etree import ElementTree

from jpipe_runner import Fail, Outcome, Pass, evidence, strategy

RELEASE = "2.0"


@evidence("release:e1", observes={"report": "mock/junit.xml"}, produces=["tests_pass"])
def the_test_suite_passes(report: Path) -> Outcome:
    """[evidence] The test suite passes"""
    suite = ElementTree.parse(report).getroot()
    failed = int(suite.get("failures", "0")) + int(suite.get("errors", "0"))
    if failed == 0:
        return Pass(tests_pass=True)
    return Fail(f"{report}: {failed} tests failed")


@evidence("release:e2", observes={"changelog": "mock/CHANGELOG.md"}, produces=["changelog_ok"])
def the_changelog_is_up_to_date(changelog: Path) -> Outcome:
    """[evidence] The changelog is up to date"""
    if RELEASE in changelog.read_text(encoding="utf-8"):
        return Pass(changelog_ok=True)
    return Fail(f"{changelog} does not name release {RELEASE}")


@strategy("release:s", consumes=["tests_pass", "changelog_ok"])
def all_release_gates_pass(tests_pass: bool, changelog_ok: bool) -> Outcome:
    """[strategy] All release gates pass"""
    if tests_pass and changelog_ok:
        return Pass()
    return Fail("a release gate did not pass")
```

What each part says:

- **The decorator is the element's kind.** `@evidence` for evidence, `@strategy` for a
  strategy; there are also `@sub_conclusion` and `@conclusion`. Its first arguments are the
  ids of the element the function implements, here as the compiler exported them.
- **`observes` declares the artifacts an evidence reads.** It maps each of the function's
  parameters to a path, relative to the step library's file; the runner passes the
  `Path`. An evidence must observe something: one that observes nothing checks nothing in
  the world (`V07E`).
- **`produces` and `consumes` declare the data that flows along the argument.** Each
  piece of evidence produces what it observed; the strategy consumes both. Evidence
  observes the world, so `@evidence` has no `consumes`.
- **A function's parameters are what it observes or consumes.** The runner passes
  `report` and `changelog` to the evidence, and `tests_pass` and `changelog_ok` to the
  strategy, by name. A function whose parameters do not match is refused when the library
  is imported.
- **A function returns an outcome.** `Pass(...)` says the check holds and carries the
  values it produces. `Fail(reason)` says it does not hold, and why. `Skip(reason)`, not
  used here, says the check cannot be judged.
- **The conclusion has no function.** Implementing a conclusion is optional: an unbound
  one takes its status from what supports it. Here, version 2.0 is ready to ship when the
  release gates pass.

Because the functions are plain Python, they can be tried directly, without the runner:

```python
>>> the_test_suite_passes(Path("mock/junit.xml"))
Pass({'tests_pass': True})
>>> all_release_gates_pass(tests_pass=True, changelog_ok=False)
Fail(reason='a release gate did not pass')
```

### Binding the functions to the elements

The runner collects the library's functions and resolves each id to an element of the
model. For the release example, every id is exact:

```
release:c    <- (unbound)
release:s    <- steps.all_release_gates_pass
release:e1   <- steps.the_test_suite_passes
release:e2   <- steps.the_changelog_is_up_to_date
```

Each element is implemented by at most one function, and each function implements exactly
one element. An id may also be shorter than the element's: `@evidence("e1")` binds
`release:e1` too, as long as no other element's id also ends in `e1`. See
[ADR-0007](adr/0007-binding-resolution.md) for the rule.

## 5. Validating the library against the model

Before running anything, the runner checks that the library fits the model:

- every piece of evidence and every strategy has a function;
- each function's kind agrees with its element's;
- each piece of evidence observes an artifact, and produces a value that another step
  consumes;
- every consumed variable is produced by a step that supports its consumer, so the value
  exists by the time it is needed, and by only one of its supporters, so that the
  consumer receives the value it means.

[`rules.md`](rules.md) lists every check. All the problems are reported at once. An error
stops the run before any step executes; a warning is reported, and the run continues.

The release library passes every check: validation reports nothing.

Suppose the strategy misspells a variable, `consumes=["tests_passed", "changelog_ok"]`,
and its parameter with it. The library still imports, since its declaration is consistent
on its face, but validation reports two errors, each with the element it is about and what
to do:

```
V10E error [release:e1]: the evidence steps.the_test_suite_passes produces 'tests_pass', which no step consumes
  fix: Produce what the evidence observed, and consume it in its strategy.
V11E error [release:s]: steps.all_release_gates_pass consumes 'tests_passed', which no step produces
  fix: Produce 'tests_passed' in a step that supports this one.
```

Diagnostics come in the order of their codes, so the consequence comes first: with the
typo, nothing reads what `e1` observed, and an evidence whose findings nobody uses
supports nothing.

## 6. Running the steps

Once the library passes validation, the runner calls the functions supporters first:
`e1` and `e2`, then `s`. Before calling an evidence, it checks that each artifact it
observes is there, and records it: its path, its SHA-256 and its size, as the function is
about to read it ([ADR-0019](adr/0019-evidence-observes-files.md)). Then it passes each
function what it observes and consumes, and records what it returns
([ADR-0021](adr/0021-execution-semantics.md)). By default it calls one function at a time,
in model order; `--jobs 2` would run `e1` and `e2` together, since nothing in the argument
orders them, and `s` once both are decided, with the same report
([ADR-0038](adr/0038-independent-steps-run-together.md)). Given the report of an earlier
run, `--incremental` would call only the functions whose files or code changed since,
and what they support: after an edit of `mock/CHANGELOG.md`, `e2` and `s`, while `e1`'s
outcome, and the `tests_pass` it produced, come from that report
([ADR-0039](adr/0039-an-incremental-run-reruns-what-changed.md)).

What follows is the text report of the run, as a terminal shows it: each element,
supporters first, with a symbol for its status (`✔` passed, `✘` failed, `-` skipped), its
kind, its label and its id; under an element that did not pass, why, and for a failed
evidence, the files it observed; then the summary and the verdict. The JSON report of
step 7 records every observed file, with its hash. With both mock files in place,
everything passes:

```
Justification: release
  Version 2.0 is ready to ship

  ✔ Evidence    The test suite passes         # release:e1
  ✔ Evidence    The changelog is up to date   # release:e2
  ✔ Strategy    All release gates pass        # release:s
  ✔ Conclusion  Version 2.0 is ready to ship  # release:c

4 elements (4 passed)
verdict: pass
```

`s` received `tests_pass=True` and `changelog_ok=True`, and passed. The conclusion has no
function: it passes because what supports it passes. Version 2.0 is ready to ship.

**A check that does not hold.** Suppose the test report records two failures,
`failures="2"` in `mock/junit.xml`. The first evidence fails, with the reason its
function gave. Nothing above it can be judged: `s` would need `tests_pass`, which `e1`
never produced. So `s` and the conclusion are skipped, not called, and each names the
element that stopped it. `e2` does not depend on `e1`, and still runs.

```
Justification: release
  Version 2.0 is ready to ship

  ✘ Evidence    The test suite passes         # release:e1
      steps.the_test_suite_passes: mock/junit.xml: 2 tests failed
      observed mock/junit.xml (sha256 f757d068913c…, 187 bytes)
  ✔ Evidence    The changelog is up to date   # release:e2
  - Strategy    All release gates pass        # release:s
      not run: release:e1 did not pass
  - Conclusion  Version 2.0 is ready to ship  # release:c
      not run: release:e1 did not pass

4 elements (1 failed, 2 skipped, 1 passed)
verdict: fail
```

A step that returns `Skip(reason)` stops what it supports in the same way. A
justification in which nothing failed, but something was skipped, is not established:
its verdict is `skip`.

**An artifact that is not there.** If the tests have not run yet, `mock/junit.xml` does
not exist. The runner does not call `the_test_suite_passes` at all: the evidence fails,
and the diagnostic says that the check could not look, rather than that it said no. The
report lists each diagnostic after the elements, with what to do about it.

```
Justification: release
  Version 2.0 is ready to ship

  ✘ Evidence    The test suite passes         # release:e1
      steps.the_test_suite_passes: mock/junit.xml, observed as 'report', does not exist
      observed mock/junit.xml (unreachable)
  ✔ Evidence    The changelog is up to date   # release:e2
  - Strategy    All release gates pass        # release:s
      not run: release:e1 did not pass
  - Conclusion  Version 2.0 is ready to ship  # release:c
      not run: release:e1 did not pass

R01E error [release:e1]: mock/junit.xml, observed as 'report', does not exist
  fix: Make sure it exists when the runner runs. A path in observes={...} is relative to the file that declares the step.

4 elements (1 failed, 2 skipped, 1 passed)
1 diagnostic (1 error)
verdict: fail
```

A function that raises an exception fails its element in the same way, with `R02E` and
the traceback from its own code, and so does one that returns `True` (`R03E`). Each
broken step fails its element, and the run goes on, so one run reports them all.

## 7. Reading the verdict

The text report of step 6 is for people. For a program, such as a CI pipeline or the
[GitHub Action](https://github.com/jpipe-mcscert/jpipe-ci-actions), the runner reports the same run as JSON: a versioned contract, described by
a schema that ships with it ([`report-schema.md`](report-schema.md),
[ADR-0011](adr/0011-json-report-is-the-machine-readable-contract.md)). It lists every
element, then every diagnostic, and the verdict. Here is the first evidence, in the run
where two tests fail:

```json
{
  "id": "release:e1",
  "label": "The test suite passes",
  "kind": "evidence",
  "aliases": [],
  "supports": [
    "release:s"
  ],
  "status": "fail",
  "reason": "mock/junit.xml: 2 tests failed",
  "blocked_by": [],
  "ran": true,
  "reused": false,
  "bound_to": "steps.the_test_suite_passes",
  "bound_by": [
    "release:e1"
  ],
  "library_sha256": "5adc748170474a86f844f3a3c351999cf1aaacd5da0b8ab98241bd89bea5ff7b",
  "observes": [
    "mock/junit.xml"
  ],
  "sources": [
    "mock/junit.xml"
  ],
  "consumes": [],
  "inputs": {},
  "produces": [
    "tests_pass"
  ],
  "produced": {},
  "artifacts": [
    {
      "path": "mock/junit.xml",
      "declared": "mock/junit.xml",
      "reachable": true,
      "sha256": "f757d068913cf325e044ecb63ebb0cfb4a1ccedef54f59aee2285dd22097642b",
      "size": 187
    }
  ],
  "observations": []
}
```

It says what the run concluded (`status`, `reason`), which function judged it and through
which of its ids (`bound_to`, `bound_by`), what that function declares (`observes`,
`consumes`, `produces`), what it produced (nothing, since it failed), and the file it
observed, with its SHA-256 and size. A CI pipeline can archive the files a report lists
with its verdict, and check later that they have not changed. The other elements follow,
each after what supports it; `s` and `c` give `release:e1` as what blocked them. The
report is the same on every run over the same files: it records no time, and its paths are
relative to where the runner runs.

The runner can also draw the run. Its diagram is the dataflow: the argument, in the jPipe
compiler's notation, with what the functions declare, the file each evidence observes and
the variables that flow from the evidence to the strategy. A support that a variable
already shows is not drawn twice: `e1` and `e2` support `s` through `tests_pass` and
`changelog_ok`, and only `s` supports `c` with a plain arrow. Each element's status is drawn
over it, as a colour and as a symbol beside its label: the failed evidence in vermillion,
marked ✘, what it blocked dashed and grey, marked ◌, and the evidence that passed with a
green border, marked ✔. Each file is drawn as a tab, marked ✔: the run read both, even
`mock/junit.xml`, whose tests failed. `tests_pass` is dashed: `e1` failed, so it was
never produced, and `s`, which consumes it, could not run
([ADR-0029](adr/0029-the-runner-draws-the-dataflow.md)). The path from `e1` through
`tests_pass` to `s` is vermillion, the failure's colour: it stands for the support of `s`
by `e1`, along which the failure travelled
([ADR-0034](adr/0034-a-failure-s-path-through-a-variable-takes-its-status.md)).

![The release run's dataflow: e1 failed, so tests_pass was never produced; e2 passed; s and c were skipped](images/release-fail.svg)

### From the command line

Everything this page has done, from reading the model to the verdict, is one command,
here run in the example's own directory:

```console
$ jpipe-runner --library steps.py justification.json
Justification: release
  Version 2.0 is ready to ship

  ✔ Evidence    The test suite passes         # release:e1
  ✔ Evidence    The changelog is up to date   # release:e2
  ✔ Strategy    All release gates pass        # release:s
  ✔ Conclusion  Version 2.0 is ready to ship  # release:c

4 elements (4 passed)
verdict: pass
$ echo $?
0
```

`--library` names the step library (repeat it for several), and the last argument is the
JSON file the compiler wrote. In the run where two tests fail, the command also writes the
JSON report and draws the diagram:

```console
$ jpipe-runner --library steps.py --report report.json --diagram release.svg justification.json
Justification: release
  Version 2.0 is ready to ship

  ✘ Evidence    The test suite passes         # release:e1
      steps.the_test_suite_passes: mock/junit.xml: 2 tests failed
      observed mock/junit.xml (sha256 f757d068913c…, 187 bytes)
  ✔ Evidence    The changelog is up to date   # release:e2
  - Strategy    All release gates pass        # release:s
      not run: release:e1 did not pass
  - Conclusion  Version 2.0 is ready to ship  # release:c
      not run: release:e1 did not pass

4 elements (1 failed, 2 skipped, 1 passed)
diagram: release.svg
verdict: fail
$ echo $?
1
```

The text report is for the person at the terminal; `report.json` holds the JSON report
quoted above, and `release.svg` the diagram. The exit code is for a CI pipeline: 0 when
the justification holds, 1 when it fails, 3 when nothing could run (a refused model, a
library that cannot be imported, a validation error), and 4 when a file could not be read
or written. A skipped justification exits 0, unless the run is `--strict`.
[`cli.md`](cli.md) describes every option.

The report arrives when the run ends. A program that shows the run while it runs, as the
IDE's Run panel does, adds `--events run.jsonl`: the runner then writes a line to
`run.jsonl` as each thing happens, validation ended, `release:e1` started, `release:e1`
decided with its status, and so on until the run ended. Each element in it is the one the
JSON report will hold. Once validation has ended, before `release:e1` starts, the runner
also draws the diagram as a dry run would, without statuses, in a temporary SVG file, and
says so (`diagram.drawn`): the panel colours that drawing as each element is decided. A
status never moves a node, so it lines up with `release.svg`, the run's own diagram, which
the panel shows once the run has ended, when the runner deletes the temporary drawing
([ADR-0032](adr/0032-a-run-previews-its-diagram.md)).
[`events.md`](events.md) quotes the events of this very run.

## When something is wrong

Mistakes are reported at the earliest stage that can see them, with a code that names the
problem and, where there is something specific to do, a fix.

**A typo in an id** (`"release:e3"` instead of `"release:e1"`) binds nothing. A step
library may implement more than one model, so a step whose id designates no element is
only left out of this one, which `-v` logs
([ADR-0041](adr/0041-a-step-library-may-implement-more-than-the-model.md)). But the
evidence it was written for is now without a step, and the value it produced is missing.
v3 ran without the check; v4 says so, and names the id that looks like a typo:

```
V04E error [release:e1]: the evidence 'The test suite passes' has no step, so nothing checks it
  fix: Write its step: @evidence("release:e1"). Or correct the id a step gives it, which designates nothing: steps.the_test_suite_passes gives 'release:e3'.
V11E error [release:s]: steps.all_release_gates_pass consumes 'tests_pass', which no step produces
  fix: Produce 'tests_pass' in a step that supports this one.
```

**A parameter that is not consumed** (the strategy declares `consumes=["tests_pass"]`,
and still takes `changelog_ok`) stops the library from being imported, at the line that
declares it. Nothing runs, and the verdict is `invalid`:

```
I03E error: steps.py at line 35 declares what the authoring API refuses: @strategy all_release_gates_pass: its parameters ['changelog_ok'] are not consumed, so nothing would pass them. A step's parameters are what it consumes, as declared by consumes=[...].
  Traceback (most recent call last):
    File "steps.py", line 35, in <module>
      @strategy("release:s", consumes=["tests_pass"])
  jpipe_runner.diagnostics.DeclarationError: @strategy all_release_gates_pass: its parameters ['changelog_ok'] are not consumed, so nothing would pass them. A step's parameters are what it consumes, as declared by consumes=[...].
```

**A v3 habit: returning a boolean.** A function that returns `True` is told what to return
instead:

```
R03E error [release:e1]: the step returned True, which is not an outcome
  fix: Return Pass() instead of True.
```

**A v3 library** stops at its first import, `from jpipe_runner.framework…`, with a message
that names the v4 replacements.

## Going further: a refined argument

Arguments grow. A later draft of the release argument, `draft`, adds a sub-argument for
the documentation, but still treats "the test suite passes" as a black box. A second
justification, `tested`, argues the claim "the code is tested" in full, and `refine`
grafts it onto the draft in place of that evidence
([`refine.jd`](../tests/e2e/scenarios/composed/refine.jd), the
[refine tutorial](https://www.jpipe.org/tutorials/refine/)):

```
justification readiness is refine(draft, tested) {
  hook: "tests"
}
```

The step libraries were written earlier, against each model on its own:
[`draft_steps.py`](../tests/e2e/scenarios/composed/draft_steps.py) binds `draft:tests`,
`draft:changelog` and so on, and
[`tested_steps.py`](../tests/e2e/scenarios/composed/tested_steps.py) binds `tested:suite`,
`tested:coverage` and `tested:testing`. They need no change to bind to the refined model:

```
conclusion      readiness:draft:ready        <- (unbound)
strategy        readiness:draft:gates        <- all_release_gates_pass via 'draft:gates'
sub-conclusion  readiness:hook               <- the_test_suite_passes via 'draft:tests' (declared evidence)
sub-conclusion  readiness:draft:documented   <- (unbound)
strategy        readiness:draft:docs         <- the_changelog_and_api_docs_are_current via 'draft:docs'
evidence        readiness:draft:changelog    <- the_changelog_is_up_to_date via 'draft:changelog'
strategy        readiness:tested:testing     <- the_test_suite_passes_with_high_coverage via 'tested:testing'
evidence        readiness:tested:suite       <- the_test_suite_passes via 'tested:suite'
evidence        readiness:tested:coverage    <- coverage_is_above_80 via 'tested:coverage'
```

Two things happened:

- **Composition prefixed the ids.** `draft:changelog` became `readiness:draft:changelog`.
  The old id is a tail of the new one, so it still binds.
- **The hook changed kind but kept its id.** `refine` merged the draft's evidence `tests`
  and the conclusion of `tested` into one sub-conclusion, `readiness:hook`, which keeps
  both old ids as aliases. The draft's check for "the test suite passes" therefore still
  binds, to an element that is now argued in full below it. It runs as an independent
  cross-check of that sub-argument.

The compiler records what composition did: `readiness:hook` lists its origins, the
evidence `draft:tests` in `draft` and the conclusion `tested:tested` in `tested`. The
draft's check is declared as evidence and binds through `draft:tests`, so it was written
for that origin. Validation points the change of kind out, as a warning rather than an
error ([ADR-0036](adr/0036-a-step-runs-on-the-kind-it-was-written-for.md)); declared as
evidence for `readiness:hook` itself, it would be an error. It is the only thing it
reports on the refined model, so the run goes on:

```
V06W warning [readiness:hook]: draft_steps.the_test_suite_passes is declared as evidence, for 'draft:tests' in 'draft', which composition made the sub-conclusion 'readiness:hook': it runs as a cross-check of the argument below it
  fix: Nothing to do for a cross-check. If the library serves only the composed model, declare the step with @sub_conclusion.
```

The run calls `the_test_suite_passes` of the draft, for `readiness:hook`, after the
argument of `tested` below it, and only because that argument passed:

```
Justification: readiness
  Version 2.0 is ready to ship

  ✔ Evidence        The changelog is up to date               # readiness:draft:changelog
  ✔ Strategy        The changelog and API docs are current    # readiness:draft:docs
  ✔ Sub-conclusion  The documentation is updated              # readiness:draft:documented
  ✔ Evidence        The test suite passes                     # readiness:tested:suite
  ✔ Evidence        Coverage is above 80%                     # readiness:tested:coverage
  ✔ Strategy        The test suite passes with high coverage  # readiness:tested:testing
  ✔ Sub-conclusion  The code is tested                        # readiness:hook
  ✔ Strategy        All release gates pass                    # readiness:draft:gates
  ✔ Conclusion      Version 2.0 is ready to ship              # readiness:draft:ready

V06W warning [readiness:hook]: draft_steps.the_test_suite_passes is declared as evidence, for 'draft:tests' in 'draft', which composition made the sub-conclusion 'readiness:hook': it runs as a cross-check of the argument below it
  fix: Nothing to do for a cross-check. If the library serves only the composed model, declare the step with @sub_conclusion.

9 elements (9 passed)
1 diagnostic (1 warning)
verdict: pass
```

Libraries written against separate models need a little care to run together: variable
and file names are shared by the whole run, `assemble` adds a strategy that needs a step
of its own, and a cross-check must stay bound. See
[Libraries written for separate models](authoring.md#libraries-written-for-separate-models).
