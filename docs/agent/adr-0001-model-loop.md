# Decision 1: our own model turn, not a framework

26 December 2026, Stage 2. Accepted.

**Question.** What sits between the engine and a model that can ask for tools?

**Tried.** `propelo/desktop/models.py` (ours) and Pydantic AI 2.84.0, on the same job with the same stand-in providers
(`desktop/trials/loops.py`): look at a job, try to send a message, be told no, and say so.

| Measured | Ours | Pydantic AI with the providers we need |
|---|---|---|
| Finished the job, five providers | 5 of 5 | 5 of 5 |
| Kept the signed parts two providers require | Yes | Yes |
| Nonsense from the provider | One kind of error, five of five | Three kinds; one was a crash inside the library |
| Sent the key on when redirected | No | No |
| Packages added, size | 0 | 38, 110 MB unpacked |
| Time to load, memory | 0.04 s, 24 MB | 1.75 s, 161 MB |
| Talks to anyone else | No | Says it checks for updates daily unless told not to |
| Open security reports in its packages | None to have | None on this date |

**Decision.** Ours. The engine already does what a framework is for: steps, approval, proof and carrying on. What is
left is one request and one reply.

**What we give up.** Someone else following five changing formats. If keeping up costs more than a day a month, look again.

**How sure.** The stand-ins were written by us. As a check, the requests both sent were compared for Anthropic, OpenAI
and Gemini, and they have the same shape. **No real provider has been asked yet.** Stage 3 does that.
