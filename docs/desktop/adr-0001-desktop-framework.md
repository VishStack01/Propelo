# ADR 0001: the desktop shell is Tauri 2, the agent runtime is the existing Python code

Status: accepted on 2 December 2026, to be re-checked against the macOS and Windows measurements (see "When to
revisit"). Decided for the repository as it is, not because either framework is popular.

## What the repository gives us (the audit)

| Part | What exists | Use for the desktop app |
|---|---|---|
| AI providers | `propelo/llm.py`: Anthropic, OpenAI, Gemini and Ollama over plain HTTPS, no SDKs | Reused: model names and error wording. Streaming, multi-turn chat and OpenRouter were added in `propelo/desktop/providers.py` rather than changing code the cloud app depends on |
| Backend | `propelo/cloud`: FastAPI, PostgreSQL or SQLite, accounts, billing, a worker | Not bundled. The desktop app is useful with no Propelo account. V2's Career Agent will call the cloud API as a client |
| Frontend | Plain HTML, CSS and JavaScript in single files, no framework, no build step | Same approach for the desktop pages, so any web view can show them |
| Local mode | `propelo serve`: a local server for the self-hosted dashboard | The pattern (a local service plus a page) is the same; the desktop runtime is its own small service because it must refuse browsers and other programs |
| Phone apps | `mobile/`: Capacitor shells around the hosted app | Not reusable on desktop: Capacitor has no desktop target |
| Tests and docs | pytest (705 tests), Playwright, generated product docs checked in CI | Same tools; the desktop docs have their own check (`tests/test_desktop_docs.py`) |

So the desktop app needs: a shell that shows web pages, registers a global shortcut, owns a tray icon, starts
a child process and talks to it safely, and can later reach the microphone and the screen. Everything else is
Python that already exists or belongs next to it.

## Options

| | Tauri 2 | Electron | Python-only (pywebview, PyInstaller) |
|---|---|---|---|
| Web view | The system's: WKWebView, WebView2, WebKitGTK | Bundled Chromium | The system's |
| Shell language | Rust | JavaScript (Node) | Python |
| What the page can reach | Only commands the shell lists, per window (capabilities) | Whatever the preload script exposes; safe if written carefully | Whatever the bridge exposes |
| Global shortcut, tray, single instance | Official plugins | Built in | Third-party, uneven across systems |
| Updates | Official plugin; refuses an update without a valid signature | electron-updater; relies on code signing | Nothing standard |
| Signed installers | DMG and NSIS from one command | electron-builder, same | Hand-assembled |
| Later: screen capture | Rust crates or system APIs | Built in (`desktopCapturer`) | Third-party |
| Later: testing the real window | WebDriver on Windows and Linux only | Playwright on all three | None |
| Who maintains it | About 330 lines of Rust, new to this project | JavaScript, already used here | Python, already used here |

## What was measured (this build machine, Linux x86-64, virtual display, 2 December 2026)

The same pages in both shells. Memory is what each process alone holds (USS), eight seconds after start.

| | Tauri 2 (this app, with its runtime) | Electron 45 (a bare window on the same pages, no runtime) |
|---|---|---|
| Shell program size | 5.0 MB, plus the packaged runtime (53 MB unpacked on Linux) | 274 MB unpacked |
| Time to a working window | 0.9 to 1.3 s (window drawn and connected to the runtime) | 4.2 s (page loaded) |
| Idle memory | 291 MB: web view 190, shell 55, runtime 43 | 133 MB |
| Idle CPU | 0 to 1% | not measured |

**The memory result goes against the usual claim.** On Linux, WebKitGTK with software drawing used more memory
than Electron's Chromium. Linux is not a target for V1, and macOS and Windows use different web views, so the
numbers that matter come from the `desktop` workflow's measurements on those systems
([compatibility.md](compatibility.md)).

Those are now in (workflow runs 46763236579, 46766364063 and 46769709858, 2 December 2026), for the whole app
with its runtime:

| | macOS, Apple Silicon | macOS, Intel | Windows (Server 2025) |
|---|---|---|---|
| Installer | 17.3 MB | 18.5 MB | 11.1 MB |
| Idle memory | 183 MB | 139 MB | 170 MB |
| Idle CPU | 0.2% | 0.1% | 0.8% |
| First start, then second | 2.3 to 2.7 s, 1.5 to 1.9 s | 2.9 to 9.2 s, 1.1 to 1.3 s | 6.6 to 11.3 s, 1.1 to 2.4 s |

Electron was not built on macOS or Windows, so there is still no like-for-like comparison there, and "Tauri uses
less memory than Electron" is still not something this project may say. What can be said is that the app is
inside its own memory budget (400 MB) on every system it was measured on.

## Decision

Tauri 2 for the shell, with all product logic in the Python runtime and the pages.

1. **Size and start-up.** A 5 MB shell against a bundled browser. Install size and "it opens at once" are where
   the reference products are criticised, and both were measured here.
2. **The page cannot do much by construction.** Propelo Desktop will hold API keys and, later, screen and file
   access. In Tauri the page can call only the seven commands the shell defines; there is no Node in the page
   to lock down. The runtime's token never reaches the page.
3. **Updates that must be signed.** The updater will not install an unsigned update. That is a stated requirement.
4. **The shell is small and replaceable.** The pages are plain web pages and the runtime is a separate program,
   so moving to Electron later means rewriting about 330 lines, not the product.

What this costs: Rust is new to the project; the three systems' web views differ, so every screen must be checked
on each; screen capture in V1.2 needs native code that Electron has built in; the real window cannot be driven by
Playwright on macOS, so the built app checks itself (`desktop/smoke.py`).

Why not the others: Electron is a sound choice and wins on testing and on screen capture; it loses on size,
start-up and how much must be locked down by hand. Python-only has no dependable global shortcut, tray or updater
on both systems.

## The runtime

Python, packaged with PyInstaller as a folder inside the app (`runtime/`): the program the shell starts and the
files it needs beside it. It uses the standard library plus `keyring`, not FastAPI, and starts in about 0.4 s on
Linux.

It was first packaged as one self-unpacking file. The first builds on real machines showed why that is wrong for
a desktop app: the file unpacks itself on every start and the system checks the fresh copies each time, so the
runtime took 6.6 s to come up on Windows on a first start and 36 s on an Intel Mac on every start (workflow run
46760580696). A folder is unpacked once, at install time.

It listens on 127.0.0.1 on a port the
system picks, requires a token the shell creates for each launch (passed in the environment, not on the command
line), refuses requests whose Host header isn't loopback, sends no cross-origin headers, and exits when the
shell's end of its standard input closes.

## When to revisit

- Idle memory on macOS or Windows over the 400 MB budget, or far above an Electron build of the same pages.
- V1.2 screen capture or V1.1 system-wide dictation proving impractical through Rust on either system.
- A web-view difference that keeps breaking a screen on one system.
- The first start staying well above 3 s on real users' computers after the builds are signed. The wait is the
  Python runtime being checked by the system, not the window, so the answer then is to move the chat path into the
  shell, not to change shells.
