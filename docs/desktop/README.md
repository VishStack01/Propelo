# Propelo Desktop

Your whole job hunt, on your own computer. This folder is the record of what Propelo Desktop is, why it is
built the way it is, what is finished and what is not.

**Status, 24 December 2026: version 0.3.0, step 1 of [the job hunt plan](job-hunt-plan.md).** It finds real jobs
that fit, keeps track of what you decide, and has ten bots that each do a first task. It does not fill in forms or
send anything yet, and says so on its own screens. Version 0.3.0 has a rebuilt window: a Today screen, jobs as a list
with details beside it, a board for applications, a face for each bot, and one search for everything. Builds are unsigned test builds.

| Document | What it answers |
|---|---|
| [job-hunt-plan.md](job-hunt-plan.md) | What the app is for now, the ten bots, all 56 requested features and the steps |
| [research.md](research.md) | What agentes.chat, heyclicky, Hermes Agent and Wispr Flow do, and what their users complain about |
| [adr-0001-desktop-framework.md](adr-0001-desktop-framework.md) | Why Tauri and a Python runtime, and what was measured |
| [requirements.md](requirements.md) | Every requirement with a stable id, where it lives, how it is tested, and whether it is done |
| [compatibility.md](compatibility.md) | What has been verified on which system, with the evidence |
| [install.md](install.md) | Installing and removing the app, for people who don't use a terminal |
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
