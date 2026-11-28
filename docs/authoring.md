# Writing a step library

A [step library](concepts.md#step-library) is the Python code behind a
[justification](concepts.md#justification): one function per element whose claim is
checked by running something. This page is the reference for writing one. For a first
library, start with [`tutorial.md`](tutorial.md); [`end-to-end.md`](end-to-end.md) follows
a complete example through every stage, and [`concepts.md`](concepts.md) defines the words
this page uses.

Everything a step library needs is imported from the package itself:

```python
from jpipe_runner import Fail, Outcome, Pass, Skip, conclusion, evidence, strategy, sub_conclusion
```

Nothing else in `jpipe_runner` is meant for step libraries, but for
`jpipe_runner.__version__`, the version installed, as `jpipe-runner --version` prints it.

## Declaring a step

A step is a function decorated with the kind of the element it implements. The decorator
takes the element's ids as positional arguments, and as keyword arguments the variables
the step consumes and produces, and for evidence the artifacts it observes.

| Decorator | Signature | |
|---|---|---|
| `@evidence` | `(*ids, observes={}, produces=())` | no `consumes`: evidence observes the world |
| `@strategy` | `(*ids, consumes=(), produces=())` | |
| `@sub_conclusion` | `(*ids, consumes=(), produces=())` | optional |
| `@conclusion` | `(*ids, consumes=())` | no `produces`: a conclusion is terminal; optional |

```python
from pathlib import Path

from jpipe_runner import Fail, Outcome, Pass, evidence, strategy


@evidence("release:e1", observes={"log": "build/tests.log"}, produces=["tests_pass"])
def the_test_suite_passes(log: Path) -> Outcome:
    if "FAILED" in log.read_text(encoding="utf-8"):
        return Fail(f"{log} reports a failed test")
    return Pass(tests_pass=True)


@strategy("release:s", consumes=["tests_pass"])
def all_release_gates_pass(tests_pass: bool) -> Outcome:
    return Pass() if tests_pass else Fail("a release gate did not pass")
```

- **Evidence and strategies must be implemented.** Each one in the model needs a step;
  validation reports a missing one (`V04E`).
- **Evidence observes artifacts** (see [Observing artifacts](#observing-artifacts)) **and
  reports what it observed**, as values that another step consumes, so that the strategy
  above it judges the facts and not only a verdict. An evidence that observes nothing
  (`V07E`), or whose values no step consumes (`V10E`), is an error.
- **Conclusions and sub-conclusions are optional.** An unbound one takes its status from
  what supports it. Bind one only to check something more about the claim itself; when
  bound, it runs like any other step.
- **A step's parameters are the variables it consumes**, or for evidence the artifacts it
  observes, which the runner passes by name. A parameter with a default value, or
  `**kwargs`, is allowed in addition.
- **`produces` and `consumes` are lists of names**, each a Python identifier, each given
  once. A step receives a variable from the step among its supporters that produces it,
  and a value may be consumed by several steps (see
  [A variable comes from the step's own supporters](#a-variable-comes-from-the-steps-own-supporters)).
  `consumes` may also map each parameter to what it receives, to name where a value comes
  from.
- **The decorator returns the function unchanged.** A step is a plain function, and can be
  called directly, in a unit test for instance:

```python
assert all_release_gates_pass(tests_pass=False) == Fail("a release gate did not pass")
```

A decorator stacked *above* a step decorator keeps working if it uses `functools.wraps`:
the runner then calls the wrapper.

### Mistakes caught when the library is imported

A declaration that cannot be right raises a `DeclarationError`, a `TypeError` that
`jpipe_runner` exports, when the module is imported, before any model is read. The runner reports it as `I03E`, at the line
of the declaration, with every other library that failed to import, and runs nothing:

| Mistake | Message |
|---|---|
| no id | `@evidence() needs the id of at least one element: @evidence("id")` |
| `@evidence` without parentheses | `@evidence takes the ids of the elements it implements: @evidence("id")` |
| a string instead of a list | `@evidence(produces=...) takes a list of names: produces=['tests_pass']` |
| a name that is not an identifier | `@evidence(produces=...) takes variable names that are Python identifiers, not 'tests-pass'` |
| a parameter that is not consumed | `@strategy gates: its parameters ['changelog_ok'] are not consumed, so nothing would pass them. …` |
| an observed artifact that is not a parameter | `@evidence the_changelog_is_up_to_date: it observes ['changelog'] but has no parameter for them. …` |
| a list instead of a mapping | `@evidence(observes=...) maps each parameter to what it receives: observes={'changelog': 'CHANGELOG.md'}` |
| an absolute path | `@evidence(observes=...) takes paths relative to the file that declares the step, so that the library works on every machine, not '/home/me/CHANGELOG.md'` |
| a directory | `@evidence(observes=...) takes files, and 'src/' names a directory. Observe the files it holds, with a glob such as 'src/**/*'.` |
| `**` inside a name | `@evidence(observes=...): '**' matches any depth only as a whole part of a path, as in 'build/**/*.xml', not 'build/**.xml'` |
| `..` after a wildcard | `@evidence(observes=...) takes '..' only before the first wildcard, as in '../shared/*.yml', not 'build/*/../x.xml'` |
| two step decorators on one function | `f is already declared as evidence ('release:e1',): one function is one step` |

Whether the ids designate elements of the model, and whether the data flows (every consumed
variable produced by a step that supports its consumer), depends on the model. Those are
checked against it before anything runs: see [Validation](#validation-checking-the-library-against-the-model).

### An input the step never reads

A step's declaration is what the argument claims: a strategy that consumes `changelog_ok`
judges from it. The runner passes every input to its parameter, but cannot make the
function look at it. This one judges from the tests alone:

```python
@strategy("release:s", consumes=["tests_pass", "changelog_ok"])
def the_gates_pass(tests_pass: bool, changelog_ok: bool) -> Outcome:
    return Pass() if tests_pass else Fail("the tests did not pass")
```

Validation reads the function's bytecode, and warns:

```
V16W warning [release:s]: steps.the_gates_pass never reads 'changelog_ok', which it consumes: the argument claims a dependency the step does not have
  fix: Read it in the step, or remove it from consumes and from the function's parameters.
```

An evidence that never reads an artifact it observes is reported the same way. Reading a
parameter anywhere in the function counts, in a nested function too, and so does passing
it to a helper, whatever the helper does with it. What a step takes only through
`**kwargs` cannot be checked by name: it is reported as such, and naming it as a parameter
settles it. Since the bytecode is read, not the source, a step typed at a prompt or built
by `exec` is checked too ([ADR-0037](adr/0037-a-step-reads-what-it-is-passed.md)).

## Observing artifacts

Evidence is where the argument touches the world: a test report, a changelog, a source
tree. `observes` declares what an evidence reads, as a mapping from each of the function's
parameters to a path, and the runner passes the artifact to that parameter
([ADR-0018](adr/0018-evidence-declares-observed-artifacts.md)).

```python
from pathlib import Path

from jpipe_runner import Outcome, Pass, evidence


@evidence(
    "release:e3",
    observes={"reports": "build/reports/*.xml", "sources": "src/**/*.py"},
    produces=["report_count", "source_count"],
)
def every_module_has_a_report(reports: list[Path], sources: list[Path]) -> Outcome:
    return Pass(report_count=len(reports), source_count=len(sources))
```

| Path | Names | The parameter receives |
|---|---|---|
| `"CHANGELOG.md"` | a file | a `Path` |
| `"build/reports/*.xml"` | the files a glob matches (`**` matches any depth) | their sorted `list[Path]` |

- **An evidence observes files.** A directory, written `"src/"`, is refused when the
  library is imported: observe the files it holds, with a glob such as `"src/**/*"`
  ([ADR-0019](adr/0019-evidence-observes-files.md)).
- **Paths are relative to the file that declares the step**, as a link in a Markdown
  page is relative to the page: `"CHANGELOG.md"` is the file beside the library, and a
  library in `justifications/` reaches the one at the root of the repository with
  `"../CHANGELOG.md"`. The library therefore observes the same files wherever the runner
  is started. The report shows each file relative to the directory the runner runs in,
  the name a changed file has. An absolute path is refused when the library is imported:
  the library must work on every machine. A `..` after a wildcard is refused.
- **An observed artifact is never optional.** When the steps run, an artifact that is not
  there or cannot be read, or a glob that matches nothing, fails the evidence without
  calling it (`R01E`). A check that a file is *absent* does not declare it.
- **Every evidence observes something.** One that observes nothing checks nothing in the
  world, and is an error (`V07E`): a placeholder that returns `Pass()` is fake evidence.
- **Only evidence observes.** A strategy that needs a file has an evidence inside it:
  split it into an evidence that reads the file, and the strategy that judges what it
  produced.
- **The runner records what was observed**: each file's path, SHA-256 and size, read just
  before the step is called, so the record is what the step saw. The JSON report lists
  them ([`report-schema.md`](report-schema.md#artifacts)), so that a CI pipeline can
  archive the artifacts with the verdict.

Since the runner passes the artifact, a test passes its own:

```python
import tempfile

with tempfile.TemporaryDirectory() as directory:
    log = Path(directory) / "tests.log"
    log.write_text("42 passed\n", encoding="utf-8")
    assert the_test_suite_passes(log) == Pass(tests_pass=True)
```

### More than files

A string in `observes` is a file. An evidence also observes a value in a JSON file, an
environment variable, or anything an observable of your own reaches:

```python
from jpipe_runner import Env, JsonValue


@evidence(
    "release:e4",
    observes={
        "version": JsonValue("package.json", "/version"),
        "stage": Env("DEPLOY_STAGE", display=True),
    },
    produces=["releasable"],
)
def the_release_is_configured(version: str, stage: str) -> Outcome:
    return Pass(releasable=version == "2.0" and stage == "production")
```

[`observables.md`](observables.md) is the reference: each built-in observable, what a path
is relative to, what the report records, what `jpipe-runner status` can check later, and
how to write an observable.

## Returning an outcome

A step returns one of three outcomes:

| Outcome | Meaning |
|---|---|
| `Pass(...)` | The check holds. It carries the values the step produces. |
| `Fail(reason)` | The check does not hold, for `reason`. |
| `Skip(reason="")` | The step cannot judge, for `reason`: what it supports is not judged either. |

`Pass` takes the produced values as a mapping, as keywords, or both:

```python
from jpipe_runner import Pass

assert Pass({"coverage": 92.0}) == Pass(coverage=92.0)
assert Pass({"coverage": 92.0}, tests_pass=True).values == {"coverage": 92.0, "tests_pass": True}
```

Outcomes are immutable, and compare by value. `Outcome` is the type of all three, for a
step's return annotation. A `Pass` keeps its `values`, and a `Fail` or a `Skip` its
`reason`:

```python
from jpipe_runner import Fail, Outcome, Skip

assert all(isinstance(outcome, Outcome) for outcome in (Pass(), Fail("why"), Skip()))
assert Fail("2 tests failed").reason == "2 tests failed"
assert Skip().reason == ""
```

### Why not `True` and `False`

v3 steps returned a boolean and produced values by calling an injected `produce`
parameter. The verdict and the values travelled separately, there was no way to say "I
cannot judge", and a failure carried no reason. An outcome carries all three in one value
([ADR-0005](adr/0005-outcomes-as-return-values.md)).

A step that still returns a boolean, or nothing, is reported with `R03E`, and told what to
return instead:

```
R03E error [release:e1]: the step returned True, which is not an outcome
  fix: Return Pass() instead of True.
```

A step that raises an exception fails, and its traceback is kept: see
[When the steps run](#when-the-steps-run).

## When the steps run

Once validation passes, the runner calls the steps supporters first, each once, in an
order that depends only on the model
([ADR-0021](adr/0021-execution-semantics.md)), or several at a time with `--jobs` (see
[below](#steps-that-run-together)).

- **A step is called only when everything it is supported by passed.** It receives, by
  name, the values it consumes, as its supporters produced them, and for evidence the
  artifacts it observes.
- **What it returns is its element's status**: `Pass(...)` passes, and the values it
  carries are kept for the steps it supports; `Fail(reason)` fails; `Skip(reason)` skips.
- **A failure and a skip stop what they support.** Everything above an element that did
  not pass is skipped, its step not called, and the report names the element that stopped
  it, however far below: what a step that did not pass would have produced does not
  exist. A check meant to be optional should pass with what it found, rather than skip.
- **A conclusion or sub-conclusion without a step** passes when what supports it passes.
  One that has a step runs after everything below it, even a step written for an evidence
  that composition turned into a sub-conclusion (a cross-check, `V06W`).
- **The justification fails** if an element failed, **is skipped** if none failed and one
  was skipped, and **passes** when every element passed.

### Steps that run together

`jpipe-runner --jobs N` runs up to `N` steps at a time, each on a thread of its own
([ADR-0038](adr/0038-independent-steps-run-together.md)). A step still runs only once
everything that supports it is decided; what the argument leaves independent, such as two
evidence under one strategy, may run at the same moment, where one step at a time would
have run them in model order. The report is the same. A library is ready for `--jobs` when
none of its steps relies on that order, or on the process being its own:

- **A step writes nothing another step observes.** Only an evidence observes, and nothing
  supports an evidence, so no argument can say that one evidence runs after the step that
  writes its file: run together, it may read the file before it is written, or half
  written, and fail with `R01E` or record the wrong hash. Build the file before the run, as
  the job that runs `jpipe-runner` does, or let one evidence both write and check it, and
  produce what it found as a value.
- **A step changes nothing the process shares**: not the working directory (`os.chdir`),
  not `os.environ`, not a module's globals. Pass `cwd=` and `env=` to the command it runs
  instead, as `subprocess.run` takes them. What concurrent steps print interleaves.
- **A step changes nothing it consumes.** Every consumer of a variable receives the same
  object; run together, two consumers that change it race. The report records each value as
  it was produced, so it is right either way.
- **An observable of your own keeps no state between calls**: its `observe` runs on the
  thread of the evidence that observes it, so two evidence may call it at once
  ([`observables.md`](observables.md#the-rules-an-observable-follows)).
- **A step keeps nothing per thread.** It sees the context variables (`contextvars`) as
  the run's thread has them, and a copy of `decimal`'s context, with the same settings and
  flags of its own, but not what a library keeps in a `threading.local`.
- **A step does not need the main thread.** With one job, it runs there; with more, it does
  not, and `signal.signal`, which only the main thread may call, raises.

Nothing checks these rules: run the library with `--jobs` once they hold.

### When a step goes wrong

A mistake in a step fails its element, and the run goes on, so one run reports every
broken step. What the element supports is skipped.

| Code | The step | |
|---|---|---|
| `R02E` | raised an exception | fails; the traceback, from the step's own code, is kept |
| `R03E` | returned something that is not an outcome, such as `True` | fails |
| `R01E` | observes an artifact that cannot be reached | fails, without being called |
| `R04E` | returned `Pass` without a value it declares in `produces` | fails; nothing it returned is kept |
| `R05W` | returned `Pass` with a value it does not declare | a warning: the value is dropped |

Raise only for what is broken. When the check does not hold, return `Fail(reason)`: an
exception says the step itself could not do its job.

A `Pass` carries exactly what `produces` declares. Here the evidence declares `tests` but
forgets to return it:

```python
from pathlib import Path
from xml.etree import ElementTree

from jpipe_runner import Fail, Outcome, Pass, evidence, strategy


@evidence("release:e1", observes={"report": "build/junit.xml"}, produces=["failures", "tests"])
def the_test_suite_ran(report: Path) -> Outcome:
    suite = ElementTree.parse(report).getroot()
    return Pass(failures=int(suite.get("failures", "0")))


@strategy("release:s", consumes=["failures", "tests"])
def every_test_passed(failures: int, tests: int) -> Outcome:
    if tests > 0 and failures == 0:
        return Pass()
    return Fail(f"{failures} of {tests} tests failed")
```

The evidence fails, and the strategy, which could not be given `tests`, is skipped:

```
R04E error [release:e1]: steps.the_test_suite_ran returned Pass without 'tests', which it declares it produces
  fix: Return Pass(tests=...), or remove 'tests' from produces=[...].
```

## Binding: how an id designates an element

The ids a step is given are matched against the ids of the model's elements, as the jPipe
compiler exports them (`release:e1` for `e1` in `justification release`). An id designates
an element by the first of these rules that matches
([ADR-0007](adr/0007-binding-resolution.md)):

1. **Exact:** it is the element's id, or one of its aliases.
2. **Qualified:** it is `<justification name>:<id>`, and `<id>` is exact.
3. **Suffix:** it is a strictly shorter tail of the element's id or of an alias, cut at
   `:`.

For an element `rigor:r17:e_metric`:

| Id in the step | Designates it? | |
|---|---|---|
| `rigor:r17:e_metric` | yes | exact |
| `r17:e_metric`, `e_metric` | yes | a tail, cut at `:` |
| `metric` | no | part of a segment |
| `r17` | no | not a tail |

An exact match always wins: if another element's id is exactly `e_metric`, then
`e_metric` designates that one. A tail shared by two elements designates neither, and is
reported (`V01E`): use a longer id.

### One element, one function

Binding is one to one, and every problem is reported at once:

| Code | Problem |
|---|---|
| `V01E` | an id designates several elements |
| `V02E` | an element is implemented by several functions |
| `V03E` | a function's ids designate several elements |

An id that designates no element is not a problem: one step library may serve several
models, and a step none of whose ids designates an element of the model is left out of
the run ([ADR-0041](adr/0041-a-step-library-may-implement-more-than-the-model.md)). `-v`
logs each such id. A typo in the id of an evidence or a strategy is still found, as the
element left without a step (`V04E`).

A step may be given **several ids for the same element**. This is what composition
produces: when models are merged, an element keeps the ids it had in each source, as
aliases, and the compiler writes all of them on its step.

```python
from pathlib import Path

from jpipe_runner import Outcome, Pass, evidence


@evidence(
    "rigor:r17:e_metric",
    "rigor:r18:e",
    observes={"metrics": "reports/metrics.csv"},
    produces=["metrics_reported"],
)
def report_metrics(metrics: Path) -> Outcome:
    return Pass(metrics_reported=metrics.stat().st_size > 0)
```

A function **cannot implement several elements**. Two elements are two claims, and each
has its own step; when they are checked the same way, share the code, not the step:

```python
from pathlib import Path

from jpipe_runner import Outcome, Pass, evidence


def _line_count(file: Path) -> int:
    return len(file.read_text(encoding="utf-8").splitlines())


@evidence("release:e1", observes={"log": "build/tests.log"}, produces=["test_log_lines"])
def the_test_log_is_written(log: Path) -> Outcome:
    return Pass(test_log_lines=_line_count(log))


@evidence("release:e2", observes={"changelog": "CHANGELOG.md"}, produces=["changelog_lines"])
def the_changelog_is_written(changelog: Path) -> Outcome:
    return Pass(changelog_lines=_line_count(changelog))
```

### When the model is composed

Write a step library against the model you have. If that model is later composed with
others, the library keeps binding:

- **`assemble` prefixes the ids** with the composed model's name: `tested:e` becomes
  `ready:tested:e`. The old id is a tail of the new one.
- **`refine` merges the hook into a sub-conclusion** that keeps the hook's id as an alias.
  An `@evidence("draft:tests")` written against the draft still binds, now to an element that
  is argued in full below it. It runs after that sub-argument, as an independent
  cross-check of the same claim, and validation reports the change of kind as a warning
  (`V06W`), not an error ([ADR-0036](adr/0036-a-step-runs-on-the-kind-it-was-written-for.md)).
  The compiler records that the element was the evidence `draft:tests` in `draft`, among
  its origins, and only an id that designates such an origin, with the step's kind, is
  excused: `@evidence("readiness:hook")`, written against the composed model, is an error
  (`V05E`). The origins are in the JSON of jPipe 4.0.0 and later; recompile a model
  composed by an older jPipe.
- The refinement's conclusion is aliased onto the same element. Binding both the hook's id
  and the refinement's conclusion is two functions for one element: `V02E`.

The libraries of the source models then run together, in one run: see
[Libraries written for separate models](#libraries-written-for-separate-models) for what
that changes.

## Libraries written for separate models

When models are composed, the step libraries written against each source model run
together, against the composed model, in one run. Their ids keep binding (see
[When the model is composed](#when-the-model-is-composed)), but what was separate is now
shared, and a library may need a change for it. The
[`assembled`](../tests/e2e/scenarios/assembled/),
[`unified`](../tests/e2e/scenarios/unified/) and
[`shared_names`](../tests/e2e/scenarios/shared_names/) scenarios run such libraries.

### A variable comes from the step's own supporters

A step receives a value only from a step that supports it, directly or not: it runs after
its supporters, and is skipped if one of them does not pass. So a consumed variable is
looked for among the consumer's supporters, not across the model
([ADR-0031](adr/0031-variables-resolve-among-supporters.md)). Libraries written apart can
therefore use the same name: in the [`shared_names`](../tests/e2e/scenarios/shared_names/)
scenario, the evidence of `tested_steps.py` and that of `documented_steps.py` both produce
`coverage`, and the strategy above each receives its own.

A step above both sub-arguments, such as the strategy `assemble` adds, sees both values.
The runner does not guess which one it means, nor picks the nearer:

```
V13E error [readiness:assembleStrategy]: readiness_steps.both_coverages_clear_the_release_bar consumes 'coverage', which 2 of its supporters produce: 'readiness:tested:coverage', 'readiness:documented:coverage'
  fix: Name the one it means, keeping the other entries of consumes: "coverage": Produced("coverage", by="readiness:tested:coverage").
```

Name the part of the argument each value comes from. `consumes` then maps each parameter
to what it receives: a variable name, or `Produced(variable, by=id)`, where `by`
designates an element as a step's ids do ([Binding](#binding-how-an-id-designates-an-element)).
It may designate the producer itself, or an element it supports, such as the conclusion
of the sub-argument the value comes from, which spares the integrator from knowing which
step inside it produces the value. Two parameters may receive the same variable this way:

```python
from jpipe_runner import Fail, Outcome, Pass, Produced, strategy

RELEASE_BAR = 80.0


@strategy(
    "readiness:assembleStrategy",
    consumes={
        "tests": Produced("coverage", by="tested:tested"),
        "docs": Produced("coverage", by="documented:documented"),
    },
)
def both_coverages_clear_the_release_bar(tests: float, docs: float) -> Outcome:
    """[strategy] Both coverages clear the release bar"""
    if min(tests, docs) > RELEASE_BAR:
        return Pass()
    return Fail(f"coverage is {tests}% for the tests and {docs}% for the documentation")
```

The JSON report says where each parameter's value came from, in each element's `inputs`
([The JSON report](report-schema.md#elements)), and the diagram draws one node per value,
each linked to the steps that receive it.

### A step that serves several models

A step library may implement more than one model: a step gives one id for each, and in a
model the ids it does not have are left out
([ADR-0041](adr/0041-a-step-library-may-implement-more-than-the-model.md)). Its `by` does
the same: give it one id for each model, as a tuple
([ADR-0042](adr/0042-a-by-names-a-source-in-each-model.md)). An id that both models have,
such as a tail, needs no tuple:

```python
@strategy(
    "release:gate",
    "service:gate",
    consumes={
        "tests": Produced("coverage", by="unit"),
        "docs": Produced("coverage", by=("release:docs", "service:api_docs")),
    },
)
def both_coverages_clear_the_bar(tests: float, docs: float) -> Outcome:
    """[strategy] Both coverages clear the bar"""
    if min(tests, docs) > RELEASE_BAR:
        return Pass()
    return Fail(f"coverage is {tests}% for the tests and {docs}% for the documentation")
```

In each model, the ids of `by` that designate no element are left out, and the others must
designate one element: none of them is `V08E`, an id that designates several elements
`V09E`, and ids that designate different elements `V17E`.

### Step libraries with the same file name

Each step library is imported as the module named after its file
([ADR-0020](adr/0020-importing-step-libraries.md)): `steps.py` is the module `steps`, and
reports name its steps `steps.the_test_suite_passes`. Step libraries written apart, for
separate models, are often all called `steps.py`. When several have the same file name,
each is named after its file and the end of its directory that tells them apart
([ADR-0043](adr/0043-step-libraries-of-one-file-name-are-named-after-their-directories.md)):

| Step library | Module |
|---|---|
| `tested/steps.py` | `tested_steps` |
| `documented/steps.py` | `documented_steps` |
| `release.py` | `release` |

A step library whose file name is unique keeps its name. The others are not the module
`steps` any more: one that imports another by that name, `import steps`, fails to import
(`I02E`). Import it by its module's name, or give the files names of their own.

### `assemble` adds a strategy that no library implements

`assemble` puts a strategy, `assembleStrategy`, and a conclusion, `assembleConclusion`,
above the conclusions of the models it assembles, which become sub-conclusions. No
source library can implement that strategy, since no source model has it, and every
strategy needs a step:

```
V04E error [readiness:assembleStrategy]: the strategy 'All release gates pass' has no step, so nothing checks it
  fix: Write its step: @strategy("readiness:assembleStrategy").
```

Write it in a library of its own, against the composed model. It judges what the
assembled arguments establish together, and it may consume what either source library
produces, since both arguments are below it:

```python
from jpipe_runner import Fail, Outcome, Pass, strategy

RELEASE = "2.0"


@strategy("readiness:assembleStrategy", consumes=["documented_release"])
def all_release_gates_pass(documented_release: str) -> Outcome:
    """[strategy] All release gates pass"""
    if documented_release == RELEASE:
        return Pass()
    return Fail(f"the changelog documents release {documented_release}, not {RELEASE}")
```

### A cross-check carries the data, not the sub-argument

After `refine`, the hook is a sub-conclusion argued in full below it, and the step written
for the old evidence still binds it, as a cross-check. The strategy above the hook still
consumes what that step produces: the argument below the hook contributes its status,
not the values the strategy reads. So keep the old step bound. Removing it, because the
sub-argument now establishes the claim, leaves the strategy without its input:

```
V11E error [readiness:draft:gates]: draft_steps.all_release_gates_pass consumes 'tests_pass', which no step produces
  fix: Produce 'tests_pass' in a step that supports this one.
```

The reverse happens too. When a merged element is bound to a step from one library, a
strategy above it from another library may ignore a value that step produces, which its
own library could not know of. Validation warns about it (`V15W`). Consume the value if
the strategy should judge it; otherwise, the warning changes nothing:

```
V15W warning [release:argued:docs]: argued_steps.the_changelog_and_api_docs_are_current ignores 'code_tested', which its supporter 'release:unified_0' produces
  fix: Consume 'code_tested' in this strategy.
```

## Validation: checking the library against the model

Before running any step, the runner checks the library against the model, and reports
every problem at once. An error stops the run: no step executes. A warning is reported,
and the run continues. [`rules.md`](rules.md) describes every check; in short:

- every evidence and every strategy has a step (`V04E`), and ids bind one to one
  (`V01E`, `V02E`, `V03E`);
- a step's decorator is its element's kind (`V05E`), unless composition changed the
  element's kind and the step was written for the element it came from (`V06W`, a
  warning);
- every consumed variable is produced by a step that supports its consumer, directly or
  not (`V11E`, `V12E`): a step runs only after its supporters pass, so a value from
  another branch might never exist; and by one only (`V13E`), unless the step names the
  part of the argument it comes from, with `Produced(variable, by=id)`;
- an evidence produces a value another step consumes (`V10E`); a strategy consumes what
  its supporters produce for other steps (`V15W`, a warning), and a produced value is
  consumed somewhere (`V14W`, a warning);
- a step reads every value it consumes and every artifact it observes (`V16W`, a
  warning).

## Coming from v3

v3 step libraries, and those generated by jPipe 2.5.0 and earlier, need porting: importing
`jpipe_runner.framework` raises an `ImportError` that says what replaced it.
[`migration-v3-v4.md`](migration-v3-v4.md) takes a v3 library to v4, change by change.
