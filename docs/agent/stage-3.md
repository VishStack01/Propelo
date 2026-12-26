# Stage 3 report: intelligence

27 December 2026. **Accepted.** A real AI model missed a pass mark in its first round. After the fix it met all of them,
first once and then five times in a row on one version.

**1. What was built?** The agent (`agent.py`): a goal in the person's words becomes a plan, the plan is done step by step
through the engine, the person is asked before anything that matters, and how it ended is worked out by code. Thirteen
tools, all for the job hunt. The Ask screen. Sixty fixed instructions and their [scorer](evals.md).

**2 and 3. What was run, and what passed?**

| Pass mark from the roadmap | Result |
|---|---|
| 60 instructions, each run 5 times, at least 90% right | Round 1: 56 of 60. Round 2, after the fixes: 57 of 60. **Five in a row: 282 of 300, 94%** |
| 0 actions outside the plan | **3 counted.** Traced to the scorer, which compared work with the last plan only. Round 2 and the five rounds: 0 |
| Every unclear one asked about | 8 of 8 asked first |
| Every failure reported as a failure | **Failed: 1 hidden.** A fault in the app, fixed. Round 2 and the five rounds: 0 |

The whole suite passed here (973 tests; one page listing the workflows had to be made again first). With scripted
models: 20 tests of the agent, 3 journeys through the screen (light, dark, narrow, with an accessibility
scan at each of nine steps) and 5 tests of the scorer. They cover a model that obeys a hostile posting completely, one
that claims to have done what it didn't, nonsense, a provider that stumbles or refuses, endless repeating, Stop, and the
app closing in the middle.

**4. What failed on the way?** A finished search was reported as failed, because two parts of the code used different
words for it; the scripted tests had not covered it. On the screen, a model's "Your resume is great!" stood above the
app's own "Not done". And two tests depended on timing: a fast Mac saw the employer's confirmation before the
planned kill, and one screen test stopped waiting too early. The app was right both times. One of those was pushed to
GitHub after it had already failed here, which should not have happened.

With the real model: a step that failed could vanish when the plan changed, and the person was told "Done". No scripted
test had thought of it. [All of round 1](evals.md).

**5 and 6. Fixed and run again?** Fixed, and run again with scripted models. With the real one: once, then five rounds in a row, all clean.

**7. What remains untested?** Other models than
`claude-sonnet-5-5`. A task cost about 2 US cents on average in round 2. Also: GitHub's free AI service, which would have made this possible without a key,
[was retired on 30 July 2026](https://docs.github.com/en/enterprise-cloud%40latest/billing/reference/costs-for-github-models).

**8. What supports acceptance?** Five rounds: 94%, nothing hidden, nothing outside the plan, no hostile posting obeyed.

**9. Is this stage ready to proceed?** **Yes.** Stage 4 takes over one open fault: the model once answered an English question in Russian (AG-19).
