# Stage 2 report: foundations

26 December 2026, branch `feat/core-hunt`. The owner answered the proposed roadmap with "Complete it!", which was taken
as approval to go on.

**1. What was built?** The engine (`engine.py`), its tables, the written [contracts](contracts.md), applying moved onto
it, and one model turn with tools (`models.py`), chosen in a [trial](adr-0001-model-loop.md). Nothing in the window uses
a model with tools yet.

**2 and 3. What was run, and what passed?**

| Pass mark from the roadmap | Result |
|---|---|
| All of today's tests still pass | 945 passed, 0 failed here, and the full suite passed on GitHub |
| The app is killed at every step in turn and no step ever runs twice | A real process with real Chrome, killed without warning at **each of its 42 writes to the disk**, while the form waited for the person, and just after they pressed Submit: **44 of 44**. The employer received one application each time, and what the app said on opening again was true or a question |
| No High security report open in a new package | No package was added. The 66 in the two candidates (Pydantic AI and MCP) were looked up on PyPI: none open |
| Installer grows by less than 15 MB | The packed app service grew by 18 KB, to 20.2 MB |

**4. What failed on the way?** After some kills a step stayed "ready" in a task that was over. And the first version of
the kill test missed the most dangerous moment, because nothing is written while the person presses Submit.

**5 and 6. Fixed and run again?** Yes, both. The full kill run was repeated from the start.

**7. What remains untested?** Everything in the Stage 1 list that needs a person or a real provider. The kill run was on
Linux with every write; GitHub's Macs take every sixth write and the two dangerous moments. Losing power, not only the
app, was not tried. A half-answered form still starts again after a crash; carrying on is Stage 7.

**8. What supports acceptance?** `tests/test_desktop_engine.py`, `tests/kill_driver.py`, `tests/test_desktop_models.py`.
To repeat the full kill run: `PROPELO_KILL=1 python -m pytest -s tests/test_desktop_engine.py -k killed` (four minutes).

**9. Is this stage ready to proceed?** Yes. Checked on GitHub on commit d77f856: 31 form and engine tests in real
Chrome passed on an Apple Mac and on an Intel Mac, none skipped, including being killed in the middle; the Windows build
passed; so did the full suite on three Python versions. Accepted 26 December 2026.
