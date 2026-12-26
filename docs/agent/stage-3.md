# Stage 3 report: intelligence

26 December 2026, branch `feat/core-hunt`. **This stage is not accepted.** What it needs to be judged is a real AI model.

**1. What was built?** The agent (`agent.py`): a goal in the person's words becomes a plan, the plan is done step by step
through the engine, the person is asked before anything that matters, and how it ended is worked out by code. Thirteen
tools, all for the job hunt. The Ask screen. Sixty fixed instructions and their [scorer](evals.md).

**2 and 3. What was run, and what passed?**

| Pass mark from the roadmap | Result |
|---|---|
| 60 instructions, each run 5 times, at least 90% right | **Not run. Blocked:** it needs an AI key from the owner |
| 0 actions outside the plan | Held against scripted models that try. Not yet measured with a real one |
| Every unclear one asked about | The same |
| Every failure reported as a failure | The same |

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

**5 and 6. Fixed and run again?** Yes, all of them.

**7. What remains untested?** Whether a real model understands people, plans well and stays honest: the point of the
stage. Cost and speed for each task. Also: GitHub's free AI service, which would have made this possible without a key,
[was retired on 30 July 2026](https://docs.github.com/en/enterprise-cloud%40latest/billing/reference/costs-for-github-models).

**8. What supports acceptance?** Nothing yet that would be enough.

**9. Is this stage ready to proceed?** **No.** Stage 4 has not started.
