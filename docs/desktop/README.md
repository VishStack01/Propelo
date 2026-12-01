# Propelo Desktop

"Your personal AI agent. Right on your computer." This folder is the record of what Propelo Desktop is, why it is
built the way it is, what is finished and what is not.

**Status, 2 December 2026: version 0.1.0, the first slice of V1, on the `feature/propelo-desktop` branch.**
It is a real, installable desktop app that chats with the AI provider you choose. It is not yet an agent: it
cannot hear you, see your screen, read files or act on your computer, and it says so on its own screens.

| Document | What it answers |
|---|---|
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
   ├─ shows the pages in desktop/ui (plain HTML, CSS and JavaScript, no build step)
   └─ starts and owns  propelo-runtime  (propelo/desktop, Python, packaged as a folder inside the app)
         ├─ listens on 127.0.0.1 only, answers only with this launch's token
         ├─ keeps chats in a SQLite file in the app's data folder
         ├─ keeps API keys in the macOS Keychain / Windows Credential Manager
         └─ talks to the AI provider you chose, and to nothing else
```

The page never holds a key, the token or the runtime's address: it asks the shell (`rt`, `rt_stream`) and the
shell forwards the request. The existing Propelo website, cloud app, database and APIs are untouched by this work.

## Release order

| Release | What it adds | State |
|---|---|---|
| V1 | Installers for macOS and Windows, AI chat, provider setup, global shortcut | In progress: app, chat, providers and shortcut built and tested; installers built unsigned; signing and auto-update blocked on certificates |
| V1.1 | Voice input, memory you can inspect, file uploads | Planned |
| V1.2 | Screen help on request, controlled file access | Planned |
| V1.3 | Agent manager, skills, task history, approvals | Planned |
| V1.4 | Browser automation, computer use, scheduled workflows | Planned |
| V2 | Career Agent on the existing Propelo services, integrations, multiple agents | Planned |

## Working on it

```bash
pip install -e ".[dev,browser,desktop]" pyinstaller psutil
python -m pytest tests/test_desktop_runtime.py tests/test_desktop_ui.py tests/test_desktop_docs.py

python desktop/build_runtime.py                  # packages the runtime for the shell
cd desktop/src-tauri && cargo tauri build        # needs Rust and the Tauri CLI
python desktop/smoke.py <path to the built app>  # starts it for real and measures it
```

To look at the window in a browser without building the shell:
`python -m propelo.desktop --data-dir /tmp/pd --serve-ui desktop/ui --ephemeral-keys --no-stdin-watch`, then open
the address it prints with `#token=<the token it prints>`.
