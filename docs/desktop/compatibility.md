# What has been verified, and where

"Verified" means the built app was started on that system and passed every check in `desktop/smoke.py`: it
starts, its window reaches the runtime, a chat streams through the shell, it meets the start-up, memory and CPU
budgets, and no runtime process is left when it is killed. The start-up budget is judged on the second start; the
first start is measured and has only a hard limit (see below). Anything else is not verified, whatever the code says.
A row may say Verified only with a link or a dated note saying where the evidence is.

| System | Build | Starts and chats | Start-up, first then second | Idle memory | Idle CPU | Nothing left after kill | Signed | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| macOS 15.8, Apple Silicon | Yes | Yes | 2.3 to 2.7 s, then 1.5 to 1.9 s | 183 MB | 0.2% | Yes | No | Verified | [Workflow run 46769709858](https://github.com/VishStack01/Propelo/actions/runs/46769709858), 2 December 2026; start-up ranges also use runs 46763236579 and 46766364063 |
| macOS 15.7, Intel | Yes | Yes | 2.9 to 9.2 s, then 1.1 to 1.3 s | 139 MB | 0.1% | Yes | No | Verified | [Workflow run 46769709858](https://github.com/VishStack01/Propelo/actions/runs/46769709858), 2 December 2026; start-up ranges also use runs 46763236579 and 46766364063 |
| Windows Server 2025 (x64) | Yes | Yes | 6.6 to 11.3 s, then 1.1 to 2.4 s | 170 MB | 0.8% | Yes | No | Verified | [Workflow run 46769709858](https://github.com/VishStack01/Propelo/actions/runs/46769709858), 2 December 2026; start-up ranges also use runs 46763236579 and 46766364063 |
| Windows 10 | | | | | | | No | Not verified | No machine to run it on |
| Windows 11 | | | | | | | No | Not verified | No machine to run it on. Windows Server 2025 shares its base, but that is not the same as testing it |
| Linux x86-64 (Ubuntu 24.04, virtual display) | Yes | Yes | 1.1 s, then 1.0 s | 290 MB | 0 to 1% | Yes | n/a | Verified | Run by hand on the build machine, 2 December 2026; also: shortcut opens and hides the quick window, closing the main window leaves no process |

What these rows do and do not say:

- The program inside the built app was started straight from the build folder on a shared build machine. The
  installer itself (opening the DMG, running the setup program) was built but not run.
- Start-up is the time from the app's first instruction to a drawn window that has reached the runtime. The first
  start on a machine is slower because the system checks a new program once. The target for a user's computer is
  3 s: the second start meets it on every system, the first start does not on Windows or the Intel Mac, and it
  varies a lot between runs of the same packaging (Windows 6.6, 11.3 and 8.0 s; Intel Mac 5.8, 9.2 and 2.9 s; in
  runs 46763236579, 46766364063 and 46769709858). The build therefore judges the budget on the second start and fails the first start
  only above 30 s; the 3 s first-start target is requirement DSK-PERF-4 and is not met. No user's computer has
  been measured.
- On macOS the memory figure adds the web view helper processes that appeared after the app started, because
  the system runs them outside the app's own process tree.
- Installer sizes: 17.3 MB (macOS Apple Silicon DMG), 18.5 MB (macOS Intel DMG), 11.1 MB (Windows setup program).
- Memory and CPU are from the latest run; start-up is the range over three runs of the same packaging.
- The global shortcut registered on all four systems. Pressing it was tested on Linux only.

## What the first builds on real machines found

| Found | Where | Cause | Fix | Before, after |
|---|---|---|---|---|
| The runtime took 36 s to come up, on every start | macOS Intel | It was packaged as one self-unpacking file; the system re-checked the unpacked copies each time | Packaged as a folder inside the app | 36.6 s, then 5.8 s (first start); 36.0 s, then 1.1 s (second start) |
| The window gave up waiting after about 15 s and stayed blank | macOS Intel | The page stopped polling the runtime | It waits while the runtime is starting, says so on screen, and stops only if the runtime has exited or 2 minutes pass | Never ready, then ready |
| One start-up number mixed start-up with the build check's test chat | All | The ready report was sent after the test chat | Start-up, runtime ready time and a second start are recorded separately | 8.1 s reported on Windows, 6.6 s actual |
| The Apple Silicon build never started | Workflow | The `macos-14` machine type is not offered to this repository | Builds on `macos-15` | |

## Not verified anywhere yet

- Installing from the DMG or the setup program by a person, and uninstalling.
- The first-run warning an unsigned build shows on macOS (Gatekeeper) and Windows (SmartScreen).
- Saving a key to the macOS Keychain and Windows Credential Manager from the packaged app (the code path is the
  `keyring` library's; the tests use an in-memory store).
- The global shortcut when another app already owns it.
- Screen readers (VoiceOver, Narrator). Labels and live regions are in place and checked in a browser only.
- A real provider account. Every provider's streaming format is tested against a stand-in server.
