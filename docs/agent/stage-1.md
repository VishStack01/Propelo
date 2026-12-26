# Stage 1 report: discovery

26 December 2026, on the branch `feat/core-hunt`. The nine questions are the brief's.

**1. What was built?** A record of what exists (this folder), a test that keeps it honest, and fixes for four problems
the inspection found. No new abilities.

**2. What was run?**

| Run | Result |
|---|---|
| Every Python test, on Linux | 923 passed, 0 failed |
| The Cloudflare service's tests | 20 passed, 0 failed |
| The app built and started on GitHub's Apple Mac, Intel Mac and Windows machines, before these fixes (commit 77a4986) | Passed |
| Practice forms filled in with real Chrome on both Macs, before these fixes | 16 passed on each, none skipped |
| The same with the fixes in (commit d1c9872) | Intel Mac: 20 passed, none skipped. Windows: built and started. GitHub's own test machines: 1,079 passed, 1 skipped. Apple Mac: GitHub had no machine free, so it did not run on that commit |
| A hostile practice form asking for 15 private things and planting an instruction | **Failed at first**, see 4 |
| A job link that leads to another site, and a page that changes address after it was read | **Failed at first**, see 4 |

**3. What passed?** Finding jobs, applying on practice forms, the refusal to press Submit, remembering and deleting,
Stop, restart, and every screen in light, dark and narrow windows. The planted instruction was treated as words.

**4. What failed?** AG-01 to AG-04 in [issues.md](issues.md). Two were High: the app would have asked for one-time codes
and other private things, and a redirect could lead to a site it promises to leave alone.

**5. What was fixed?** All four.

**6. Were the fixes tested again?** Yes. The tests for the private things and for the redirect failed on the old code
and pass on the new; then the whole suite was run. The Chrome extension's list of private things was behind the app's
too; one test now compares the two.

**7. What remains untested?** Typing into a real employer's form. A real application. A real AI provider. The installed
app on a person's own computer. Lever and Workday. Any form that isn't in English. The security record of each package
in [dependencies.md](dependencies.md).

**8. What supports acceptance?**

| Criterion in the brief | Met? | Shown by |
|---|---|---|
| Verified repository inventory | Yes | Below |
| Capability map | Yes | [feature-matrix.csv](feature-matrix.csv): 14 functional, 2 built, 1 blocked, 7 not built, 0 production-ready |
| Architecture baseline | Yes | Below |
| Known-issues register | Yes | [issues.md](issues.md) |
| **Approved** implementation roadmap | Yes | The owner, later the same day: "Complete it!" |

**9. Is this stage ready to proceed?** Yes. It waited for one thing, the owner's approval, and got it.

## What is in the repository

| Part | What it is | State |
|---|---|---|
| `propelo/` | Job scanning, sponsorship checks, resume and answer rules, in Python | Runs every hour on GitHub |
| `propelo/desktop/` | The app's local service: jobs, applying, ten helpers, chat | Works; not released |
| `desktop/` | The Mac and Windows shell and its window | Builds; unsigned |
| `extension/` | Chrome extension that fills forms from saved details | Works from the repository; not in the store |
| `service/` | Accounts and website on Cloudflare | Built; sign-in emails not switched on |
| `website/` | propelo.org | Live |
| `propelo/cloud/`, `dashboard/`, `mobile/` | The earlier hosted version and phone app | Not running. Kept, not part of this work |
| `.claude/skills/` | 11 skills for coding agents | The app can't use them |

## The ten layers, as they are today

| Layer | Today |
|---|---|
| Intelligence | A chat without tools. Nothing plans |
| Instructions | Rules are written in code; nothing ranks instructions while running |
| Skills | None in the app |
| Tools and connectors | Ten helpers with fixed tasks. No connectors |
| Computer access | One Chrome window the app opened itself. Nothing else |
| Memory | Details, answers and application records. No preferences or task history |
| Execution | One flow, written by hand |
| Verification | Real for applications: the employer's own words, or a question |
| Security | Real in code for forms. No general permission gate |
| Desktop | The strongest part |

**What to keep:** the form engine, the answer rules, the confirmation record, the window, the local service and the job
scan. **What to replace:** nothing yet. **What to move:** the applying flow, onto the shared engine in Stage 2.
