# Changelog

All notable changes to **jpipe-runner** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [4.6.0] - 2026-11-28

### Changed
- **Every diagnostic code is renumbered.** A code now says the phase that reports it and
  its severity, `PnnS`: `L` loading the model, `I` importing the step libraries, `V`
  validation, `R` running a step, then a number within the phase, then `E` for an error
  or `W` for a warning. `JP005`, an evidence without a step, is now `V04E`; `JP024`, an
  undeclared value, is `R05W`. A strict run reports a warning as an error, and the code
  keeps its `W`. [`rules.md`](docs/rules.md#codes-before-460) gives the codes that
  replaced each `JPnnn`. A script, CI configuration or test that matches `JPnnn` must be
  updated ([ADR-0040](docs/adr/0040-a-code-says-its-phase-and-severity.md)).
- **The JSON report is version 3.0, and the events 2.0**, since a diagnostic's `code` has
  the new format. Nothing else in them changed. `impact` and `status` still read reports of
  1.x and 2.x. An `--incremental` run given a report of 2.x or earlier as its baseline
  runs every element again, once, rather than replay the former codes
  ([`report-schema.md`](docs/report-schema.md#versioning)). A program that checks the
  report's major version must learn 3: the GitHub Action (jpipe-mcscert/jpipe-ci-actions#34)
  and the VS Code extension (jpipe-mcscert/jpipe-vscode#148) read 2.x at most until their
  next releases.
- **A template chain that names an element the model does not have is reported when the
  model is loaded**, as `L05W`, still as a warning, still with validation's diagnostics,
  and still counted as an error by a strict run.
- **A step whose ids designate no element of the model is left out of the run**, instead of
  refusing it (`JP015`). A step library may implement more than the model it runs against,
  on purpose: the steps the model does not use are no longer an error, and `-v` logs each
  such id. A typo in the id of an evidence or a strategy is still an error, reported on the
  element left without a step (`V04E`), whose fix names the id that looks like a typo of
  the element's; a typo in the id of a conclusion's or a
  sub-conclusion's step, which is optional, is only seen with `-v`
  ([ADR-0041](docs/adr/0041-a-step-library-may-implement-more-than-the-model.md)).
- **Step libraries with the same file name run together**, instead of being refused
  (`I01E`, was `JP021`). Each is named after its file and the end of its directory, from
  the working directory, that tells them apart: `tested/steps.py` and `documented/steps.py` are the modules
  `tested_steps` and `documented_steps`, and their steps are named so in reports. A step
  library whose file name is unique keeps its name. One that imports another by the name
  they share, `import steps`, now fails to import (`I02E`): import it by its module's name
  (#205, [ADR-0043](docs/adr/0043-step-libraries-of-one-file-name-are-named-after-their-directories.md)).

### Added
- **A `by` names a source in each model the step serves**:
  `Produced("coverage", by=("release:tests", "service:tests"))`. As for a step's own ids,
  the ids that designate no element of the model are left out; none designating one is
  still `V08E`, and ids that designate different elements of one model are a new error,
  `V17E` `DivergentSourceIds`. A shared step can now narrow its inputs in every model it
  serves, not only in models whose ids coincide (#207,
  [ADR-0042](docs/adr/0042-a-by-names-a-source-in-each-model.md)).
- **Five codes that covered two problems are split**, so that each code has one fix:
  - `L06E`: the file is a template, or has an abstract support (was `JP001`).
  - `V03E`: a step's ids designate several elements (was `JP007`, now `V02E` for an
    element bound by several steps only).
  - `V09E`: the `by` of a consumption, in `Produced(variable, by=id)`, designates several
    elements (was `JP006`, now `V01E` for a step's own id only). A `by` that designates
    no element is `V08E` (was `JP015`).
  - `R06E`: an observable of the step library raised, or did not answer a `Sighting` (was
    `JP019`, now `R01E` for an artifact that cannot be reached only).
  - `I03E`: a step library declares what the authoring API refuses, such as a parameter
    that is neither consumed nor observed (was `JP020`, now `I02E` for a library that
    crashed only). The decorators and observables raise a `DeclarationError` for it, a
    subclass of `TypeError`, so code that catches `TypeError` is unaffected. `jpipe_runner`
    exports it, so that a library's own observable can refuse its arguments the same way.

### Fixed
- **An id that designates several elements is reported once** (`V01E`, was `JP006`). The
  elements it may have meant were also reported as having no step (`JP005`), with a fix
  that asked for a step they already had. When its step binds none of them, they are now
  left to the error that explains them, as the elements of a conflict are.
- **An import error raised inside a `File(...)` or a `Produced(...)` points at the
  library's line.** It said `<string>`, the code Python generates for a dataclass,
  instead.

## [4.5.0] - 2026-11-24

### Added
- **`--incremental REPORT` runs again only what changed since an earlier run.** Given the
  JSON report of that run, the baseline, the runner calls again the evidence whose files
  changed, vanished, appeared or were added to a glob, or whose environment variables
  changed, as `jpipe-runner status` finds them, or whose observations the report cannot
  check again; the steps whose library file or declarations changed; the elements that
  failed, since a failure may not be the step's; and everything above those, up to the
  conclusion. Every other element is taken as the baseline decided it,
  with its values, which the steps that run again receive as the baseline holds them; a
  value it cannot pass as it was produced, one it holds only as its `repr`, or as JSON
  that reads it back as another type, such as a tuple, makes its producer run again. The
  verdict and the exit code are the whole argument's. A baseline that does not exist runs
  everything, so a pipeline can always pass the report it caches, and `--report` may name
  the baseline itself. The text report marks what was reused, and says how much ran again
  ([`cli.md`](docs/cli.md#incremental-runs),
  [ADR-0039](docs/adr/0039-an-incremental-run-reruns-what-changed.md), #153).

### Changed
- **The JSON report is version 2.1, and the events 1.1.** The report adds `selection`,
  what an incremental run ran again and why, null for a full run, and, for each element,
  `reused` and `library_sha256`, the SHA-256 of the files that declare its step; a
  produced value that is JSON gives its `type` when JSON reads it back as another, such
  as a tuple. Within 2.x, these are new optional fields: a reader that ignores fields it
  does not know, as the schema asks, needs no change. The events write elements as the
  report does, so their `report_schema_version` is `"2.1"`. `impact` and `status` read
  reports of 2.0 as before ([`report-schema.md`](docs/report-schema.md#versioning)).

_Contributors: Sébastien Mosser._

## [4.4.0] - 2026-11-23

### Added
- **`--jobs N` runs independent steps together**, up to `N` at a time, each on a thread of
  its own, and `--jobs auto` one per CPU. A step still starts only once everything that
  supports it is decided, so two evidence under one strategy run at once, and the strategy
  after both. The report is the same, in the same order, whatever the number of jobs; only
  the events interleave, as their order already allowed. The default, `1`, is the run as
  before, one step at a time in model order. **A library must be ready for it**: a step
  that writes a file another evidence observes, changes the working directory or the
  environment, or changes a value it consumes, and an observable of the library's own that
  keeps state between calls, may break with `--jobs`, and nothing checks it
  ([`authoring.md`](docs/authoring.md#steps-that-run-together),
  [ADR-0038](docs/adr/0038-independent-steps-run-together.md), #174).

_Contributors: Sébastien Mosser._

## [4.3.0] - 2026-11-22

### ⚠️ Breaking
- **A step bound to an element of another kind is an error, unless composition
  changed the element's kind and the step was written for the element it came from.**
  `@evidence` or `@conclusion` on a sub-conclusion was a warning (`JP008`), and the step
  ran, whatever the sub-conclusion was before: an `@evidence` on an element written as a
  sub-conclusion observed files and produced values outside what the model argues. The
  runner now reads each composed element's `origins`, which the jPipe compiler exports
  since 4.0.0: the warning is kept only when one of the step's ids designates an origin of
  the step's kind, as a library written against a source model does
  (`@evidence("draft:tests")` on the refined `readiness:hook`); its message names that
  origin. Anything else is `JP016`, an error, including a step bound by the composed id
  (`@evidence("readiness:hook")`), whose fix names the id to bind instead. **A model
  composed by a jPipe older than 4.0.0 has no origins: recompile it**, or its libraries
  stop with `JP016` where they ran with `JP008`
  ([ADR-0036](docs/adr/0036-a-step-runs-on-the-kind-it-was-written-for.md), #172).

### Added
- **`JP027`, a warning: a step never reads a value it consumes or an artifact it
  observes.** The runner passes every input to its parameter, but nothing checked that the
  function looked at it, so a strategy could judge without its evidence while the argument,
  `JP013` and `jpipe-runner impact` all took the dependency for granted. Validation now reads
  each bound step's bytecode, which needs no source, so a step typed at a prompt or built by
  `exec` is checked too; a step that takes an input only through `**kwargs` is reported as
  unchecked. **Existing step libraries may see new warnings**; `--strict` makes them errors
  ([ADR-0037](docs/adr/0037-a-step-reads-what-it-is-passed.md), #190).

### Fixed
- **The report names a value's type by the public module that exports it**, when the type
  is defined in a private one: on Python 3.13, a path's type is `pathlib.PosixPath`, as on
  every other version, not `pathlib._local.PosixPath`. The `type` of a value written as its
  `repr` depended on the Python that ran. **On every version, a type that a package
  re-exports from a private module changes name** in the report: `concurrent.futures.Future`,
  not `concurrent.futures._base.Future`, and a library's `kit.Thing`, not
  `kit._impl.Thing`. Exceptions in tracebacks keep the name Python gives them.

_Contributors: Sébastien Mosser._

## [4.2.0] - 2026-11-21

### Changed
- **The diagram shows a failure's path through a variable.** When an element that failed,
  or was skipped, produces a variable that the element it supports consumes, the edges
  through the variable take its status's colour, vermillion or grey, as the support edge
  they stand for would. They were drawn blue, as data, whatever happened, so nothing
  between the failure and what it stopped showed it
  ([ADR-0034](docs/adr/0034-a-failure-s-path-through-a-variable-takes-its-status.md),
  #176).

### Fixed
- **An output never overwrites a file the run observes.** `--report`, `--diagram` or
  `--events` naming a file an evidence observes, one its glob matches, the file of a
  `JsonValue`, or a link to one, is a usage error (exit code 2), and the file is left as it
  was. `--events mock/junit.xml` emptied the test report before the evidence read it, and
  `--report` and `--diagram` overwrote such a file when the run ended. The check runs once
  the step libraries are imported, before validation. An events file that holds something
  other than a run's events is emptied only once it passes, and left as it was, with exit
  code 4, if the run ends before it, its model refused or a library not imported
  ([ADR-0035](docs/adr/0035-an-output-never-overwrites-what-the-run-observes.md), #183).
- **A value that cannot be copied, such as a lock or an open file, is recorded as it was
  when it was produced or observed**, as every other value is. The report kept it by
  reference, so a step that changed it later changed what the report said was produced,
  and its `element.decided` event, written earlier, said something else. It is now recorded
  then as its `repr` and type
  ([ADR-0033](docs/adr/0033-a-value-is-recorded-as-it-was-seen.md), #184).

_Contributors: Sébastien Mosser._

## [4.1.0] - 2026-11-21

### ⚠️ Breaking
- **A path an evidence observes is relative to the file that declares its step**, no
  longer to the directory `jpipe-runner` runs in, so a library observes the same files
  wherever the command is typed. This corrects 4.0.0
  ([ADR-0028](docs/adr/0028-observables-and-file-relative-paths.md)). A library that sits
  beside the files it observes and is run from its own directory is unaffected. **One in
  a subdirectory, run from elsewhere, must have its paths rewritten from its own
  directory**: `observes={"changelog": "CHANGELOG.md"}` in `justifications/steps.py`
  becomes `"../CHANGELOG.md"`. Until then its evidence fails with `JP019`, which names
  where the file was looked for. The report still shows every file relative to the
  directory the command runs in, so `impact` and `status` work as before. A declared
  path is shown as a glob there: a wildcard in the name of the library's directory is
  escaped, so a library in `app/[slug]/` that observes `"*.md"` is shown as
  `app/[[]slug]/*.md`, and observes the files in that directory only.
- **The runner draws one diagram, the dataflow, and `--diagram PATH` draws it.**
  `--dataflow` is removed: pass `--diagram` instead. The diagram is the justification, in
  the jPipe compiler's notation, with the files each evidence observes, the variables the
  steps produce and consume, and the run's statuses over its elements. The argument alone,
  with the run's colours over it, is no longer drawn: `jpipe process -f SVG` draws the
  argument ([ADR-0029](docs/adr/0029-the-runner-draws-the-dataflow.md)). The GitHub
  Action's `dataflow` input and the Run panel of the VS Code extension pass `--dataflow`:
  they need a release that passes `--diagram` before they use this version.
- **The JSON report is version `2.0`, without its `dataflow` field.** `diagram` is the
  path of the one diagram. A program that checks `schema_version` must accept `2.0`, and
  one that read `dataflow` must read `diagram`. `jpipe-runner impact` and
  `jpipe-runner status` still read reports of version `1.x`, such as a saved baseline.

### Added
- **`--events PATH` streams a run's events as it goes**, for a program that shows the run
  while it runs, such as the IDE's Run panel (#169,
  [ADR-0030](docs/adr/0030-a-run-streams-its-events.md)). The file receives one JSON
  object per line, each flushed as written: the run started, with every element's id;
  validation ended; an element's step is about to be called; each source it observes was
  observed, and whether it was reached, before the step is called; an element is decided,
  as the JSON report will write it; the run ended, with its verdict, its exit code and where the
  report is. The report stays the authority. The events are described by
  `events.schema.json`, shipped in the package, with a version of their own, and in
  [`docs/events.md`](docs/events.md). Their order promises only that an element is
  decided after the elements that support it, and that the sources it observes come
  between its start and its decision, so that a consumer still works when steps run
  concurrently (#174). A file that cannot be opened stops the command before anything
  runs, and one that cannot be written to during the run makes it exit 4 after its report.
- **With `--events`, the diagram is drawn before the first step**, as a dry run would draw
  it, in a temporary SVG file, and the `diagram.drawn` event gives its path, so that a
  program can colour the drawing as the run goes without running a dry run first (#185,
  [ADR-0032](docs/adr/0032-a-run-previews-its-diagram.md)). The runner deletes it once the
  run has ended. `--diagram` is not needed for it, and its file holds only the run's own
  diagram, drawn at the end as before; a status never moves a node, so the two line up.
  The drawing needs Graphviz's `dot`; without it, a warning says it is not drawn, and the
  run goes on. A diagram is now written whole, under another name then renamed, so a
  reader never sees half of one.
- **The diagram draws the templates a justification implements**, as the jPipe compiler
  does: each template a `<<template>>` cluster, each `@support` a dotted placeholder
  linked to the element that fills it, and the template's supports drawn from the
  placeholders. The diagram drew the argument flat, so nothing showed which elements came
  from a template. This needs a justification compiled by jPipe 4.0.0 or later, which
  writes the template chain to its JSON (`implements`); one compiled earlier is still
  drawn flat (#171). A chain that names an element the justification does not have is
  set aside with a warning, `JP026`, and the diagram is drawn flat: the run does not read
  the chain, so only a strict run, which counts every warning as an error, refuses the
  argument for it (#177).
- **The diagram shows each status as a symbol, not only as a colour**, so it reads with a
  colour vision deficiency and in greyscale: ✔ beside the label of an element that passed,
  ✘ of one that failed, ◌ of one that was skipped. What an evidence observes is marked ✔
  once observed, or ⚠ when it could not be reached. A variable has no mark: one without
  one producer and a consumer is drawn in vermillion. A support edge from a failure is
  drawn thicker. The colours are unchanged, and a failure keeps its font. **A
  status never moves the diagram** (#186): each symbol sits in a cell of fixed size, empty
  when there is none, so a dry run's diagram and the diagrams of runs with different
  statuses put every node in the same place. A PNG or PDF diagram needs a font
  with these symbols where Graphviz runs, such as DejaVu Sans; an SVG leaves them to the
  browser.
- **An evidence observes more than files.** Beside a path, `observes` takes
  `JsonValue("package.json", "/version")`, a value in a JSON file, and `Env("CI")`, an
  environment variable; the step receives the value. Both are imported from
  `jpipe_runner`, with `File`, which a path stands for. An environment variable is not
  shown in the report unless its step says `Env("CI", display=True)`
  ([`docs/observables.md`](docs/observables.md)). The diagram draws each kind in a shape
  of its own: a file as a tab, a glob as a folder, a value in a JSON file as a component,
  an environment variable as a house
  ([`docs/observables.md`](docs/observables.md#how-the-diagram-draws-them)).
- **A step library defines what else to observe**, by deriving `Observable`: how the
  report names it, what it is now, the files a change to which reaches it, and the shape
  the diagram draws it in, a `box3d` unless it says otherwise. A shape that means
  something else in the diagram, such as an evidence's `note`, is refused when the library
  is imported ([`docs/observables.md`](docs/observables.md#writing-your-own-observable)).
- **The JSON report says more about what was observed**, in `schema_version` `2.0`. An
  element has `sources`, everything its step declares it observes, and `observations`,
  what it observed that is not a file. Each of its `artifacts` has `declared`, the source
  that designates the file, so a reader no longer matches files to globs itself, and the
  `value` observed in it, if one was. A file that was read and is unreachable all the
  same, such as one where a `JsonValue`'s pointer designates nothing, has `read`, its
  SHA-256 and size, so that `status` sees whether it changed. These fields are added:
  `observes` still lists paths and globs, and `jpipe-runner status` still reads the `1.0`
  reports of 4.0.0
  ([ADR-0027](docs/adr/0027-one-pipeline-for-observed-artifacts.md)).
- **Step libraries written apart can use the same variable name** (#187,
  [ADR-0031](docs/adr/0031-variables-resolve-among-supporters.md)). A step receives a
  variable from the step among its supporters that produces it, so two libraries for
  separate models, each producing `coverage` for its own strategy, now run together once
  the models are composed, without renaming. A step that sees both, such as the strategy
  `assemble` adds, names where each value comes from with the new
  `Produced(variable, by=id)`, in a `consumes` that maps each parameter to its source:
  `consumes={"tests": Produced("coverage", by="tested:tested")}`. `by` designates the
  producer, or an element it supports, as a step's ids do. Without it, validation reports
  the ambiguity (`JP025`). Each element of the JSON report has `inputs`: what each
  parameter of its step received, and from which element. The diagram draws one node per
  value, so two values of one name are two nodes.
- **`jpipe-runner status` compares environment variables too**, and answers for
  everything a run observed or not at all. A report that hides a value (an `Env` without
  `display=True`), or holds what only an observable of the step library can observe
  again, cannot be confirmed: `status` says that a new run is needed, and exits 1.

### Changed
- **`JP010` is retired.** Two steps producing the same variable are no longer an error in
  themselves, only when one consumer sees both, which `JP025` reports. `JP014` reports a
  consumer none of whose supporters produces the variable, and no longer a namesake on
  another branch. A library valid in 4.0.0 resolves every variable as before.
- **The diagram draws a support once.** When an element produces a variable that the
  element it supports consumes, the path through the variable shows the support, and the
  direct arrow between them is left out.
- **networkx and jsonschema are ranges, not pins**: `networkx >=2.8.8,<4` and
  `jsonschema >=4.10.3,<5`. 4.0.0 required networkx 3.5 exactly, so pip could not install
  it beside a package that needs another networkx. The floors are the versions Ubuntu
  24.04 ships, which the Ubuntu package now declares, and the test suite runs on both ends
  of each range ([ADR-0026](docs/adr/0026-dependency-ranges-and-freshness.md)).
- **The jPipe compiler generates step libraries for jpipe-runner 4**, from jPipe 3.0.0
  (`jpipe process -f PYTHON`). The tutorial and the migration guide no longer say to write
  the skeleton by hand. A library generated by jPipe 2.5.0 or earlier is still ported by
  hand.
- `--help` lists the exit codes one per line, each with its meaning, instead of in a
  paragraph. `jpipe-runner impact --help` now lists them too.

### Fixed
- **A glob that ends with `**`, such as `observes={"sources": "src/**"}`, observes the
  files below it on every version of Python.** On Python 3.11 and 3.12 it matched
  directories only, so the evidence failed with `JP019` while `jpipe-runner impact`
  reported it as affected by changes to those files.
- The dataflow diagram no longer draws a glob as unreachable when its evidence also
  observes a file, in a directory below, that could not be reached: `build/*.xml` took
  `build/old/a.xml` for one of its files.
- `jpipe-runner status` reports as `appeared` a file a glob matched that could not be
  read then and can be now, when its name holds `*`, `?` or `[`.
- `--report` or `--diagram` naming the justification or a step library, a file a
  library's glob matches, or a link to one, is a usage error (exit code 2), and nothing
  runs. The file was overwritten when the run ended.
- A step that produces an integer too long for Python to write in decimal (more than 4300
  digits, by default) no longer crashes the run when the report is written: the value is
  written as its `repr` and its type, as a value that is not JSON is.

_Contributors: Sébastien Mosser._

## [4.0.0] - 2026-11-10

_v4 is a from-scratch rewrite and a breaking release for every v3 user
([ADR-0002](https://github.com/jpipe-mcscert/jpipe-runner/blob/v4.0.0/docs/adr/0002-rewrite-from-scratch.md)).
v3 stays installable as 3.6.0._

### ⚠️ Breaking
[`docs/migration-v3-v4.md`](docs/migration-v3-v4.md) takes a v3 step library and command
line to v4, change by change. The entries below give the details.
- **Every v3 step library must be ported**, including those generated by jPipe 2.5.0 and
  earlier. `jpipe_runner.framework`, `@jpipe`, `@jpipe_link`, `@skip`, `@contribution`
  and the `produce` parameter are gone: a step is declared with `@evidence`, `@strategy`,
  `@sub_conclusion` or `@conclusion` and the ids of its element, and returns `Pass`,
  `Fail` or `Skip`. A function is no longer bound by its name.
- **Validation refuses libraries v3 accepted**: an evidence that observes nothing
  (`JP018`) or produces nothing another step consumes (`JP012`), a function bound to
  several elements (`JP007`), an id that designates no element (`JP015`), a value consumed
  by a step its producer does not support (`JP014`), and two libraries with one file name
  (`JP021`).
- **The command line changed**: `-v` is `--verbose`, not `--variable`; `--variable`,
  `--config-file`, `-V`, `-d`, `-f` and `-o` are gone; `--library` is required;
  `--python-path` no longer defaults to the working directory; diagrams are written with
  `--diagram PATH` and `--dataflow PATH`. Exit code 1 now means only that the
  justification failed (or, with `--strict`, was skipped): a usage error is 2, nothing
  could run is 3, and an unreadable or unwritable file is 4.
- **The output is not v3's**: the banners and the results table are gone. The text report
  is for people and its layout may change; programs read the JSON report.
- **A skipped step stops what it supports**, as a failed one does, and a warning no longer
  fails a run.
- **The `graphviz` Python package, `PyYAML`, and the `docs` and `full` extras are no
  longer installed.**
- **The GitHub Action is no longer in this repository.** `uses: jpipe-mcscert/jpipe-runner`
  runs v3 only at `@v3.6.0`: older tags install the runner's `main` branch, now v4, unless
  their `version` input is set to `v3.6.0`. The action for v4 is built in
  [`jpipe-mcscert/jpipe-ci-actions`](https://github.com/jpipe-mcscert/jpipe-ci-actions), with inputs of its own, which the migration
  guide maps; until its first release, keep v3's action at `@v3.6.0`.

### Added
- **The `jpipe-runner` command, rebuilt for v4.** `jpipe-runner --library steps.py
  justification.json` loads the JSON the jPipe compiler wrote, imports the step libraries,
  validates them against the model, runs the steps and prints the text report;
  `python -m jpipe_runner` does the same. Its outputs are explicit: `--json` prints the
  JSON report on stdout instead of the text one, `--report PATH` writes the JSON report to
  a file, `--diagram PATH` draws the justification with the run over it, and
  `--dataflow PATH` its dataflow view, each in the format its suffix names (`dot`, `gif`,
  `jpeg`, `jpg`, `pdf`, `png` or `svg`). An output that cannot be written, such as a
  diagram whose suffix is not a format, is refused before any step runs, and so is a
  diagram that needs Graphviz when it is not installed. `--colour auto|always|never`
  chooses whether the text report is coloured (`always` suits GitHub Actions, which is
  not a terminal), and `--strict` counts validation's warnings as errors and fails a
  skipped justification ([ADR-0023](docs/adr/0023-the-command-line.md)).
- **Exit codes a CI pipeline can act on**: 0 when the justification holds (or is skipped,
  unless `--strict`), 1 when it fails, 2 for a wrong command line, 3 when nothing could
  run (a refused model, a step library that cannot be imported, a validation error), and 4
  when a file cannot be read or written. v3 exited 1 for all of them.
- **A dry run that says what it checked.** `--dry-run` validates the step libraries
  against the model and calls no step. Its verdict is `valid` when validation finds no
  error, and the JSON report lists every element with its step and what that step
  declares, so `--dry-run --dataflow flow.svg` draws the declared dataflow without
  running anything. v3's dry run reported the justification as passed
  ([ADR-0024](docs/adr/0024-dry-run-verdict-and-both-diagrams.md)).
- **What a change reaches, and what has changed since a run.**
  `jpipe-runner impact --changed PATH` (repeated) or `--since REF` (a git revision) lists
  the evidence whose declared artifacts match the changed files, every element above it,
  and the changed files no evidence observes. `jpipe-runner status REPORT` compares the
  files a run observed, as its JSON report recorded them, with the files now, and lists
  those that changed, vanished, appeared or were added to a glob, with the elements they
  make stale; it exits 1 when something is stale. Neither calls a step, though `impact`
  imports the step libraries to read their declarations. Both are only as good as the
  declarations: a file a step reads without declaring it is invisible to them
  ([ADR-0025](docs/adr/0025-impact-and-staleness.md)).
- **Logging that works.** `-v` logs what the run does on stderr (the model loaded, the
  libraries imported, each element's status, the Python that runs the steps), `-vv` adds
  details such as each step called and the python path, and `-q` shows errors only. v3's
  `--verbose` changed nothing that could be seen. stdout carries only the report: what
  the step libraries print, and the programs their steps start, goes to stderr.
- **Evidence declares the artifacts it observes.** `@evidence` takes
  `observes={"changelog": "CHANGELOG.md"}`, which maps a parameter of the function to the
  artifact it is to receive: a file, or the files a glob matches
  (`"build/reports/*.xml"`), relative to the directory the runner runs in. Every observed
  name must be a parameter of the function. An absolute path, or a directory (`"src/"`),
  is refused when the library is imported: observe the files a directory holds with a
  glob (`"src/**/*"`). `.` and `..` in a path are resolved when it is declared
  (`"mock/../mock/junit.xml"` is `"mock/junit.xml"`). **Every evidence must observe something**: one that observes
  nothing checks nothing in the world, and is an error (`JP018`). Existing evidence, and
  the skeletons jPipe 2.5.0 generates, must be given their artifacts. Before an evidence
  is called, each of its artifacts is checked and recorded, as its path, SHA-256 and size;
  one that is missing, unreadable or not a regular file, or a glob that matches nothing,
  fails the evidence without calling it (`JP019`)
  ([ADR-0018](docs/adr/0018-evidence-declares-observed-artifacts.md),
  [ADR-0019](docs/adr/0019-evidence-observes-files.md)).
- **Every element that did not pass says what stopped it.** An element skipped because
  something below it failed or skipped names that element, however far below, rather
  than its immediate supporter. A justification in which nothing failed but something was
  skipped is reported as skipped, not as passed
  ([ADR-0021](docs/adr/0021-execution-semantics.md)).
- **Diagrams are drawn as the jPipe compiler draws them, with the run over them.** A
  justification is drawn exactly as `jpipe process -f SVG` draws it (jPipe 2.5.0): element
  ids are kept as they are, rather than with `:` turned into `_`, labels are wrapped, and
  the shapes and colours are the compiler's. A run's statuses are drawn over it in the
  compiler's colour-blind-safe palette: a green border for a pass, a vermillion fill for a
  failure, a dashed grey node for a skip, with a thicker border for the element that
  started a chain of skips; in SVG, hovering a node shows its status and reason. v3's red
  and `#cccccc` overlay is gone. A new **dataflow view** also draws the files each evidence
  observes and the variables each step produces and consumes, with any variable that has
  no producer, no consumer or several producers, and any file that could not be read, in
  vermillion. Formats are `dot`, `gif`, `jpeg`, `jpg`, `pdf`, `png` and `svg`; `dot` is now
  the DOT text itself, without layout coordinates
  ([ADR-0022](docs/adr/0022-diagrams-follow-the-compiler.md)).
- **A JSON report, the machine-readable contract of a run.** It lists every element of the
  justification with its status, why it did not pass and what stopped it, the step bound
  to it and the ids that bound it (`bound_to`, `bound_by`, and the element's `aliases`, to
  explain a binding on a composed model), what that step declares it observes, consumes
  and produces, the values it produced, and each file it observed with its SHA-256 and
  size; then every diagnostic, with its traceback for an exception, a summary, the
  verdict, and where the diagrams were drawn. A run that stopped before any step ran is
  reported too. The report is
  deterministic (no time, relative paths), versioned by `schema_version` (`1.0`), and
  described by a JSON Schema shipped in the package, `jpipe_runner/schema/report.schema.json`;
  [`docs/report-schema.md`](docs/report-schema.md) documents it. Programs, such as the
  GitHub Action, should read it rather than the text output
  ([ADR-0011](docs/adr/0011-json-report-is-the-machine-readable-contract.md)).
- **A text report of the run, in the manner of Cucumber.** Each element is one line, in the
  order run: a symbol for its status (`✔`, `✘`, `-`), its kind, its label and its id. An
  element that did not pass says why underneath, and a failed evidence names the files it
  observed. The diagnostics follow, each with its fix and, for an exception, its traceback
  from the step's own code; then the summary and the verdict, last. A run that stopped
  before any step ran (a refused model, a library that cannot be imported, a validation
  error) is reported too, with its diagnostics. Colours are used only on a terminal, and
  never when `NO_COLOR` is set; the symbols fall back to ASCII where the terminal cannot
  show them. v3's ASCII banners and fixed-width table are gone. The layout is for people,
  and may change: scripts should read the JSON report.
- **A tutorial, from a `.jd` file to a green run**, [`docs/tutorial.md`](docs/tutorial.md):
  install, write the argument, compile it, write the checks, run them, see one fail, and
  run a composed argument with the libraries written for its parts. Every file and run it
  shows is checked by the test suite (old #80).
- **A reference of the command line**, [`docs/cli.md`](docs/cli.md): every option, every
  exit code, where each output goes, and how a step library finds the packages it
  imports. Its examples are run by the test suite.
- **A reference of every diagnostic code**, [`docs/rules.md`](docs/rules.md): what each
  validation rule checks, why, its severity and how to fix what it reports, and the codes
  reported when a model or a step library is loaded, or a step runs. It is generated from
  the rules themselves, so it cannot drift from what the runner checks.
- **A migration guide and a troubleshooting page.**
  [`docs/migration-v3-v4.md`](docs/migration-v3-v4.md) takes a v3 step library and command
  line to v4, with the release example ported side by side, and
  [`docs/troubleshooting.md`](docs/troubleshooting.md) starts from what goes wrong, a
  missing Graphviz, a module a library cannot import, a run from the wrong directory, and
  says what to do, with the output the runner gives.
- **The documentation reads as one set**: [`docs/README.md`](docs/README.md) lists the
  pages in reading order, from the tutorial to the references, and
  [`docs/concepts.md`](docs/concepts.md) defines once the words they all use
  (justification, element, step, binding, variable, artifact, outcome, status, verdict),
  and each page links to it. Every code example and every output quoted is checked by
  the test suite, and so is every link between the pages.

### Changed
- **The command line's options changed** (#124). `-v` is now `--verbose`; it was
  `--variable`, so a v3 command that injects a variable is now a usage error. `--library`
  is required. `--python-path` has no default: v3 made the working directory importable
  by default, and a library that imports a module next to it now needs `-p .`.
  `-o/--output-path`, a directory, and `-f/--format` are replaced by `--diagram PATH` and
  `--dataflow PATH`; `--diagram`, which v3 parsed and ignored, now names the file to draw.
  `-V` is gone. The justification no longer needs to end in `.json`: its content is
  checked, and a `.jd` file passed by mistake is refused (`JP001`) with a fix that says to
  compile it.
- **Steps are declared with one decorator per element kind.** `@evidence`, `@strategy`,
  `@sub_conclusion` and `@conclusion`, imported from `jpipe_runner`, replace `@jpipe` and
  `@jpipe_link`. They take the element ids as positional arguments, one or several, and
  the variables the step `consumes` and `produces`. Evidence cannot consume and a
  conclusion cannot produce. A step's parameters are the variables it consumes, and a
  mismatch is reported when the library is imported. Binding a conclusion or a
  sub-conclusion is optional; an unbound one takes its status from what supports it
  ([ADR-0006](docs/adr/0006-one-decorator-per-kind.md)). A function is no longer bound by
  its name: v3 bound a function without `@jpipe_link` to the element whose label, in
  snake case, was its name, and every step now names its element's id. Step libraries
  written for v3,
  including those generated by jPipe 2.5.0 and earlier, must be updated: importing
  `jpipe_runner.framework` now raises an error that says what replaced it.
- **A function implements exactly one element, and an element has at most one function.**
  v3 let one function's ids bind several elements. Now that is an error (`JP007`), as is
  an element bound by two functions. Ids still resolve as in v3: exact id or alias, then
  `<justification>:<id>`, then a unique tail of `:`-separated segments
  ([ADR-0007](docs/adr/0007-binding-resolution.md)).
- **A step returns an outcome instead of a `bool`.** It returns `Pass()`, `Fail(reason)` or
  `Skip(reason)`, imported from `jpipe_runner`, and `Pass` carries the values the step
  produces: `Pass(coverage=92.0)` or `Pass({"coverage": 92.0})`. The injected `produce`
  parameter is gone, along with the rule that it be the last parameter. A step that still
  returns `True`, `False` or nothing is reported with `JP017`, whose fix names the outcome
  to return instead
  ([ADR-0005](docs/adr/0005-outcomes-as-return-values.md)).
- **Validation reports every problem at once, each with a code, and only errors stop a
  run.** v3 validators printed pre-formatted messages and counted a warning as a failure,
  so a clean library could fail on a warning. A problem is now a diagnostic with a stable
  code (`JPnnn`) and a severity: an error stops the run before any step executes, and a
  warning is reported while the run continues. No rule can be disabled
  ([ADR-0010](docs/adr/0010-diagnostics-as-data-rules-as-objects.md)).
- **Validation compares each step's kind with its element's.** Composition turns an
  evidence or a conclusion into a sub-conclusion (`refine`, `assemble`, unification), so a
  step written against a model before it was composed is declared with the old kind. That
  is a warning (`JP008`): the step runs after the sub-argument below it, as a
  cross-check. Any other mismatch, such as `@strategy` on an evidence, is an error
  (`JP016`) ([ADR-0013](docs/adr/0013-kind-divergence-under-composition.md)).
- **A consumed variable must be produced by a step that supports its consumer, directly
  or not** (`JP014`). v3 only checked that the producer came earlier in its execution
  order, so a consumer on another branch could run without its value when the producer
  failed. A step that consumes what it produces is reported the same way.
- **A strategy that ignores a value its supporters produce is a warning** (`JP013`), and
  only when another step reads that value: v3 made it an error. An evidence must still
  produce a value that another step consumes (`JP012`, an error), and a value that no step
  consumes is a warning (`JP011`).
- **A justification whose relations form a cycle is refused when it is loaded** (`JP004`),
  with the cycle it found, before any step library is bound. The jPipe compiler never
  emits a cycle, so such a file has been edited or corrupted.
- **A skipped step stops what it supports, as a failed one does.** In v3, a step skipped
  with `@skip` let the steps above it run, without the values it never produced. Now
  everything above a step that returns `Skip(...)` is skipped, and names it. A check meant
  to be optional should pass with what it found
  ([ADR-0021](docs/adr/0021-execution-semantics.md)).
- **A step that raises fails, and its traceback is kept** (`JP022`), starting in the
  step's own code. v3 kept only `TypeName: message`. A step that calls `sys.exit()` fails
  the same way instead of ending the run. A mistake in a step fails its element and the
  run goes on, so one run reports every broken step.
- **A `Pass` carries exactly the values the step declares.** One without a value listed
  in `produces` fails (`JP023`), since the steps that consume it could not run; one with
  a value that is not listed has it dropped, with a warning (`JP024`).
- **A step library is a module named after its file, and two libraries cannot share a
  name.** `steps.py` is imported as the module `steps`, registered in `sys.modules` (so a
  library may define a dataclass). v3 imported two libraries called `steps.py` and
  silently used the first one's functions; a library named like another library of the
  run, like a module Python already has (`json.py`), or with a file name that is not a
  Python identifier (`my-steps.py`) is now refused before anything is imported
  (`JP021`): rename the file ([ADR-0020](docs/adr/0020-importing-step-libraries.md)).
- **The Homebrew formula no longer depends on `libjpeg-turbo` and `freetype`.** They were
  needed by `matplotlib`, which only the GUI removed in 3.4.0 used, and no current
  dependency needs them.

### Removed
- **The GitHub Action**, `action.yml` and `script/action/`, without a forwarding shim. A
  workflow that uses `jpipe-mcscert/jpipe-runner@v3.6.0` keeps working, with v3; one on an
  older tag installs the runner's `main` branch, now v4, unless it sets `version: v3.6.0`.
  The action for v4 is built in [`jpipe-mcscert/jpipe-ci-actions`](https://github.com/jpipe-mcscert/jpipe-ci-actions), to be released
  on its own and built on the JSON report rather than on the console output;
  [`docs/migration-v3-v4.md`](docs/migration-v3-v4.md#the-github-action) maps v3's inputs
  to its ([ADR-0012](docs/adr/0012-extract-the-github-action.md)).
- **The `graphviz` Python package is no longer a dependency.** Diagrams are drawn by
  piping their DOT text to Graphviz's `dot` binary, as the jPipe compiler does, so only the
  binary is needed, as before. The Debian package depends on `graphviz` instead of
  `python3-graphviz`.
- **`@skip` and `@contribution`.** A step that should not run returns `Skip(reason)`,
  decided when it runs rather than when its module is imported. `@contribution` had no
  effect.
- **`--variable` and `--config-file`.** Values can no longer be injected from the command
  line or a YAML file: every variable is produced by a step, and a step that needs an input
  reads it from a file, a constant or the environment
  ([ADR-0008](docs/adr/0008-drop-external-variable-injection.md)). `PyYAML` is no longer a
  dependency.
- **The generated API documentation and the `docs` and `full` extras.**
  `pip install "jpipe-runner[docs]"` no longer installs Sphinx, and the API reference at
  <http://www.jpipe.org/jpipe-runner/> is no longer updated by releases. The v4
  documentation is task-oriented Markdown under `docs/`, read on GitHub
  ([ADR-0003](docs/adr/0003-drop-sphinx-markdown-docs.md)).
- **The v3 guides** `docs/USAGE.md`, `docs/ACTION.md`, `docs/TROUBLESHOOTING.md` and
  `docs/PACKAGING_RELEASE.md`. They described v3's CLI, Action and packaging, and are
  replaced by the v4 documentation. The v3 versions stay readable at the
  [`v3.6.0` tag](https://github.com/jpipe-mcscert/jpipe-runner/tree/v3.6.0/docs).

### Fixed
- **An id that matches no element is reported.** v3 silently ignored a `@jpipe_link` id
  that designated nothing, so a typo meant the function never ran and nothing said so. It
  is now an error (`JP015`) naming the function and the id.
- **A step may produce `None`.** v3 could not tell a variable that was never produced from
  one produced as `None`, and logged an error when a step consumed a legitimate `None`.
  Values are now kept per run, each with the element that produced it
  ([ADR-0009](docs/adr/0009-separate-registry-from-value-store.md)).
- **A step library that fails to import is reported** (#75). v3 caught only a
  `ValueError`, so an `ImportError`, a `SyntaxError` or a typo at module level escaped as
  a bare traceback, which GitHub Actions did not show. Every library is now imported, and
  each one that raises is reported with its exception and its line (`JP020`); nothing is
  validated or run. The python path is restored exactly after the run, even when a step
  raised or changed it.
- **A malformed justification file no longer runs as an empty justification.** v3 logged
  the problem, carried on with no elements, executed nothing and reported success. A file
  that is not UTF-8 JSON, does not have the compiler's format, has no elements, declares an
  element id twice or relates an element that does not exist now fails, and every problem
  in it is reported, each with its code (`JP001` to `JP003`). A template compiled to JSON
  is refused with a message saying that templates cannot be run.

_Contributors: Sébastien Mosser._

## [3.6.0] - 2026-10-01

_This is the final release of the v3 line. v3 is now frozen: it stays installable from PyPI
and from the `v3.6.0` tag, but receives no further fixes. Development continues with v4._

### Added
- **`--quiet` / `-q` CLI flag.** Suppresses the startup ASCII banner and the banner printed
  ahead of the error log, leaving only the results and the messages themselves. Meant for
  output that is captured and re-published, such as the Action's PR comment.

### Fixed
- **Errors could be cut out of the PR comment.** To hide the banners, the Action dropped
  the first nine lines of the runner's output and everything from the logo onwards,
  whatever those lines actually contained. Output that did not have that exact shape —
  an exception raised while importing the step library, for example — lost the error
  message. The Action now runs the runner with `--quiet` and publishes its whole output,
  with only the colour codes removed, so the comment also includes the results table.
- **`dry_run: true` failed the Action on every run.** A dry run validates the justification
  and exits successfully without exporting a diagram, and the Action treated "no diagram"
  as a failure. A successful dry run is now reported as `result: 0`, and its PR comment
  says that the justification was validated but not executed. With `embed_image: true`,
  nothing is committed or embedded when there is no diagram.
- **Diagrams were silently dropped when the pattern matched more than one.** The Action
  kept only the first file `find` happened to return, so a run using the default
  `diagram: '*'` uploaded one arbitrary diagram (directory-order dependent) and discarded
  the rest. All generated diagrams are now kept: a single diagram is still uploaded
  unzipped, and multiple diagrams are uploaded together as one `jpipe-diagrams` artifact.
  New `diagram_count` and `diagram_dir` outputs expose the full set; `diagram_path` remains
  the primary diagram and is now chosen deterministically (first alphabetically).
- **Artifacts were named `<diagram>_.svg` on non-pull-request runs.** `COMMIT_SHA` came
  solely from `github.event.pull_request.head.sha`, which is empty for `workflow_dispatch`,
  `push` and `schedule`, leaving a dangling underscore. It now falls back to `github.sha`,
  and the suffix is omitted entirely when no SHA is available.
- **The runner's exit code is no longer masked when it produces no diagram.** That branch
  hard-coded `result=1`, so a runner failing with e.g. exit `2` was reported as `1` and the
  Action failed with the wrong code. The captured runner output is now reported on this
  path too — previously the PR comment showed an empty log for exactly the failure you most
  needed to diagnose.
- Diagram collection is limited to the top level of the output directory. It defaults to
  the runner workspace, which also holds the checked-out repository, so the previous
  recursive search could pick up unrelated `.svg` files from the project.
- **`docs/ACTION.md` pointed at a repository that does not exist.** The usage example used
  `jpipe-mcscert/jpipe-runner-action@main`, which 404s; the Action lives at the root of
  `jpipe-mcscert/jpipe-runner`. Anyone copy-pasting the old example got "repository not
  found".
- **`version` input was mis-documented** as a PyPI version (e.g. `0.0.1`). It is resolved as
  a **git ref** (tag such as `v3.5.3`, branch, or SHA).
- The PR comment no longer embeds a broken `![](null)` image when the image URL cannot be
  resolved: `build_comment.sh` now checks its API calls, retries the contents lookup to
  absorb the push/propagation race, assumes *private* when repository visibility is
  unknown (the public URL is guaranteed to 404 for a private repo), and degrades to a
  download link with a warning.

### Changed
- **The Action's `version` input now defaults to `v3.6.0` instead of `main`.** The Action
  used to install whatever runner was on `main` unless told otherwise. `main` will
  eventually hold v4, which this v3 Action cannot drive, so a workflow pinned only with
  `uses: jpipe-mcscert/jpipe-runner@v3.6.0` would have broken with no change on its side.
  It now installs the matching 3.6.0 runner. Workflows that relied on the default to pick
  up new runner changes no longer do; set `version` explicitly to track another ref.
- **The Action now needs a runner that understands `--quiet`, i.e. 3.6.0 or later.** It
  passes the flag on every run, so pinning the Action to `v3.6.0` while pinning its
  `version` input to an older runner (e.g. `v3.5.3`) fails with
  `unrecognized arguments: --quiet`. Leave `version` at its default, or pin both to the
  same tag.
- The diagram artifact is now uploaded **unzipped** (`upload-artifact` direct upload), so
  downloading it gives the image itself instead of a `.zip`.
  **Requires an Actions runner ≥ 2.327.1 (Node 24)** — GitHub-hosted runners are fine;
  self-hosted runners must be updated.
  Note: `gh run download` assumes artifacts are zips and fails on unzipped artifacts
  (`zip: not a valid zip file`); use the REST artifact endpoint instead. Browser downloads
  are unaffected. See the FAQ in `docs/ACTION.md`.
- The artifact upload is skipped when no diagram was produced, instead of failing the step.
- Rewrote `docs/ACTION.md` around usage rather than an option dump: summary, quick start,
  recipes, FAQ, with a complete input/output reference at the end. The Action's outputs
  (`result`, `diagram_path`, `pr_comment_id`) are now documented, and the permissions
  guidance is corrected — `contents: write` is needed **only** for `embed_image: true`.
- **Much quieter Action logs.** The dependency install no longer floods the workflow log:
  the step is wrapped in a collapsible group, `graphviz` is skipped entirely when `dot` is
  already on the runner, and apt/pip run quietly (~300 lines of `apt`/`dpkg` output and the
  pip progress chatter are gone). Errors and non-zero exits are still reported, so failures
  remain diagnosable.

### CI
- Bumped the last Node 20-era pins, in the root `action.yml` (missed by the 3.5.3 sweep,
  which only covered `.github/`): `setup-python@v6`, `upload-artifact@v7`,
  `github-script@v9`.
- Marked `script/action/*.sh` executable in git and dropped the four redundant `chmod +x`
  lines from `action.yml`.

_Contributors: Corentin Veillard (@corentinVei), Sébastien Mosser._

## [3.5.3] - 2026-07-18

### Fixed
- **PPA changelog no longer ships the packaging placeholder.** The release
  workflow now regenerates `debian/changelog` from scratch per Ubuntu series
  (`dch --create`) instead of prepending to the committed `0.0.0` base entry,
  which previously leaked into the source package and onto Launchpad.

### CI
- Bumped all GitHub Actions to their current Node 24 majors
  (`checkout@v5`, `setup-python@v6`, `upload-artifact@v7`, `download-artifact@v8`,
  `cache@v6`, `configure-pages@v6`, `upload-pages-artifact@v5`, `deploy-pages@v5`,
  `github-script@v9`, `softprops/action-gh-release@v3`) to clear the Node 20
  deprecation warnings.

## [3.5.2] - 2026-07-18

### Packaging / CI
- **Overhauled the release pipeline** to mirror the sibling `jpipe-compiler`,
  cutting `release.yml` roughly in half and removing two failure modes.
- Replaced the stdeb-generated Debian source tree with a committed static
  `debian/` directory (`control`, `rules`, `changelog`, `copyright`,
  `source/format`). `dpkg-buildpackage` now builds the source package directly;
  `script/build-deb.sh` and `stdeb.cfg` are removed.
- Moved the Ubuntu series list out of the shell script and into a
  `strategy.matrix` in `release.yml`, so each series builds and uploads in its own
  isolated, parallel job.
- **Dropped the `jammy` (22.04) PPA target.** It ships Python 3.10, but the project
  requires `>=3.11` (the pinned `networkx 3.5` will not install on 3.10), so the
  old jammy `.deb` was building against an incompatible networkx. The PPA now
  targets `noble`, `questing`, `resolute`, and `debian/control` enforces the floor
  via `X-Python3-Version: >= 3.11` (Depends now carries `python3 (>= 3.11~)`
  instead of a floorless `python3:any`).
- Added `python3-jsonschema` to the Debian runtime `Depends` (it was missing from
  the old `stdeb.cfg`) and shipped the JSON schema via `package_data`.
- Fixed the PPA upload that could **block indefinitely**: dropped the anonymous
  FTP `dput` configuration in favour of plain `dput ppa:` (default transport) per
  distro. `script/publish-ppa.sh` is removed.
- Decoupled the publish jobs (PyPI, PPA, Homebrew, docs) so a single flaky PPA
  upload no longer blocks unrelated publishes; PPA and Homebrew are gated to skip
  pre-release tags.
- Extracted the repeated Python/Poetry/graphviz setup into a
  `.github/actions/setup-python-env` composite action, reused by `ci.yml` and the
  release build jobs; removed the dangling `script/apt-packages.txt` cache key.

## [3.5.1] - 2026-07-18

### Packaging
- Add the `questing` and `resolute` Ubuntu series to the PPA build matrix
  (`script/build-deb.sh`).
- Make the PPA upload (`script/publish-ppa.sh`) resilient: retry transient
  Launchpad upload errors, tolerate already-uploaded distros, and continue past a
  single failure so the Homebrew publish is not skipped.
- Re-release to complete the PPA and Homebrew publish that failed during 3.5.0
  (transient Launchpad `550` upload error). No functional code changes since 3.5.0.

_Contributors: Sébastien Mosser._

## [3.5.0] - 2026-07-18

### ⚠️ Breaking
- **GitHub Action input `python_path` changed meaning.** It now specifies one or
  more extra folders to add to Python's module search path (passed as
  `--python-path`), instead of selecting the Python interpreter. Interpreter
  selection has moved to the new `python_exec_path` input. Workflows that set
  `python_path` to a Python executable must rename that input to
  `python_exec_path` (#83, #95).

### Added
- New GitHub Action input `python_exec_path` to select the Python interpreter
  used to run jpipe-runner (#83).
- Suffix matching for `@jpipe_link` resolution, allowing functions to be bound by
  the tail of a qualified name (#96).
- Alias binding and suffix binding for `@jpipe_link`, with end-to-end coverage (#95).
- End-to-end integration tests exercising the GitHub Action (#90).

### Changed
- Refactored error handling for action inputs and log evaluation (#92).
- Log-grouping helper reworked behind an abstract interface (#87).
- Python-path default handling moved into a custom `argparse` action (#83).
- CI push triggers, import resolution, and alias handling improvements (#95).

### Fixed
- Local imports failing inside files loaded via the library loader (#76).
- Removed an unsupported deprecated parameter from `AppendElseDefaultAction` (#85, #86).

### Security
- Fixed a command-injection / quoting flaw in the GitHub Action runner script
  (`script/action/run_jpipe.sh`): the `jpipe_runner` command is now built as an
  argument array and executed directly instead of assembling a string and running
  it through `eval`. Action input values (variables, libraries, python paths) are
  passed as literal arguments and can no longer break quoting or execute shell
  code. Added a regression test in `tests/action/test_run_jpipe_script.py`
  (PR #97 review).

_Contributors: Corentin Veillard (@corentinVei), Sébastien Mosser._

## [3.4.1] - 2026-04-26

### Changed
- Refactored the validation layer and improved error handling (#73).

### Fixed
- Debian build: skip `dh_auto_test` to avoid a networkx import failure.
- Homebrew: build `rpds-py` from source with a Rust build dependency.
- Homebrew formula generation: prefer pre-built wheels over sdist.
- `update-homebrew`: install Poetry dependencies and guard against empty `RESOURCES`.

_Contributors: Sébastien Mosser._

## [3.4.0] - 2026-04-21

### Added
- `@jpipe_link` decorator for explicit binding of functions to pipeline nodes (#72).
- Validation of justification JSON files against a declarative JSON Schema (#71).

### Changed
- Documentation: removed all references to the decommissioned GUI.

_Contributors: Sébastien Mosser._

## [3.3.0] - 2026-04-17

### Changed
- Switched to pure-Python graphviz and fixed PPA build dependencies (#70).

### Fixed
- Release/Debian build: install `python3-tomli` via apt rather than pip.

_Contributors: Sébastien Mosser._

## [3.2.0] - 2026-04-17

### Changed
- Documentation improvements, logger fixes, and setup refactor (#69).

_Contributors: Sébastien Mosser._

## [3.1.0] - 2026-03-01

### Changed
- General maintenance release (#62).

_Contributors: Baptiste Lacroix._

## [3.0.1] - 2025-08-18

### Added
- Branding information for the GitHub Action.

_Contributors: Baptiste Lacroix._

## [3.0.0] - 2025-08-08

### Added
- Support for GitHub Actions log grouping (#7).

_Contributors: Baptiste Lacroix, Nicolas Lacroix._

## [2.0.0] - 2025-07-09

### Added
- User-specified variables injected into the runtime context.
- Execution workflow GUI for running pipelines interactively.
- Validators: duplicate-producer, produced-but-not-consumed, and a declarative
  justification JSON-schema validator, with unit tests (#21, #23, #24, #25).
- Multi-format diagram export (SVG and others) with status-based node/edge
  colouring and improved sub-conclusion styling (#14).
- Clearer error messages — including a specific message when a function returns a
  non-boolean value.

### Changed
- Full automated release pipeline: builds and publishes to PyPI (and TestPyPI),
  the Ubuntu PPA on Launchpad, and Homebrew, with Debian (`stdeb`) packaging and
  CI caching (#15).

### Fixed
- GitHub Action continues to the PR comment step even when `jpipe-runner` exits
  with an error.
- Config loading when a function only produces (and consumes nothing) (#9).
- Diagram download path and Graphviz install ordering in the action.

_Contributors: Baptiste Lacroix._

## [1.0.0] - 2025-03-17

### Added
- GitHub Actions log grouping for cleaner CI output (#7, #8).
- Custom Python-path support in the action (#4) and a `version` option.
- Example justification diagrams with a dedicated README (#2) and a Mermaid
  architecture flowchart (#5).
- Citation (BibTeX) metadata and future JSON helper functions.

### Changed
- Improved the `justify` process (#6) and snake_case conversion.
- Made Graphviz an optional dependency (#3).
- Raised the minimum supported Python to 3.10.

_Contributors: Jason Lyu, Sébastien Mosser, Nicolas Lacroix._

## [0.0.1] - 2025-01-06

### Added
- Initial implementation: the Lark-based jPipe grammar and parser, the runtime
  module, the core transformer and model/enum definitions, the exception
  hierarchy, a demo `action.yml`, and example justification diagrams.

_Contributors: Jason Lyu._

[Unreleased]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v4.6.0...HEAD
[4.6.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v4.5.0...v4.6.0
[4.5.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v4.4.0...v4.5.0
[4.4.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v4.3.0...v4.4.0
[4.3.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v4.2.0...v4.3.0
[4.2.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v4.1.0...v4.2.0
[4.1.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v4.0.0...v4.1.0
[4.0.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.6.0...v4.0.0
[3.6.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.5.3...v3.6.0
[3.5.3]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.5.2...v3.5.3
[3.5.2]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.5.1...v3.5.2
[3.5.1]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.5.0...v3.5.1
[3.5.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.4.1...v3.5.0
[3.4.1]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.4.0...v3.4.1
[3.4.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.3.0...v3.4.0
[3.3.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.0.1...v3.1.0
[3.0.1]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v3.0.0...v3.0.1
[3.0.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/v2.0.0...v3.0.0
[2.0.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/1.0.0...v2.0.0
[1.0.0]: https://github.com/jpipe-mcscert/jpipe-runner/compare/0.0.1...1.0.0
[0.0.1]: https://github.com/jpipe-mcscert/jpipe-runner/releases/tag/0.0.1
