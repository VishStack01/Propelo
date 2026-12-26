# The Propelo agent: progress register

The owner's brief of 26 December 2026 asks for a complete agent, built in twelve stages. **A stage starts only when the
one before it has been accepted.** This page says where that stands. It is updated when something is run, not when
something is written.

| Stage | Objective | State |
|---|---|---|
| 1. Discovery | Know what exists, what works and what doesn't | Accepted 26 December 2026. [Report](stage-1.md) |
| 2. Foundations | One engine for every task, a gate in code, proof for each step | Accepted 26 December 2026. [Report](stage-2.md) |
| 3. Intelligence | From an instruction to a checked plan | **Not accepted yet. A real model got 57 of 60 in round 2, with nothing hidden and nothing outside the plan. Five rounds on one version are needed.** [Report](stage-3.md) |
| 4 to 12 | See the [roadmap](roadmap.md) | Not started |

| Document | What it holds |
|---|---|
| [stage-1.md](stage-1.md), [stage-2.md](stage-2.md), [stage-3.md](stage-3.md) | A report for each stage: what was run, what failed, what was fixed, what isn't tested |
| [evals.md](evals.md) | The sixty instructions that judge Stage 3, and how they are scored |
| [contracts.md](contracts.md) | How the layers talk to each other, and what the gate always refuses |
| [adr-0001-model-loop.md](adr-0001-model-loop.md) | Why our own model turn and not a framework, with measurements |
| [feature-matrix.csv](feature-matrix.csv) | Every feature with its tests, evidence, limits and status |
| [issues.md](issues.md) | Known problems by severity |
| [dependencies.md](dependencies.md) | What was considered, its licence and size, and what is proposed |
| [roadmap.md](roadmap.md) | Stages 2 to 12, each with pass marks that are numbers |

## What the words mean

| Status | Meaning |
|---|---|
| BUILT | The code exists |
| FUNCTIONAL | It was run and met its acceptance criteria |
| PRODUCTION-READY | It also passed failure, security, speed, recovery and real-world tests |
| NOT TESTED | There isn't enough evidence that it works |
| FAILED | A test or criterion did not pass |
| BLOCKED | It can't be checked until something outside the code is supplied |
| NOT BUILT | Added to the brief's six, because a missing feature is none of them |

`tests/test_agent_docs.py` fails if a status is not on this list, if a feature is called FUNCTIONAL without naming a
test that exists, or if anything is called PRODUCTION-READY without real-world evidence.
