# Propelo Desktop: requirements and where each one lives

Every requirement has an id that does not change. "Done" means built and covered by the test named; a test that
does not exist fails `tests/test_desktop_docs.py`. "Planned" is not built. "Blocked" needs something only the
owner can supply. Budgets are numbers the build is measured against on every run.

A change that touches a Done row must update the row, its test and, if the row has a control, the
[privacy and security](privacy-security.md) page in the same pull request.

## Version 0.1 (V1)

| Id | Requirement | Screen or part | Runtime API | Control | Test | Status |
|---|---|---|---|---|---|---|
| DSK-CHAT-1 | A reply streams in as it is written, from the provider and model shown | Chat | `POST /v1/conversations/{id}/messages` | | test_chat_streams_from_every_provider | Done |
| DSK-CHAT-2 | Stop ends a reply at once and keeps what arrived, labelled Stopped | Chat, quick window | `POST /v1/messages/{id}/cancel` | | test_stop_ends_the_reply_at_once_and_keeps_what_arrived | Done |
| DSK-CHAT-3 | Thinking, writing, stopped, failed and finished replies look different and are announced to screen readers | Chat | | | test_first_run_to_first_answer_then_stop_and_restart | Done |
| DSK-CHAT-4 | A failed reply says why in plain words and offers Try again, which doesn't repeat the question | Chat | `POST /v1/conversations/{id}/messages` | | test_a_passing_failure_is_retried_once_on_the_same_model_and_a_lasting_one_is_reported | Done |
| DSK-CHAT-5 | Chats are kept across restarts, and can be searched, renamed, exported and deleted | Chat, sidebar | `GET /v1/conversations`, `POST /v1/conversations`, `GET /v1/conversations/{id}`, `PATCH /v1/conversations/{id}`, `DELETE /v1/conversations/{id}` | | test_chats_survive_a_restart_and_delete_everything_removes_them_and_the_keys | Done |
| DSK-PROV-1 | Set up a provider on one screen: paste a key, press one button, see Ready or a plain-words reason | Settings | `GET /v1/providers`, `PUT /v1/providers/{id}`, `POST /v1/providers/{id}/check`, `DELETE /v1/providers/{id}/key` | | test_first_run_to_first_answer_then_stop_and_restart | Done |
| DSK-PROV-2 | Anthropic, OpenAI, Google Gemini, OpenRouter and Ollama work; none is forced | Settings, model picker | same | | test_chat_streams_from_every_provider | Done |
| DSK-PROV-3 | With no provider set up the app says so and sends nothing | Chat | | | test_no_provider_means_a_clear_refusal_not_a_guess | Done |
| DSK-COST-1 | Tokens are shown on each reply and totalled for the month | Chat, Settings | `GET /v1/usage` | | test_chat_streams_from_every_provider | Done |
| DSK-COST-2 | A monthly token limit the user sets is kept; nothing is sent past it | Settings | `GET /v1/settings`, `PUT /v1/settings` | | test_the_monthly_limit_the_user_set_is_kept_and_nothing_is_sent_past_it | Done |
| DSK-COST-3 | Propelo never changes model by itself: one retry on the same model, then it reports the failure | Runtime | | | test_a_passing_failure_is_retried_once_on_the_same_model_and_a_lasting_one_is_reported | Done |
| DSK-COST-4 | Checking a key costs no tokens | Settings | `POST /v1/providers/{id}/check` | | test_a_key_is_checked_for_free_and_never_shown_again | Done |
| DSK-SEC-1 | The runtime answers only on 127.0.0.1, only with this launch's token, never to another origin | Runtime | `GET /v1/health` | Token, Host check, no CORS | test_nothing_answers_without_the_launch_token | Done |
| DSK-SEC-2 | API keys live in the system credential store; they are never returned, never written to the chat file | Runtime | | Keychain / Credential Manager | test_a_key_is_checked_for_free_and_never_shown_again | Done |
| DSK-SEC-3 | The page can reach only the shell's own commands; it holds no key, token or address | Shell | | Content security policy, `capabilities/default.json` | smoke: chat_streams_through_the_shell | Done |
| DSK-PRIV-1 | This version has no access to the microphone, the screen, files or other apps, and says so | Settings | | No such permission in the shell | test_first_run_to_first_answer_then_stop_and_restart | Done |
| DSK-PRIV-2 | Export every chat; delete every chat, setting and saved key in one action | Settings | `GET /v1/export`, `DELETE /v1/data` | | test_chats_survive_a_restart_and_delete_everything_removes_them_and_the_keys | Done |
| DSK-SHELL-1 | A global shortcut opens a small window for a quick question; if another app owns the shortcut, Settings says so | Quick window | | | smoke: shortcut registered (reported per system) | Done |
| DSK-SHELL-2 | Closing the main window quits Propelo and its runtime; a second launch brings the first to the front | Shell | `POST /v1/shutdown` | | smoke: no_runtime_left_after_kill | Done |
| DSK-A11Y-1 | Light and dark themes, keyboard use throughout, every field labelled, a narrow window doesn't scroll sideways | All | | | test_dark_theme_narrow_window_and_keyboard_only | Done |
| DSK-REL-1 | No Propelo process outlives the app, including after a crash | Runtime | | Standard-input watch | test_the_runtime_announces_itself_and_stops_with_its_parent | Done |
| DSK-REL-2 | A reply cut off by closing the app is marked Stopped next time, never left spinning | Chat | | | test_chats_survive_a_restart_and_delete_everything_removes_them_and_the_keys | Done |
| DSK-PERF-1 | Start-up once the system has seen the app (every start after the first): a working window within 3 s on a user's computer, 8 s allowed on shared build machines. Measured on build machines: 1.0 to 2.4 s. Not measured on a user's computer | Shell | | | smoke: start_within_budget | Done |
| DSK-PERF-2 | Idle memory at most 400 MB for the app and everything it starts | All | | | smoke: idle_memory_within_budget | Done |
| DSK-PERF-3 | Idle CPU at most 5% of one core | All | | | smoke: idle_cpu_within_budget | Done |
| DSK-UPD-1 | "Check for updates" tells the user if a newer desktop release exists, only when pressed | Settings | `GET /v1/update` | | test_update_check_reads_only_desktop_releases | Done |
| DSK-INST-1 | One installer per system (DMG for macOS on Apple Silicon and Intel, a setup program for Windows); no terminal, Python, Node or Docker | Installer | | | The `desktop` workflow builds each and starts the result | Done |
| DSK-INST-2 | Installers signed, and notarized on macOS, so they open without a warning | Installer | | Code signing | | Blocked |
| DSK-UPD-2 | Updates download and install themselves, and are refused unless their signature is valid; a failed update leaves the old version working | Shell | | Update signature | | Blocked |
| DSK-INST-3 | Uninstalling removes the app and, if the user agrees, its data; verified on each system by hand | Installer | | | | Planned |
| DSK-PERF-4 | The very first start after installing: a working window within 3 s. Not met. Measured on build machines over three runs: 2.3 to 2.7 s on Apple Silicon, 2.9 to 9.2 s on the Intel Mac, 6.6 to 11.3 s on Windows. The system checks a new program once and the runtime waits for that; the window opens at once and says it is starting. The build fails above 30 s (`first_start_within_limit`). To try next: signed builds, a smaller runtime | Shell | | | | Planned |

