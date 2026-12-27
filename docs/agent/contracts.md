# Contracts: how the layers talk to each other

Decided in Stage 2, 26 December 2026. The code is `propelo/desktop/engine.py`. Only five things cross between layers.

| Thing | What it is | Who makes it |
|---|---|---|
| **Task** | Something a person wants done, with a goal in one sentence | The window, on a person's press. Later a model may draft one |
| **Step** | One use of one tool, with its exact details. Written down before it starts and again when it ends | The engine |
| **Tool** | What can be done: its scope, the place it touches, whether repeating is harmless, how the result is checked, and how to settle it after a crash | Code only |
| **Grant** | A person's yes. It covers one scope, one place and exactly the details they were shown, for one task, once | Only code that runs when a button is pressed |
| **Proof** | Why we believe a step worked: yes, no, or nobody knows | The tool's own check, or the person |

## States

A **task** is running, waiting, unsure, done, stopped or failed. The last three are final.
A **step** is ready, waiting, doing, done, failed, unsure, refused or dropped.
"Nobody knows" is always **unsure**. It is never shown as done.

## The gate

Every step passes the gate first, whoever asked for it. Its answers, also the refusals, are written down.

| The gate says | When |
|---|---|
| **Refuse** | The scope is on the never list; the task is over; the details are wrong; or it can happen only once and did, or may have |
| **Ask** | The scope touches the outside world and there is no unused grant for exactly this |
| **Allow** | The scope only touches Propelo's own list, or there is a grant |

**Never, whoever asks:** making accounts, solving captchas, reading secrets, sending as the person on
LinkedIn, and sites that forbid software. There is no setting for these, and a test tries to grant each one.

**Pressing Submit** was on that list until 27 December 2026. The owner then chose: ask, for one job, once. A yes is sealed
to every answer in the form. The form is read again just before the press, and anything different voids the yes.

## Skills

A skill is words, so it isn't one of the five things. The gate doesn't know that skills exist. Reading one is a step,
`skill.read`, with a scope that needs no yes. An added skill narrows the tools; no skill, setting or standing wish can
widen them or make a grant. [More](skills.md).

## After a crash

| The step was under way and | Then |
|---|---|
| repeating it is harmless | it is done again |
| its tool can look and see | it is settled by what it sees |
| neither | it is unsure, and the person is asked |

## Applying to a job, as steps

| Step | Scope | Needs a yes | Repeat | Proof |
|---|---|---|---|---|
| `posting.read` | web:read | No | Harmless | The posting's own sentences, or that it couldn't be read |
| `page.open` | web:open | Yes: Start the application | Harmless | The page is open |
| `form.read` | web:read | No | Harmless | The questions read |
| `form.type` | form:type | Yes: Fill in the form, for exactly the answers on the screen | No | Read back from the form |
| `application.send` | form:submit | Yes: Send it, or Fill it in and send, for exactly what the form holds | Once ever for each job. If the form says no, nothing was sent and a new yes is needed | The form closed after one press; the employer's words settle it |
| `application.submitted` | web:read | No. It watches the form, whoever presses Submit | Once ever for each job | The employer's own words |
| `job.record` | jobs:write | No | Harmless | Moved to Applied |

What is typed is not copied into a step, only counted and sealed. The record of what was in the form is kept with
`application.submitted` and is deleted with everything else.
