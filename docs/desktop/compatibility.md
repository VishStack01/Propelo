# What has been verified, and where

"Verified" means the built app was started on that system and passed every check in `desktop/smoke.py`: it
starts, its window reaches the runtime, a chat streams through the shell, it meets the start-up, memory and CPU
budgets, and no runtime process is left when it is killed. Anything else is not verified, whatever the code says.
A row may say Verified only with a link or a dated note saying where the evidence is.

| System | Build | Starts and chats | Start-up | Idle memory | Idle CPU | Nothing left after kill | Signed | Status | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| macOS 15, Apple Silicon | pending | pending | pending | pending | pending | pending | No | Not verified | The `desktop` workflow has not finished for this system yet |
| macOS 15, Intel | pending | pending | pending | pending | pending | pending | No | Not verified | The `desktop` workflow has not finished for this system yet |
| Windows Server 2022 (x64) | pending | pending | pending | pending | pending | pending | No | Not verified | The `desktop` workflow has not finished for this system yet |
| Windows 10 | | | | | | | No | Not verified | No machine to run it on |
| Windows 11 | | | | | | | No | Not verified | No machine to run it on |
| Linux x86-64 (Ubuntu 24.04, virtual display) | Yes | Yes | 0.9 to 1.3 s | 291 MB | 0 to 1% | Yes | n/a | Verified | Run by hand on the build machine, 2 December 2026; also: shortcut opens and hides the quick window, closing the main window leaves no process |

## Not verified anywhere yet

- Installing from the DMG or the setup program by a person, and uninstalling.
- The first-run warning an unsigned build shows on macOS (Gatekeeper) and Windows (SmartScreen).
- Saving a key to the macOS Keychain and Windows Credential Manager from the packaged app (the code path is the
  `keyring` library's; the tests use an in-memory store).
- The global shortcut when another app already owns it.
- Screen readers (VoiceOver, Narrator). Labels and live regions are in place and checked in a browser only.
- A real provider account. Every provider's streaming format is tested against a stand-in server.