Blocked rows wait for: an Apple Developer ID certificate and an app-specific password (macOS signing and
notarization), a Windows code-signing certificate, and a decision to create the update-signing key (its private
half must live in the repository's secrets, which is a security setting only the owner may change).

## Later releases (not built; nothing in the app pretends otherwise)

| Id | Requirement | Release | Status |
|---|---|---|---|
| DSK-VOICE-1 | A global voice shortcut: speak, see the text, edit it, insert it into the active app only when that permission is on; a visible recording indicator; never recording otherwise | V1.1 | Planned |
| DSK-VOICE-2 | Choice of on-device or cloud transcription; English and Indian English first, Telugu on the roadmap; no silent translation | V1.1 | Planned |
| DSK-MEM-1 | Memory the user approves, can read, edit, export and delete, kept apart from chats; never passwords, keys or payment details | V1.1 | Planned |
| DSK-FILE-1 | Attach and drag in files; a file is read only when the user adds it | V1.1 | Planned |
| DSK-SCREEN-1 | "Look at my screen" only when asked: a window or an area, shown before it is sent, with where it is sent; excluded apps; deletable | V1.2 | Planned |
| DSK-PERM-1 | A permission manager listing every access Propelo has, each one revocable | V1.2 | Planned |
| DSK-AGENT-1 | Agents with a name, purpose, model, tools, budget, limits and approval policy; pause, resume, delete | V1.3 | Planned |
| DSK-APPR-1 | Actions classed as read-only, reversible, external message, financial or sensitive, destructive; the last three always ask, showing the exact action, target and consequence | V1.3 | Planned |
| DSK-LOG-1 | A log of everything an agent did, which the user can read and export | V1.3 | Planned |
| DSK-SKILL-1 | Skills with a description, version and stated permissions; third-party skills checked and approved before install | V1.3 | Planned |
| DSK-USE-1 | Browser automation and computer use through a controlled layer, with cancel, time limits and isolation for code | V1.4 | Planned |
| DSK-AUTO-1 | Scheduled routines shown in full before they start; pause, edit, run now, delete; history; failure notices; no duplicate runs | V1.4 | Planned |
| DSK-CAREER-1 | A Career Agent on the existing Propelo services: sponsor-checked job search, tailoring, tracking, interview prep; a licensed sponsor is never shown as a sponsored vacancy; sources and dates on every claim; approval before anything is sent | V2 | Planned |
| DSK-INTEG-1 | Integrations through MCP, each with its own sign-in, scopes, status and disconnect; an agent gets only the tools its task needs | V2 | Planned |
| DSK-MULTI-1 | Several agents on one task, only where it improves the result | V2 | Planned |
| DSK-LINUX-1 | A Linux build | Later | Planned |
