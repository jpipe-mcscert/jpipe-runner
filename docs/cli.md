# The command line

`jpipe-runner` runs a justification: it reads the model the jPipe compiler wrote, imports
the Python step libraries that implement its evidence and its reasoning, checks that they
fit the model, calls them, and reports the verdict. This page describes every option and
every exit code. [`tutorial.md`](tutorial.md) walks through a first run,
[`end-to-end.md`](end-to-end.md) follows one example from the argument to its verdict,
[`authoring.md`](authoring.md) explains how to write a step library, and
[`concepts.md`](concepts.md) defines the words these pages use.

```
jpipe-runner -l/--library PATH|GLOB [-l …]... [-p/--python-path DIR]...
             [--json] [--report PATH] [--events PATH] [--diagram PATH]
             [--strict] [--dry-run] [--jobs N] [--incremental REPORT]
             [--colour {auto,always,never}]
             [-v | -vv | -q] [--version]  JUSTIFICATION
jpipe-runner impact -l … [-p …]... (--changed PATH [--changed …]... | --since REF) JUSTIFICATION
jpipe-runner status REPORT
```

`python -m jpipe_runner` is the same command. `impact` and `status` are subcommands, and
come first: [impact analysis](#impact-analysis) lists what changed files reach in the
argument, and [staleness](#staleness) what has changed since a run, without running any
step. A justification file named `impact` or `status` is written with `./` before it:
`./impact`, `./status`.

## A run

Run it in the directory the evidence observes its files from: the paths a step library
declares, and those the report shows, are relative to it. Here, the
[release example](end-to-end.md):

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

## Options

| Option | |
|---|---|
| `JUSTIFICATION` | The justification: the JSON file the jPipe compiler writes (`jpipe process -f JSON`). A `.jd` file is its source, and is refused with a fix that says to compile it. |
| `-l PATH`, `--library PATH` | A step library: a Python file, or a glob of files, quoted so that the shell leaves it alone (`--library 'checks/*.py'`, with `**` for any depth). Required; repeat it for several. A library is imported as the module named after its file. |
| `-p DIR`, `--python-path DIR` | A directory the step libraries import modules from, such as the one that holds a helper module; repeat it for several. Nothing else is importable: pass `-p .` to import modules from the working directory. |
| `--strict` | Count validation's warnings as errors, and fail a skipped justification (exit 1). |
| `--dry-run` | Validate the step libraries against the justification, and call no step: the verdict is `valid`, or `invalid`. |
| `--jobs N` | Run up to `N` steps at a time, each on a thread of its own, when the argument does not order them; `auto` runs one per CPU. The default, `1`, runs one step at a time, in model order. The report is the same: see [running steps together](#running-steps-together). |
| `--incremental REPORT` | Run again only what changed since the run `REPORT`, the JSON report of an earlier run, records, and take the rest from it: see [incremental runs](#incremental-runs). If `REPORT` does not exist, run everything. |
| `--json` | Print the JSON report on stdout, instead of the text report. |
| `--report PATH` | Write the JSON report to `PATH`, whatever stdout shows. |
| `--events PATH` | Write the run's events to `PATH` as the run goes, one JSON object per line, for a program that shows the run while it runs: see [`events.md`](events.md). |
| `--diagram PATH` | Draw the dataflow, with the run over it, to `PATH`: the justification, and the files and variables its steps declare. |
| `--colour WHEN` | Colour the text report: `auto` (the default) on a terminal unless `NO_COLOR` is set, `always`, or `never`. |
| `-v`, `--verbose` | Log what the run does, on stderr; `-vv` logs details. |
| `-q`, `--quiet` | Log errors only. |
| `--version` | Print the version. |
| `-h`, `--help` | Print the options. |

## Outputs

**stdout carries the report, and nothing else.** By default it is the text report, for
the person at the terminal: one line per element, supporters first, then the diagnostics,
the summary and the verdict. Its layout may change in any release. With `--json`, it is
the JSON report instead, the contract for programs, described in
[`report-schema.md`](report-schema.md). `--report PATH` writes the JSON report to a file
as well, so that one run gives the text to a person and the JSON to a program.

**The events** let a program follow a run while it runs, as the IDE does: `--events PATH`
writes one JSON object per line to `PATH` as the run goes, each flushed as it is written.
A line says that validation ended, that a step is about to be called, or that an element
is decided, as the report will show it; the last says the run ended, and where its report
is. The report stays the authority. [`events.md`](events.md) describes every event
([ADR-0030](adr/0030-a-run-streams-its-events.md)). A file that cannot be opened stops the
command before anything runs, with exit code 4; one that cannot be written to while the run
goes on lets it end, and its exit code is 4.

**The diagram** is the run's dataflow
([ADR-0029](adr/0029-the-runner-draws-the-dataflow.md)): the justification, in the jPipe
compiler's notation, with the files each evidence observes and the variables the steps
produce and consume, and the run's statuses over its elements. A support is not drawn when
a variable already links its two ends: the variable shows it, and its edges take the colour
of its producer's status when it failed or was skipped, as the support would
([ADR-0034](adr/0034-a-failure-s-path-through-a-variable-takes-its-status.md)). A justification that
implements a template is drawn as the compiler draws it: each template a cluster, each
`@support` a dotted placeholder linked to the element that fills it, and the template's
supports drawn from the placeholders, even when a variable links their ends. The
justification must be compiled by jPipe 4.0.0 or later, which writes the template chain to
its JSON; an older one draws the argument flat, as does one whose chain names an element
it does not have, with a warning
([`L05W`](rules.md#codes-reported-outside-validation)). The suffix of the file is its
format: `dot`, `gif`, `jpeg`, `jpg`, `pdf`, `png` or `svg`. Every format but `dot`
needs Graphviz's `dot` command. The report records where the diagram was written, and the
text report says so above the verdict. A status never moves a node: the elements and files
are where a dry run puts them. With `--events`, a run that calls its steps also draws its
diagram before the first step, without statuses, in a temporary SVG file it deletes once
the run has ended, and says so in an event, for a program that colours it as the run goes
([`events.md`](events.md#diagramdrawn)); the `--diagram` file holds only the run's own
diagram. What an evidence observes is drawn in the shape of its kind, a file as a tab, a
glob as a folder, a value in a JSON file as a component, an environment variable as a
house ([`observables.md`](observables.md#how-the-diagram-draws-them)), and marked ✔ once
observed, or ⚠ when it could not be. A variable has no mark: whether one lacks a producer
or a consumer is known before the run, and it is then drawn in vermillion.

**Outputs are checked before anything runs.** An output whose suffix is not a format, that
is a directory, that two options would both write, or that the run reads, the
justification or a step library, is a usage error, and so nothing runs:

```console
$ jpipe-runner --library steps.py --diagram release.png --report release.png justification.json
usage: jpipe-runner [-h] -l PATH [-p DIR] [--strict] [--dry-run] [--jobs N]
                    [--incremental REPORT] [--json] [--report PATH]
                    [--events PATH] [--diagram PATH]
                    [--colour {auto,always,never}] [-v | -q] [--version]
                    JUSTIFICATION
jpipe-runner: error: --report and --diagram both write release.png
$ echo $?
2
```

**An output never overwrites what the run observes.** Once the step libraries are imported,
before validation and before any step, an output that names a file a step of the
justification observes is a usage error too: a file it names, one its glob matches, even if
the output does not exist yet, the file of a `JsonValue`, a path a library's observable
depends on, or a link to one of those. The file is left as it was, and an events file the
run created is removed
([ADR-0035](adr/0035-an-output-never-overwrites-what-the-run-observes.md)):

```console
$ jpipe-runner --library steps.py --events mock/junit.xml justification.json
usage: jpipe-runner [-h] -l PATH [-p DIR] [--strict] [--dry-run] [--jobs N]
                    [--incremental REPORT] [--json] [--report PATH]
                    [--events PATH] [--diagram PATH]
                    [--colour {auto,always,never}] [-v | -q] [--version]
                    JUSTIFICATION
jpipe-runner: error: --events mock/junit.xml: mock/junit.xml, which steps.the_test_suite_passes observes
$ echo $?
2
```

A diagram that needs Graphviz when it is not installed stops the command before any step
runs, with exit code 4: draw a `.dot` file instead, or install Graphviz.

**stderr carries everything else**: the logs, the errors, and the usage when the command
line is wrong. What the step libraries print, when they are imported and when their steps
run, goes there too, and so does what the programs a step starts write on their stdout.

**Colour.** `--colour auto` colours the text report only on a terminal, and never when
the `NO_COLOR` environment variable is set. GitHub Actions shows colours, but is not a
terminal: use `--colour always` there. `always` and `never` override `NO_COLOR`.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | The justification holds: its verdict is `pass`. Also `skip`, unless `--strict`, and `valid`, for a dry run. |
| 1 | The justification does not hold: an element failed (`fail`), or, with `--strict`, one was skipped. |
| 2 | The command line is wrong: an unknown option, no `--library`, an output that cannot be written. Nothing ran. |
| 3 | Nothing could run (`invalid`): the justification was refused, a step library could not be imported, or validation reported an error. The report says why. |
| 4 | A file could not be read or written: the justification, a step library, a python path, the JSON report, the events or a diagram. |

When a file the command was asked to write cannot be written after the run, the report is
still printed, and the exit code is 4: the verdict is in the report.

A file that cannot be read is reported on stderr, and there is no report, since nothing
ran:

```console
$ jpipe-runner --library steps.py release.json
jpipe-runner: error: release.json: No such file or directory
$ echo $?
4
```

## A dry run

`--dry-run` imports the step libraries and validates them against the justification, but
calls no step, and observes no file. It is how to check a library before the artifacts its
evidence observes exist:

```console
$ jpipe-runner --library steps.py --dry-run justification.json
Justification: release
  Version 2.0 is ready to ship

verdict: valid (a dry run: no step was called)
$ echo $?
0
```

Its JSON report lists every element, with its step and what that step declares, and a
null status. `--dry-run --diagram flow.svg` draws the dataflow the library declares
without running it. A library that does not validate gives `invalid`, and exit code 3, as
any run would.

## Running steps together

By default a run calls one step at a time, in model order. Most evidence steps run
something and wait for it, a test suite, a scanner, a build, and most do not depend on
each other: the argument only says that a strategy comes after the evidence that supports
it. `--jobs N` runs up to `N` such steps at a time, each on a thread of its own, and
`--jobs auto` one per CPU. A step still starts only once every element that supports it is
decided, so the release example's two evidence steps run together, and its strategy after
both:

```console
$ jpipe-runner --library steps.py --jobs 2 justification.json
Justification: release
  Version 2.0 is ready to ship

  ✔ Evidence    The test suite passes         # release:e1
  ✔ Evidence    The changelog is up to date   # release:e2
  ✔ Strategy    All release gates pass        # release:s
  ✔ Conclusion  Version 2.0 is ready to ship  # release:c

4 elements (4 passed)
verdict: pass
```

**The report is the same** whatever the number of jobs: the elements are listed in the
same order, with the same statuses. Only the [events](events.md) show which steps ran
together, since an element's events may come between another's.

**It is for libraries written for it.** A library that relies on model order breaks: if
one step writes a file that an evidence observes, the evidence may run first and fail with
`R01E`, since nothing in an argument can make an evidence wait for another step. So may a
library whose steps change the working directory or the environment. [`authoring.md`](authoring.md#steps-that-run-together) says
what a step must not do to run with `--jobs`.

**Ctrl-C** stops the run: no other step starts, and the command waits for those already
running, which a thread cannot stop, before it exits.

## Incremental runs

A run calls every step, whatever changed since the last one. `--incremental REPORT` runs
again only what changed since the run whose JSON report `REPORT` is, and takes everything
else from that report, the baseline
([ADR-0039](adr/0039-an-incremental-run-reruns-what-changed.md)). Keep the report of a
run, then pass it to the next:

```console
$ jpipe-runner --library steps.py --report base.json justification.json
Justification: release
  Version 2.0 is ready to ship

  ✔ Evidence    The test suite passes         # release:e1
  ✔ Evidence    The changelog is up to date   # release:e2
  ✔ Strategy    All release gates pass        # release:s
  ✔ Conclusion  Version 2.0 is ready to ship  # release:c

4 elements (4 passed)
verdict: pass
$ jpipe-runner --library steps.py --incremental base.json --report base.json justification.json
Justification: release
  Version 2.0 is ready to ship

  ✔ Evidence    The test suite passes         # release:e1 (reused)
  ✔ Evidence    The changelog is up to date   # release:e2 (reused)
  ✔ Strategy    All release gates pass        # release:s (reused)
  ✔ Conclusion  Version 2.0 is ready to ship  # release:c (reused)

4 elements (4 passed)
incremental: nothing changed since base.json, every element reused
verdict: pass
```

Nothing changed here, so no step ran. Had `mock/CHANGELOG.md` changed, the evidence that
observes it, `release:e2`, would have run again, and so would everything above it, the
strategy and the conclusion; `release:e1` would have been reused, and the strategy would
have received the `tests_pass` it produced last time. **The verdict is the whole
argument's**, as a full run's would be, and so is the exit code.

**What runs again** is an element:

- whose step observes a file that changed, vanished, appeared, or that a glob now matches,
  or an environment variable that changed, as [`status`](#staleness) finds them, or
  something the report cannot check again: a hidden value, or one only the library's own
  observable can see;
- whose step library changed: the report records the SHA-256 of the files that declare each
  step, read when the library was imported, so editing a library runs its steps again;
- that failed last time: its failure may not be its step's, such as a network that was
  down, so a failure is never reused;
- whose step declares something else than last time, or is another step;
- above one that runs again, up to the conclusion;
- whose value a step that runs again consumes, when the report cannot pass that value as it
  was produced: it holds a `Path` only as its `repr`, and a tuple as JSON, which reads it
  back as a list. Only a value JSON reads back as it was is passed on.

Everything runs again when the baseline ran no step, is a run of another justification, or
of a model whose elements or relations differ, and when `REPORT` does not exist, so that the
first run of a pipeline needs no special case. A file that is not a JSON report is a usage
error, as is `--incremental` with `--dry-run`.

**The report says what was reused.** Each element has `reused`, and the report's
`selection` lists each element that ran again, and why
([`report-schema.md`](report-schema.md#incremental-runs)). `--report` may name the baseline
itself, which is read before anything runs, so that a pipeline caches one file. An
incremental run is only as good as the declarations: a step that reads a file it does not
declare is reused while that file changes.

## Logging

The logs go to stderr, so that they never mix with the report.

- By default, only warnings and errors: a diagram that is not drawn, a file that cannot be
  read or written.
- `-v` also logs what the run does: the justification loaded, the step libraries imported,
  the Python that runs the steps, each element's status, and each file written.
- `-vv` adds details, each with the name of the module that logged it: the step libraries
  a glob matched, `sys.path` while the steps run, each step called.
- `-q` logs errors only.

## Step libraries that import packages

A step library is imported by the Python that runs `jpipe-runner`, so what it imports must
be installed there:

- **A package** (`import pandas`) comes from the environment `jpipe-runner` is installed
  in. Install `jpipe-runner` in your project's own environment, beside the packages your
  steps use: `pip install jpipe-runner` in its virtualenv, or
  `poetry add --group dev jpipe-runner`, then run `jpipe-runner` (or
  `python -m jpipe_runner`) from that environment. The Homebrew, pipx and Ubuntu packages
  install `jpipe-runner` in an environment of its own, which sees none of your packages:
  they suit step libraries that only use Python's standard library.
- **A module of your own**, beside the step library or in a `src/` directory, is found
  only through `--python-path`. The step library's own directory is not added for you.
- A step that imports a module when it runs finds it the same way.

A module that cannot be found stops the run before validation, with `I02E`, the line of
the library that imports it, and exit code 3. `-v` says which Python ran the steps.

## Impact analysis

`jpipe-runner impact` lists the evidence whose declared artifacts match changed files, and
every element above it: what a change puts in question. It imports the step libraries to
read what they declare, as a [dry run](#a-dry-run) does, and calls no step, so it is cheap
enough for every pull request. Importing a library runs its module-level code, as any
import does: run `impact` only on code you would run the justification on.

```console
$ jpipe-runner impact --library steps.py --changed mock/junit.xml --changed README.md justification.json
Justification: release

Changed files, and the evidence that observes them:
  README.md       (no evidence)
  mock/junit.xml  release:e1

Affected (3 elements):
  Evidence    The test suite passes         # release:e1
  Strategy    All release gates pass        # release:s
  Conclusion  Version 2.0 is ready to ship  # release:c
$ echo $?
0
```

| Option | |
|---|---|
| `JUSTIFICATION` | The justification, as for a run. |
| `-l PATH`, `--library PATH` | A step library, as for a run. |
| `-p DIR`, `--python-path DIR` | A directory the step libraries import modules from, as for a run. |
| `--changed PATH` | A changed file, relative to the working directory (or absolute, under it); repeat it for several. |
| `--since REF` | The files that differ from the git revision `REF` (`origin/main`, a tag, a commit), and those git does not track yet but does not ignore. A renamed file is changed under both its names. Needs git. |
| `-v`, `--verbose` | Log what the command does. |
| `-q`, `--quiet` | Log errors only. |
| `-h`, `--help` | Print the options. |

One of `--changed` and `--since` is required. A file matches what an evidence declares as
a run observes it: a glob such as `docs/**/*.md` matches every Markdown file under
`docs/`. A changed file no evidence observes is listed, with "(no evidence)": a change
the argument does not cover. The exit code is 0 whatever the change reaches, 3 when the
step libraries declare nothing to analyze (a refused justification, a library that cannot
be imported), and 4 when git cannot list the changes.

## Staleness

`jpipe-runner status` reads the JSON report of a run (`--report`), and compares what the
run observed, files and environment variables, with what they are now: what it lists no
longer holds as the report says. Run it from the directory the run ran in, where the report's paths start. If
the changelog changed since a run of the release example:

```console
$ jpipe-runner status report.json
Justification: release

Changed since the run:
  changed  mock/CHANGELOG.md  release:e2

Stale (3 elements):
  Evidence    The changelog is up to date   # release:e2
  Strategy    All release gates pass        # release:s
  Conclusion  Version 2.0 is ready to ship  # release:c
$ echo $?
1
```

| Option | |
|---|---|
| `REPORT` | The JSON report of a run. |
| `-v`, `--verbose` | Log what the command does. |
| `-q`, `--quiet` | Log errors only. |
| `-h`, `--help` | Print the options. |

A file is `changed` when its SHA-256 differs from the one recorded, `vanished` when the
run read it and it is gone, `appeared` when the run could not read it and it can be now,
and `added` when a glob an evidence observes matches it and the run did not see it. A file
the run read without finding what was observed in it, such as a `JsonValue` whose pointer
designates nothing, is compared by its SHA-256 as well: it is stale once it changes. An
environment variable is `changed`, `vanished` or `appeared` in the same way.

`status` answers for everything the run observed, or does not answer. What the report
hides, such as a variable observed without `display=True`, cannot be compared: the command
says that information was hidden and that a new run is needed, and never that the report
holds. The same goes for what an observable of the step library reached that is neither a
file nor a variable: only that library can observe it again.

The exit code is 0 when everything the run observed is as it was, 1 when something is
stale or needs a new run to be checked, 3 when the file is not a
report, or is the report of a run in which no step ran (`invalid`, or a dry run), and 4
when it cannot be read. Nothing runs: to judge the stale elements again, run the
justification.

**Both are only as good as the declarations.** They see the files each evidence declares
it observes, and nothing else: a file a step reads without declaring it is invisible to
them. An evidence that observes nothing is an error (`V07E`), so every evidence declares
something, but whether it declares everything it reads is up to its author.

## Where to go next

- [`report-schema.md`](report-schema.md): every field of the JSON report.
- [`rules.md`](rules.md): every diagnostic code, and how to fix what it reports.
- [ADR-0023](adr/0023-the-command-line.md): why the command line is as it is.
