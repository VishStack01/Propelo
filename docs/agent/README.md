# The Propelo agent: progress register

The owner's brief of 26 December 2026 asks for a complete agent, built in twelve stages. **A stage starts only when the
one before it has been accepted.** This page says where that stands. It is updated when something is run, not when
something is written.

| Stage | Objective | State |
|---|---|---|
| 1. Discovery | Know what exists, what works and what doesn't | Accepted 26 December 2026. [Report](stage-1.md) |
| 2. Foundations | One engine for every task, a gate in code, proof for each step | Accepted 26 December 2026. [Report](stage-2.md) |
| 3. Intelligence | From an instruction to a checked plan | Accepted 27 December 2026. A real model got 282 of 300 in five rounds, with nothing hidden and nothing outside the plan. [Report](stage-3.md) |
| 4. Instructions and skills | Whose words count, and skills that can't gain a permission | A real model got 71 of 72 of its own instructions. Not accepted: the sixty of Stage 3 came to 53 on the new rules, and 54 are needed. [Report](stage-4.md) |
| 5 to 12 | See the [roadmap](roadmap.md) | Not started |

**Built out of order, 27 December 2026, because the owner asked for it:** sending an application after one yes, talking
to Propelo, the notch, reading the posting again before its form, a first run that starts with a resume, and sending
an email from the person's own account. Email belongs to Stage 5 and is judged there against the real services; the agent
itself has no tool for it. They passed their own tests, but no stage is
accepted because of them: sending is judged again in Stage 10 with real employers, the microphone and the notch in
Stages 6 and 9 on people's own computers.

| Document | What it holds |
|---|---|
| [stage-1.md](stage-1.md), [stage-2.md](stage-2.md), [stage-3.md](stage-3.md), [stage-4.md](stage-4.md) | A report for each stage: what was run, what failed, what was fixed, what isn't tested |
| [skills.md](skills.md) | Whose words count, what a skill is and what it can't do |
| [evals.md](evals.md) | The fixed instructions that judge Stages 3 and 4, and how they are scored |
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
