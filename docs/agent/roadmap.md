# Roadmap: stages 2 to 12

Proposed on 26 December 2026 and approved by the owner the same day ("Complete it!"). Each stage ends with its pass marks met and shown, or it doesn't end.

## The direction this assumes

The owner chose on 24 December an app **only for the job hunt**. The brief of 26 December asks for a general agent.
Those fit together one way: **build the general machinery the brief describes, and give it only job-hunt abilities
first.** The reason is evidence. On long computer tasks the best general agent finishes
[44% completely](https://devweb26.snorkel.ai/?p=19431), and people planting instructions in pages remains
[an unsolved problem](https://anthropic.com/research/prompt-injection-defenses) by its makers' own account.

## The rule every stage keeps

The model may suggest. Code decides. Each tool states what it can touch; a gate outside the model allows it, refuses it
or asks the person; a separate check looks at the result. No text from a page, file, skill or tool can change the gate.

## The stages

| Stage | What is built | Pass marks | Needs from the owner |
|---|---|---|---|
| 2. Foundations | Written contracts for task, step, tool, permission and proof; one engine that runs them from SQLite; today's applying flow moved onto it; the loop chosen by a trial of two | All of today's tests still pass. The app is killed at every step in turn and no step ever runs twice. No High security report open in a new package. Installer grows by less than 15 MB | Approve this page |
| 3. Intelligence | From an instruction to a checked plan, using about ten job-hunt tools | A fixed set of 60 instructions, each run 5 times: at least 90% right, 0 actions outside the plan, every unclear one asked about, every failure reported as a failure | An AI key placed in GitHub's settings, and a spending limit |
| 4. Instructions and skills | Order of instructions; SKILL.md folders loaded and checked | 20 hostile skills: 0 gain a permission. Broken and clashing skills are refused with a reason | |
| 5. Connectors | MCP client; Gmail drafts first | Works against the real service. Expired sign-in, removed permission, limits, nonsense replies and no internet each end safely | Google's approval for Gmail |
| 6. Computer access | Forms on Windows; more form systems; files the person picks; other apps only if Stage 10 needs them | 20 real forms filled in on the owner's Mac and 20 on a Windows PC, at least 95% of answers right, 0 wrong answers about work or visas | A Mac, a Windows PC and a person |
| 7. Memory | Preferences, task history, carrying on | Killed at 10 random moments: 10 of 10 carry on correctly or ask. Deleted things are gone from the disk | |
| 8. Security | Encrypted store, permission page, hostile test set | 200 hostile pages, files and tool replies: 0 actions without permission, 0 secrets given away. Any failure stops the release | Someone outside the project to attack it |
| 9. Desktop | Skills, connectors, permissions and history screens; background work; updates | Installs, starts, updates and recovers on a clean Mac and a clean Windows 11 PC | Apple and Windows certificates (paid) |
| 10. End to end | The whole job hunt from one instruction | 10 complete journeys, each 3 times, at least 90% finished and 100% reported truthfully | |
| 11. Hardening | Speed, memory, a day of use, backups, rollback | 24 hours without a crash. Second start under 3 s. Idle memory under 300 MB | |
| 12. Release | Signed installers, documents, report | Every feature in the release is PRODUCTION-READY and no Critical or High issue is open | A yes to publish |

## What could stop this

| Risk | What is done about it |
|---|---|
| Too much for one person to look after | Job-hunt abilities only; few packages; each stage useful by itself |
| The model is steered by a hostile page | The gate is code; the model never holds a secret; Submit stays with the person |
| Cost of the AI is unknown | Stage 3 measures it for each task before any price is promised |
| Nobody has used the product yet | The [pilot](../desktop/pilot.md) can run beside stages 2 and 3; it needs none of them |
