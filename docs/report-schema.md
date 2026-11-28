# The JSON report

The JSON report is what a run concluded, for programs: a CI pipeline, the
[GitHub Action](https://github.com/jpipe-mcscert/jpipe-ci-actions), a script. It is a versioned contract
([ADR-0011](adr/0011-json-report-is-the-machine-readable-contract.md)), described by a JSON
Schema that ships in the package,
[`jpipe_runner/schema/report.schema.json`](../src/jpipe_runner/schema/report.schema.json).
The `jpipe-runner` command prints it with `--json`, and writes it to a file with
`--report PATH` ([`cli.md`](cli.md)).

The report is about what was validated: which claims hold, which steps judged them, what
the steps declared they read and produce, and what they actually observed. Its terms,
[status](concepts.md#status), [verdict](concepts.md#verdict),
[diagnostic](concepts.md#diagnostic) and the others, are defined in
[`concepts.md`](concepts.md). The text report
a terminal shows is for people, and its layout may change in any release; read this one
instead.

## Versioning

`schema_version` is the first field, `"3.0"`. Within a major version, a minor version only
adds optional fields: **ignore the fields you do not know**, and do not count on one that
an earlier minor version lacks. Renaming or removing a field, or changing what one means,
is a new major version.

| Version | Runner | Changed |
|---|---|---|
| 1.0 | 4.0.0 | |
| 2.0 | 4.1.0 | added an element's `sources`, `inputs` and `observations`, and `declared`, `value` and `read` on each of its [artifacts](#artifacts); removed `dataflow`, as the runner draws one diagram, the dataflow, whose path is `diagram` |
| 2.1 | 4.5.0 | added `selection`, an element's `reused` and `library_sha256`, and a produced value's `type` when JSON reads it back as another, for [incremental runs](#incremental-runs) |
| 3.0 | 4.6.0 | a diagnostic's `code` says its phase and its severity, such as `V04E`, instead of `JPnnn`: [`rules.md`](rules.md#codes-before-460) gives the codes that replaced each |

`jpipe-runner impact` and `jpipe-runner status` read a report of version 1.x or 2.x as
well: the one field 2.0 removed, and the codes 3.0 changed, are ones they never read, so a
report saved by an earlier runner still works. An [incremental run](#incremental-runs)
does not reuse one: it would replay its diagnostics, with the former codes, so every
element runs again, and its `selection` says why.

The schema is strict: it lists every field the runner writes, so the runner cannot add one
without documenting it.

## Incremental runs

`jpipe-runner --incremental REPORT` runs again only what changed since the run of
`REPORT`, its baseline, and takes every other element from it, as decided there
([`cli.md`](cli.md#incremental-runs),
[ADR-0039](adr/0039-an-incremental-run-reruns-what-changed.md)). Its report is complete,
as a full run's: every element, with its status, what it observed and produced, and its
diagnostics, so that it can be the baseline of the next run, and the verdict is the whole
argument's. Two fields say what was reused:

- each element's `reused`, true when it was taken from the baseline;
- `selection`, with `baseline`, the report as the command line named it, and `rerun`, each
  element that ran again, by id, in topological order, with why:
  `"mock/CHANGELOG.md changed"`, `"its step's library changed"`,
  `"release:e2 runs again"`, `"it failed in the baseline"`, or, when every element ran
  again, `"there is no baseline"`.

A full run has `selection` null, and no element reused.

## Determinism

Two runs over the same files give the same report, byte for byte. It holds no time,
duration or host name; every path is relative to the directory the runner runs in, with `/`
as separator; and fields come in a fixed order. The one exception is a produced value whose
own `repr` changes from run to run, such as one that prints the time. A report can be
committed, compared with `diff`, or archived with the artifacts it lists.

## The report

| Field | Type | |
|---|---|---|
| `schema_version` | string | `"3.0"` |
| `justification` | string or null | the justification's name; null if the model was refused before it could be read |
| `verdict` | `pass`, `fail`, `skip`, `invalid` or `valid` | `fail` if an element failed; `skip` if none failed and one was skipped; `pass` if every element passed; `invalid` if nothing ran; `valid` if a dry run found nothing wrong |
| `strict` | boolean | whether the run was strict: validation counted warnings as errors, and the command line failed a skipped verdict (`--strict`) |
| `summary` | object | see [Summary](#summary) |
| `elements` | array | every element of the justification, each after the elements that support it; see [Elements](#elements) |
| `diagnostics` | array | every problem found: validation's, then each element's, in topological order; see [Diagnostics](#diagnostics) |
| `diagram` | string or null | the path of the diagram drawn for the run, its dataflow, if one was |
| `selection` | object or null | what an incremental run ran again, and why; null for a full run. See [Incremental runs](#incremental-runs) |

**Every way a run ends has a report**, but for a file that cannot be read at all, such
as a missing justification, which is an error on stderr ([`cli.md`](cli.md#exit-codes)).
When nothing ran, the verdict is `invalid` and the diagnostics say why:

| What stopped the run | `justification` | `elements` | Codes |
|---|---|---|---|
| the model was refused | null | empty | `L01E` to `L04E`, `L06E` |
| a step library could not be imported | the name | every element, unbound, `status` null | `I01E` to `I03E` |
| validation reported an error | the name | every element, with its step, `status` null | see [`rules.md`](rules.md) |

**A dry run** validates the step library and calls no step. When validation reports no
error, its verdict is `valid`, and every element is listed with its step and what that
step declares, with `status` null; the diagnostics are validation's warnings. When
validation reports an error, it is `invalid`, as any other run would be.

The path of `diagram` is relative to the directory the runner runs in, when the diagram
was drawn under it.

## Elements

| Field | Type | |
|---|---|---|
| `id` | string | the element's id, as the compiler exports it |
| `label` | string | |
| `kind` | `evidence`, `strategy`, `sub-conclusion` or `conclusion` | its kind in this model: composition may have changed it |
| `aliases` | array of ids | the ids of the elements that composition merged into this one |
| `supports` | array of ids | the elements it supports |
| `status` | `pass`, `fail`, `skip` or null | null when nothing ran |
| `reason` | string or null | why it did not pass: its step's reason, the problem found, or the elements that stopped it |
| `blocked_by` | array of ids | the elements upstream that stopped it, failed or skipped on their own account; empty unless it was skipped because of them |
| `ran` | boolean | whether its step was called; for an element reused, in the run that decided it |
| `reused` | boolean | whether an incremental run took it from its baseline, as decided there, rather than run it again |
| `bound_to` | string or null | its step, `module.function`; null if it has none |
| `bound_by` | array of strings | the step's ids that designate this element, as the step names them |
| `library_sha256` | string or null | the SHA-256 of the files that declare its step, read when the library was imported, one after the other, each once: the library that exposes the step, the file its decorator is applied in, and the one that defines its function; for a step declared in its library, that file's SHA-256. Null if it is unbound, or its step has no file. An incremental run runs a step again when it differs |
| `observes` | array of strings | the files, as globs, that what its step observes depends on: a change to one reaches the element. A wildcard in the name of a directory the runner put in front of a declared path is escaped: `app/[[]slug]/*.md` |
| `sources` | array of strings | everything its step declares it observes: a path or a glob, escaped as in `observes`, a file and a JSON Pointer (`package.json#/version`), an environment variable (`env:CI`) |
| `consumes`, `produces` | arrays of strings | the variables its step declares, each once |
| `inputs` | object | what each parameter of its step receives, by parameter: its `variable`, and `produced_by`, the id of the element whose step produced it, among the element's supporters, or null when it resolves to no single one ([ADR-0031](adr/0031-variables-resolve-among-supporters.md)) |
| `produced` | object | the values its step produced, by variable; see [Produced values](#produced-values) |
| `artifacts` | array | the files its step observed; see [Artifacts](#artifacts) |
| `observations` | array | what its step observed that is not a file; see [Observations](#observations) |

On a composed model, `aliases` and `bound_by` answer the first question a surprising
binding raises: where did this element come from, and which of its ids did my step name?

## Produced values

Each produced value is an object, in one of two forms:

- `{"value": ...}` when the value is JSON as it is: null, a boolean, a number, a string, or
  a list or a mapping with string keys of such values. When JSON reads it back as another
  type, such as a tuple as a list, an enum as its value, or a subclass of `str` as a `str`,
  `type` names its own type, as below: `{"value": [1, 2], "type": "tuple"}` (since 2.1).
  It is there too when only what the value holds is read back otherwise, such as a tuple
  in a list: `{"value": [[1, 2]], "type": "list"}`. An [incremental run](#incremental-runs) cannot pass such a value on, and
  runs its producer again;
- `{"repr": ..., "type": ...}` otherwise, such as a `Path`, a `datetime`, a set, an object,
  or a float that is not finite. `repr` is Python's `repr()` of the value, made the same on
  every run: a path under the directory the runner runs in is shown relative to it, the
  items of a set are sorted, and an object's address is left out, at any depth. It is cut
  at 1,000 characters. `type` is the value's type, qualified by its module unless it is a
  built-in. A `repr` is for people: do not parse it.

A value is recorded as it was when its step returned: a step that changes a value it
consumes does not change what the report says was produced. A value that cannot be copied,
such as a lock or an open file, is recorded then as its `repr` and type, so the report, and
the [event](events.md#elementdecided) that previews it, say what it was when produced
([ADR-0033](adr/0033-a-value-is-recorded-as-it-was-seen.md)).

So `.produced.tests_pass.value` reads a value whatever it is, the presence of `repr`
says that it could not be written as JSON, and the presence of `type` says that JSON does
not give it back as it was.

## Artifacts

Each file an evidence observed, recorded just before its step was called
([ADR-0019](adr/0019-evidence-observes-files.md)):

| Field | Type | |
|---|---|---|
| `path` | string | the file; for a glob, one entry per file it matched |
| `declared` | string | the one of the element's `sources` that designates the file; absent before 2.0 |
| `value` | [value](#produced-values) | the value observed in the file, when what was observed is a value in it (`JsonValue`); absent otherwise |
| `reachable` | boolean | whether the file could be read, and the `value` in it found |
| `sha256` | string or null | the SHA-256 of its content, as `sha256sum` prints it; null if unreachable |
| `size` | integer or null | its size in bytes; null if unreachable |
| `read` | object | `sha256` and `size`, as above, of a file that was read and is unreachable all the same, because what was observed in it was not found, such as a JSON Pointer that designates nothing; absent otherwise |

An unreachable artifact is listed, and the report's diagnostics include its `R01E`, or its
`R06E` when an observable of the step library is broken, about that element. `jpipe-runner status` compares a file that has a `read` as it compares a
reachable one, by its SHA-256. A glob that matched nothing is listed once, under its pattern: its `path` is its
`declared`. A file that several of the `sources` designate is listed once under each. An element whose step was not
called observed nothing, and its `artifacts` is empty; what its step would have observed
is in `observes`.

## Observations

What an evidence observed that is not a file, such as an environment variable, recorded
just before its step was called ([`observables.md`](observables.md),
[ADR-0028](adr/0028-observables-and-file-relative-paths.md)):

| Field | Type | |
|---|---|---|
| `declared` | string | the one of the element's `sources` that designates it, such as `env:CI` |
| `variable` | string or null | the environment variable it is the value of; null if it is not one |
| `reachable` | boolean | whether it could be observed |
| `hidden` | boolean | whether what was observed is kept out of the report |
| `sha256` | string or null | the SHA-256 of the value written as JSON; null if it was not reached, or is hidden |
| `value` | [value](#produced-values) or null | the value observed; null if it was not reached, or is hidden |

Everything observed is recorded: a reachable observation has a `sha256`, or is `hidden`.
An environment variable is hidden unless its step says `Env("CI", display=True)`: the
report then says only that it was observed. `jpipe-runner status` reads a `variable`
again and compares it; it cannot confirm a report that holds a hidden observation, or one
that is neither a file nor a variable, and says that a new run is needed.

## Diagnostics

| Field | Type | |
|---|---|---|
| `code` | string | `PnnS`, which never changes meaning: its phase (`L`, `I`, `V` or `R`), its number, and the severity it is declared with (`E` or `W`), which a strict run may raise. [`rules.md`](rules.md) lists them all |
| `severity` | `error`, `warning` or `info` | no code reports `info` yet: it is reserved |
| `element` | string or null | the id of the element it is about, if it is about one |
| `message` | string | written for people: it may be reworded in any release |
| `fix` | string or null | what to do about it |
| `traceback` | object or null | the exception behind an `R02E` (a step raised), an `I02E` (a library failed to import) or an `I03E` (a declaration the authoring API refused) |

Validation's diagnostics come first, warnings included, then those of each element, in
topological order, whatever the number of jobs. A strict run reports validation's warnings as errors, and says so in `strict`.

A traceback keeps the frames of the step's or the library's own code, from the outermost
call to where the exception was raised. It is structured rather than Python's text, so that
it reads the same on every Python version:

| Field | Type | |
|---|---|---|
| `exception` | string | its type, qualified by its module unless it is a built-in |
| `message` | string | |
| `frames` | array | each `{"file", "line", "function", "code"}`, with `file` relative to where the runner runs when it is under it |
| `cause` | traceback or null | the exception it was raised from, or while handling |

## Summary

| Field | |
|---|---|
| `elements` | the number of elements |
| `pass`, `fail`, `skip`, `not_run` | how many elements ended so; they add up to `elements` |
| `errors`, `warnings` | how many diagnostics have that severity |

## Examples

The release example of [`end-to-end.md`](end-to-end.md), when the test report records two
failures:

```json
{
  "schema_version": "3.0",
  "justification": "release",
  "verdict": "fail",
  "strict": false,
  "summary": {
    "elements": 4,
    "pass": 1,
    "fail": 1,
    "skip": 2,
    "not_run": 0,
    "errors": 0,
    "warnings": 0
  },
  "elements": [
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
    },
    {
      "id": "release:e2",
      "label": "The changelog is up to date",
      "kind": "evidence",
      "aliases": [],
      "supports": [
        "release:s"
      ],
      "status": "pass",
      "reason": null,
      "blocked_by": [],
      "ran": true,
      "reused": false,
      "bound_to": "steps.the_changelog_is_up_to_date",
      "bound_by": [
        "release:e2"
      ],
      "library_sha256": "5adc748170474a86f844f3a3c351999cf1aaacd5da0b8ab98241bd89bea5ff7b",
      "observes": [
        "mock/CHANGELOG.md"
      ],
      "sources": [
        "mock/CHANGELOG.md"
      ],
      "consumes": [],
      "inputs": {},
      "produces": [
        "changelog_ok"
      ],
      "produced": {
        "changelog_ok": {
          "value": true
        }
      },
      "artifacts": [
        {
          "path": "mock/CHANGELOG.md",
          "declared": "mock/CHANGELOG.md",
          "reachable": true,
          "sha256": "d526eb4e878a23ef26ae190031b4efd2d58ed66789ac049ea3dbaf74c9df7402",
          "size": 4
        }
      ],
      "observations": []
    },
    {
      "id": "release:s",
      "label": "All release gates pass",
      "kind": "strategy",
      "aliases": [],
      "supports": [
        "release:c"
      ],
      "status": "skip",
      "reason": "not run: release:e1 did not pass",
      "blocked_by": [
        "release:e1"
      ],
      "ran": false,
      "reused": false,
      "bound_to": "steps.all_release_gates_pass",
      "bound_by": [
        "release:s"
      ],
      "library_sha256": "5adc748170474a86f844f3a3c351999cf1aaacd5da0b8ab98241bd89bea5ff7b",
      "observes": [],
      "sources": [],
      "consumes": [
        "tests_pass",
        "changelog_ok"
      ],
      "inputs": {
        "tests_pass": {
          "variable": "tests_pass",
          "produced_by": "release:e1"
        },
        "changelog_ok": {
          "variable": "changelog_ok",
          "produced_by": "release:e2"
        }
      },
      "produces": [],
      "produced": {},
      "artifacts": [],
      "observations": []
    },
    {
      "id": "release:c",
      "label": "Version 2.0 is ready to ship",
      "kind": "conclusion",
      "aliases": [],
      "supports": [],
      "status": "skip",
      "reason": "not run: release:e1 did not pass",
      "blocked_by": [
        "release:e1"
      ],
      "ran": false,
      "reused": false,
      "bound_to": null,
      "bound_by": [],
      "library_sha256": null,
      "observes": [],
      "sources": [],
      "consumes": [],
      "inputs": {},
      "produces": [],
      "produced": {},
      "artifacts": [],
      "observations": []
    }
  ],
  "diagnostics": [],
  "diagram": null,
  "selection": null
}
```

A step that raises (the `exception_handling` scenario):

```json
{
  "schema_version": "3.0",
  "justification": "error_prone",
  "verdict": "fail",
  "strict": false,
  "summary": {
    "elements": 2,
    "pass": 0,
    "fail": 1,
    "skip": 1,
    "not_run": 0,
    "errors": 1,
    "warnings": 0
  },
  "elements": [
    {
      "id": "S1",
      "label": "Divide by number",
      "kind": "strategy",
      "aliases": [],
      "supports": [
        "C1"
      ],
      "status": "fail",
      "reason": "the step raised ZeroDivisionError at steps.py, line 17: division by zero",
      "blocked_by": [],
      "ran": true,
      "reused": false,
      "bound_to": "steps.divide_by_number",
      "bound_by": [
        "S1"
      ],
      "library_sha256": "54926ab1396d72d45a3e471767915c9b6c0fb37b785d7171bdc708698751ea13",
      "observes": [],
      "sources": [],
      "consumes": [],
      "inputs": {},
      "produces": [
        "result"
      ],
      "produced": {},
      "artifacts": [],
      "observations": []
    },
    {
      "id": "C1",
      "label": "Validate division result",
      "kind": "conclusion",
      "aliases": [],
      "supports": [],
      "status": "skip",
      "reason": "not run: S1 did not pass",
      "blocked_by": [
        "S1"
      ],
      "ran": false,
      "reused": false,
      "bound_to": "steps.validate_division_result",
      "bound_by": [
        "C1"
      ],
      "library_sha256": "54926ab1396d72d45a3e471767915c9b6c0fb37b785d7171bdc708698751ea13",
      "observes": [],
      "sources": [],
      "consumes": [
        "result"
      ],
      "inputs": {
        "result": {
          "variable": "result",
          "produced_by": "S1"
        }
      },
      "produces": [],
      "produced": {},
      "artifacts": [],
      "observations": []
    }
  ],
  "diagnostics": [
    {
      "code": "R02E",
      "severity": "error",
      "element": "S1",
      "message": "the step raised ZeroDivisionError at steps.py, line 17: division by zero",
      "fix": "Return Fail(reason) when the check does not hold: an exception says the step itself is broken.",
      "traceback": {
        "exception": "ZeroDivisionError",
        "message": "division by zero",
        "frames": [
          {
            "file": "steps.py",
            "line": 17,
            "function": "divide_by_number",
            "code": "return Pass(result=NUMERATOR / DENOMINATOR)"
          }
        ],
        "cause": null
      }
    }
  ],
  "diagram": null,
  "selection": null
}
```

A model the loader refuses (the `circular_dependency` scenario):

```json
{
  "schema_version": "3.0",
  "justification": null,
  "verdict": "invalid",
  "strict": false,
  "summary": {
    "elements": 0,
    "pass": 0,
    "fail": 0,
    "skip": 0,
    "not_run": 0,
    "errors": 1,
    "warnings": 0
  },
  "elements": [],
  "diagnostics": [
    {
      "code": "L04E",
      "severity": "error",
      "element": "S1",
      "message": "the relations form a cycle: 'S1' -> 'S2' -> 'S1'",
      "fix": "An element cannot support itself, even indirectly: remove one of these relations.",
      "traceback": null
    }
  ],
  "diagram": null,
  "selection": null
}
```
