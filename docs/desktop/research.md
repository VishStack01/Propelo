# Reference products and what their users complain about

Read on 2 December 2026. Each product's own page is the source for what it does. Complaints come from public
reviews; where the only source is a competitor's article, that is said, because a competitor has a reason to
exaggerate. These are references to learn from, not designs to copy.

## What each one is

| Product | What it is | Platforms | Price (as published) | How it installs |
|---|---|---|---|---|
| [agentes.chat](https://agentes.chat/) | A team chat where AI agents are members: channels, an org chart, a task board, a cloud computer agents use, per-agent budgets and per-tool access (read, write, ask first) | Mac, Windows, Linux, iPhone, Android, browser | $24 a month for one person; teams from $40 a month. You pay your AI provider yourself | Cloud workspace |
| [heyclicky](https://www.heyclicky.com/) | Press a hotkey and it sees your screen: ask by voice, it points and draws where to click, runs agent tasks, dictates | macOS 14.2+, Windows 10+ | Free with daily limits; Pro $16 a month billed yearly; Max $80 a month billed yearly | Installer |
| [Hermes Agent](https://hermes-agent.nousresearch.com/) | Open-source (MIT) agent with memory, self-written skills, scheduling, sub-agents, sandboxes, and gateways to Telegram, Slack and others | Terminal on macOS, Linux, Windows; desktop app for macOS 12+ and Windows 10/11 | Free; hosted plans $20 to $200 a month | `curl … | bash`, or the desktop app |
| [Wispr Flow](https://wisprflow.ai/) | System-wide dictation that types into any app, removes filler words, formats; meeting notes | Mac, Windows, iPhone, Android | Free up to 2,000 words a week; Pro $15 a month ([per a competitor's review](https://www.getvoibe.com/resources/wispr-flow-review/)) | Installer |

## What their users complain about

| Product | Complaint | Source | Kind of source |
|---|---|---|---|
| Hermes Agent | Too hard for non-developers to install | [Trustpilot](https://www.trustpilot.com/review/hermes-agent.nousresearch.com) (2.7 of 5, 6 reviews) | Users, small sample |
| Hermes Agent | After uninstalling, files and a background process remained and the uninstall command didn't work | Trustpilot, same page | User |
| Hermes Agent | Large token charges while troubleshooting; a renewal after a refund request; five weeks of automated replies | Trustpilot, same page | Users |
| Hermes Agent | Unstable gateway; setup wizard that loops for 10 to 15 minutes; releases that change too fast; bad memories stay until removed by hand; self-review that calls failed work a success | [A ranked list drawn from Reddit and X](https://aiagentstore.ai/agentic-ai-and-workflow-automation/en/the-20-biggest-problems-with-hermes-agent-what-thousands-of-reddit-and-x-users-are-actually-struggling-with-ranked) (July 2026) | Third-party summary |
| Wispr Flow | About 800 MB of memory and 8% CPU while idle on a 2021 MacBook Pro | [Voibe](https://www.getvoibe.com/resources/wispr-flow-review/), [VocAI](https://vocai.net/blog/wispr-flow-review-privacy-2026/), both citing Reddit users | Competitors' articles; not independently measured |
| Wispr Flow | Screenshots of the active window sent to the cloud for "context"; every dictation processed on servers; no offline mode | Same two articles | Competitors' articles; the company's own page says data is never sold and training is the user's choice |
| Wispr Flow | A multi-day outage (27 May to 3 June 2026); "works 60% of the time"; the Windows app freezing other apps | Voibe article, citing Trustpilot (2.7 of 5) and Medium | Competitor's article |
| heyclicky | The price on the page and the price in its own FAQ disagree ($16 and $80 against $20 and $100) | [Its own page](https://www.heyclicky.com/) | First-hand reading |
| agentes.chat | No public reviews found | | |

No reviews were found for heyclicky or agentes.chat beyond their own pages, so nothing is claimed about how well
they work.

## What Propelo Desktop takes from this

The complaints are about four things: installing and removing the app, what it costs to run, what it does behind
the user's back, and whether it can be trusted with money. Each becomes a requirement with a number or a test, in
[requirements.md](requirements.md):

| Complaint | Requirement | How it is checked |
|---|---|---|
| Hard to install; needs a terminal | DSK-INST-1: one installer per system, no terminal, no Python, no Docker | The workflow builds the installers; first-run path tested in a browser |
| Leftover background process after removal | DSK-REL-1: no Propelo process outlives the app, even after a crash | `desktop/smoke.py` kills the app and counts runtime processes |
| High idle memory and CPU | DSK-PERF-2 and DSK-PERF-3: at most 400 MB and 5% of one core while idle | Measured on every build, per system |
| Screen or microphone used without asking | DSK-PRIV-1: this version has no screen, microphone or file access at all; later versions only on a user action, with an indicator | Nothing in the shell's permissions grants them (`capabilities/default.json`) |
| Surprise token charges | DSK-COST-1 to 4: tokens shown per reply and per month, a limit the user sets, no silent model change, a key check that costs nothing | Runtime tests |
| Setup that loops | DSK-PROV-1: one screen, one button, a plain-words error | Window test |
| Prices that disagree | Not yet relevant: Propelo Desktop has no price. When it has one, one source for every page | |
