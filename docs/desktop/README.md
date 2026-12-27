# Propelo Desktop

Your whole job hunt, on your own computer. This folder is the record of what Propelo Desktop is, why it is
built the way it is, what is finished and what is not.

**Status, 26 December 2026: version 0.4.0, step 2a of [the job hunt plan](job-hunt-plan.md).** It finds real jobs
that fit, fills in the employer's form in a separate Chrome window (on a Mac), asks what it doesn't know, sends it only
after your yes to that one application, and keeps the employer's own confirmation. It has been tried on practice forms served from this
computer, also in the real Google Chrome on a build Mac, and has read two real employers' forms. It has not been used
to send a real application, and nobody has filled in a form with the installed app on their own Mac. It can send an email from the person's own Gmail or Outlook, but nobody can connect one until Propelo is registered with Google and Microsoft ([mail.md](mail.md)). It doesn't write resumes yet. Builds are unsigned test builds.

| Document | What it answers |
|---|---|
| [job-hunt-plan.md](job-hunt-plan.md) | What the app is for now, the ten bots, all 56 requested features and the steps |
| [../agent/README.md](../agent/README.md) | The twelve-stage plan for the agent, and where it stands |
| [pilot.md](pilot.md) | How form filling will be tried with ten people first, what is counted and when to stop |
| [research.md](research.md) | What agentes.chat, heyclicky, Hermes Agent and Wispr Flow do, and what their users complain about |
| [adr-0001-desktop-framework.md](adr-0001-desktop-framework.md) | Why Tauri and a Python runtime, and what was measured |
| [requirements.md](requirements.md) | Every requirement with a stable id, where it lives, how it is tested, and whether it is done |
| [compatibility.md](compatibility.md) | What has been verified on which system, with the evidence |
| [install.md](install.md) | Installing and removing the app, for people who don't use a terminal |
| [voice-and-notch.md](voice-and-notch.md) | Talking to Propelo and the notch: what was taken from HeyClicky and Wispr Flow, what wasn't, and whose code is used |
| [mail.md](mail.md) | Sending an email from inside the app: how it is kept safe, and how the owner registers Propelo with Google and Microsoft |
| [privacy-security.md](privacy-security.md) | What stays on the computer, what leaves it, and how the parts are kept apart |
| [troubleshooting.md](troubleshooting.md) | What to do when something goes wrong |
| [release-checklist.md](release-checklist.md) | What must be true before a version is given to users |

## How it fits together

```
 Propelo.app / Propelo.exe  (desktop/src-tauri, Rust, Tauri 2)
   ├─ windows: main workspace, quick window (global shortcut), tray menu
   ├─ shows the pages built from desktop/ui (React, TypeScript, Tailwind; `npm run build` makes desktop/ui/dist)
   └─ starts and owns  propelo-runtime  (propelo/desktop, Python, packaged as a folder inside the app)
         ├─ listens on 127.0.0.1 only, answers only with this launch's token
         ├─ keeps chats in a SQLite file in the app's data folder
         ├─ keeps API keys in the macOS Keychain / Windows Credential Manager
         ├─ finds jobs (hunt.py) and runs the ten bots (team.py) on Propelo's own rules
         └─ talks to the AI provider you chose, GitHub (the public job file) and the postings you ask about
```

The page never holds a key, the token or the runtime's address: it asks the shell (`rt`, `rt_stream`) and the
shell forwards the request. The existing Propelo website, cloud app, database and APIs are untouched by this work.

## Release order

The steps are in [job-hunt-plan.md](job-hunt-plan.md). They replace the earlier V1.1 to V2 order; those rows stay in
[requirements.md](requirements.md) so nothing asked for is lost.

## Working on it

```bash
pip install -e ".[dev,browser,desktop]" pyinstaller psutil
(cd desktop/ui && npm ci && npm run build)        # the window; needs Node 22
python -m pytest tests/test_desktop_*.py

python desktop/build_runtime.py                  # packages the runtime for the shell
cd desktop/src-tauri && cargo tauri build        # needs Rust and the Tauri CLI
python desktop/smoke.py <path to the built app>  # starts it for real and measures it
```

To look at the window in a browser without building the shell:
`python -m propelo.desktop --data-dir /tmp/pd --serve-ui desktop/ui/dist --ephemeral-keys --no-stdin-watch`, then open
the address it prints with `#token=<the token it prints>`.
