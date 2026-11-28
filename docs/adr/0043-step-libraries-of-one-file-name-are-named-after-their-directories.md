---
status: accepted
date: 2026-11-28
decision-makers: Sébastien Mosser
---

# ADR-0043: Step libraries of one file name are named after their directories

## Context and Problem Statement

Each step library is imported as the module named after its file
([ADR-0020](0020-importing-step-libraries.md)): `steps.py` is the module `steps`, and
reports name its steps `steps.the_test_suite_passes`. Two step libraries with the same file
name cannot both be that module, so the run refused them before importing anything:

```
I01E error: 2 step libraries are named 'steps': tested/steps.py, documented/steps.py
  fix: Rename the step library's file: its name, without '.py', is the name of its module.
```

That was right compared with v3, which imported both and used the first one's functions.
But it stood where step libraries are reused (#205). A composed model runs the step
libraries written apart for each model it was composed from, and their authors had no
reason not to call them `steps.py`: the integrator had to rename files they may not own.

How should two step libraries with one file name be imported, without guessing and without
renaming what works today?

## Decision Drivers

- **No silent first-wins** (ADR-0020): two step libraries never share a module.
- **A run that works today is unchanged**: its steps keep their names, in reports and in
  the baselines of `--incremental`.
- **A step library is a normal Python module**: a dataclass, `pickle` and a self-import
  work.

## Considered Options

1. Keep refusing, and document renaming.
2. Name the step libraries whose file names clash after the end of their directory, as a
   flat name: `tested_steps`.
3. The same, as a dotted name: `tested.steps`.
4. Name every step library after its path.

## Decision Outcome

Chosen option: **2, a flat name, for the clashing step libraries only**.

- **A step library whose file name is unique keeps its name**: `release.py` is `release`.
- **Step libraries with the same file name are each named after that name and the fewest
  directories, from the end of its path, that no other of them ends with**, joined by `_`:
  `tested/steps.py` and `documented/steps.py` are `tested_steps` and `documented_steps`;
  `a/x/steps.py`, `b/x/steps.py` and `c/steps.py` are `a_x_steps`, `b_x_steps` and
  `c_steps`. Their steps are named accordingly in every report.
- **The directories are counted from the working directory**, the run's root, so that a
  step library has the same name on every machine, whatever the directory the project
  was checked out in. One with no directory below the root, such as `steps.py` beside
  `sub/steps.py`, keeps its file's name: they are `steps` and `sub_steps`.
- **A flat name, not a dotted one.** `tested.steps` would need a parent module `tested` in
  `sys.modules`, which may clash with a real package (a directory called `tests` is
  common), and `pickle` imports that parent. A flat name needs nothing more than the file's.
- **`I01E` keeps its other cases, for the name a module gets**: one that is not a Python
  identifier (a directory called `my-tests`), one that another module already has (a real
  `tested_steps`), or two step libraries that cannot be told apart. Its fix then says to
  rename the file or its directory.
- **A step library named after its directory is importable by that name from the start
  of the run**, whatever the order the step libraries are given in: another one may
  `import documented_steps` before its turn, and it is then imported once, there, not
  again. No directory of `sys.path` holds a `documented_steps.py`, so the runner finds it
  itself while the run lasts.
- **No step library is the module of the bare name** when its file name clashes. One that
  imports another by it, `import steps`, fails as any import of a missing module does
  (`I02E`, `ModuleNotFoundError`): it imports the other by its module's name, or the files
  get names of their own.
- **The python path rule of ADR-0020 applies to the bare name only**: a step library found
  on the python path under its own name is the same module. A step library named after its
  directory is never that module, and a module `steps` on the python path is then another
  module, not a clash.

This amends [ADR-0020](0020-importing-step-libraries.md), which refused two step libraries
with the same file name.

### Consequences

- Good, because step libraries written apart for separate models run together, as they
  are, in the model composed from them.
- Good, because nothing changes for a run without two step libraries of one file name.
- Bad, because adding a step library can rename another's steps: a second `steps.py` turns
  `steps.f` into `tested_steps.f`. An incremental run then runs those steps again, once.
- Bad, because a step library that imported another by its file's name must import it by
  its module's name once their names clash.

### Confirmation

- `tests/unit/test_libraries.py` checks the names, that the bare name is not registered,
  that importing it is `I02E`, and that a module of the bare name on the python path is
  not a clash.
- `tests/unit/test_authoring_doc.py` checks the names `docs/authoring.md` shows.

## Pros and Cons of the Options

### 1. Keep refusing

- Good, because nothing changes.
- Bad, because the integrator renames files written by someone else.

### 2. A flat name, for the clashing step libraries

- Good, because no parent module is needed, and only the step libraries that clashed are
  renamed: those whose runs were refused.
- Bad, because the name of a step library can depend on the others of the run.

### 3. A dotted name

- Good, because it reads like the path.
- Bad, because its parent module can clash with a real package, and `pickle` imports it.

### 4. Every step library named after its path

- Good, because a step library's name never depends on the others.
- Bad, because every step of every report is renamed, and every incremental baseline runs
  again.

## More Information

- #205, where the question was raised.
- [ADR-0020](0020-importing-step-libraries.md), amended by this record.
