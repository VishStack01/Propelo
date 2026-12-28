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
| DSK-PROV-1 | Behind the builder's switch only since 28 December 2026 (a person gets DSK-AI-1 instead): set up a provider on one screen: paste a key, press one button, see Ready or a plain-words reason | Settings | `GET /v1/providers`, `PUT /v1/providers/{id}`, `POST /v1/providers/{id}/check`, `DELETE /v1/providers/{id}/key` | | test_first_run_to_first_answer_then_stop_and_restart | Done |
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
| DSK-SHELL-2 | Closing the main window keeps Propelo by the clock while the wake key is on, and quits it and its runtime when it is off; a second launch brings the first to the front | Shell | `POST /v1/shutdown` | | smoke: no_runtime_left_after_kill | Done |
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

## Version 0.2: the job hunt (step 1 of [the plan](job-hunt-plan.md))

| Id | Requirement | Screen or part | Runtime API | Control | Test | Status |
|---|---|---|---|---|---|---|
| DSK-HUNT-1 | Real jobs that fit, from employers' own career pages, with no account, AI key or permission | Jobs | `GET /v1/hunt`, `PUT /v1/hunt/profile`, `POST /v1/hunt/find`, `GET /v1/hunt/jobs` | | test_jobs_are_found_checked_and_put_in_a_useful_order | Done |
| DSK-HUNT-2 | A search can be stopped at once, by button or Esc, and then changes nothing | Jobs | `POST /v1/hunt/stop` | | test_stop_ends_the_search_and_changes_nothing | Done |
| DSK-HUNT-3 | A failed or cut-off download says so and loses nothing | Jobs | | | test_a_broken_or_missing_job_file_is_reported_and_loses_nothing | Done |
| DSK-HUNT-4 | Approve, skip, put back; every decision survives new searches and restarts | Jobs, Applications | `POST /v1/hunt/move` | | test_finding_again_adds_only_new_jobs_and_keeps_every_decision | Done |
| DSK-HUNT-5 | "Applied" is only ever what the person said or the employer's page confirmed; opening a page is not applying | Applications | `POST /v1/hunt/open` | | test_applied_is_only_ever_what_the_person_said | Done |
| DSK-HUNT-6 | A resume is read from a PDF or text file and kept on this computer, so it can be attached to a form; nothing else is read | Jobs | `PUT /v1/hunt/resume`, `DELETE /v1/hunt/resume` | | test_resume_is_read_from_pdf_or_text_and_only_its_text_is_kept | Done |
| DSK-HUNT-10 | The first run reads the resume, fills in who the person is, where they live, where they can work and what they want, and shows it as a brief. Everything read is a suggestion until they press Continue; work and visa answers are never filled in | Jobs | `GET /v1/hunt/resume`, `PUT /v1/hunt/welcome` | What was typed survives closing the app; it can be skipped; nothing is fetched from LinkedIn | test_from_a_resume_to_the_first_jobs | Done |
| DSK-HUNT-7 | Everything Propelo did is listed, with the bot that did it | Activity | `GET /v1/team/activity` | | test_first_run_find_approve_apply_and_the_record_of_it | Done |
| DSK-HUNT-8 | Only web addresses Propelo itself stored or produced are opened | Runtime | `POST /v1/team/open` | Opened by number or saved job, never by an address from the page | test_links_are_opened_by_number_only_and_only_from_the_last_answer | Done |
| DSK-HUNT-9 | Text from a posting can't run code in the window | All | | Escaped text, content security policy | test_a_posting_can_never_run_code_in_the_window | Done |
| DSK-ACC-1 | Signing in happens on the website, in the person's own browser. The app shows a code to compare and gets one key for this computer, kept in the system's credential store. Propelo works without an account | Settings, side menu | `GET /v1/account`, `POST /v1/account/*` | The app never sees a password, an email code or a cookie; the key is in no file and no export | test_signing_in_happens_in_the_browser_and_the_app_gets_one_key | Done |
| DSK-ACC-2 | Six applications sent through the app are free, counted once each, and the count is shown. Ones done by hand aren't counted. While no pass is on sale, running out stops nothing | Settings, side menu | `GET /v1/account` | The account service is told a number per application that says nothing about the job | test_the_accounts_count_is_the_one_that_matters | Done |
| DSK-AID-1 | On a question that wants sentences, the AI writes a draft from the person's resume, their notes and the posting. It is shown in the box to read and change, and is an answer only when they send it. A gap is asked about, never filled. Numbers found in nothing they gave are pointed out | Applications | `POST /v1/apply/draft` | Sent only to the provider the person chose, only when they press the button. Not offered when the employer asks for answers without AI | test_the_ai_helps_with_an_answer_from_what_the_person_gave_and_types_nothing_in | Done |
| DSK-AID-2 | On a question about the pay they expect, the AI suggests one figure and says what it rests on. "You decide" is never typed into a form: the AI picks, the figure and the reason are shown before anything is sent, and it is not kept for other jobs. Pay they have now is never suggested | Applications | `POST /v1/apply/draft`, `POST /v1/apply/answer` | The same as above | test_the_ai_suggests_a_figure_and_writes_up_notes_and_the_person_sends_them | Done |
| DSK-AI-1 | Propelo's AI comes with the account and is the only AI in the app. Nobody types a key, and there is nowhere to put one. Without an account the app says where to sign in | Settings, Chat, Ask, Applications | `GET /v1/providers`, `POST /v1/conversations/{id}/messages` | The account's key goes to Propelo's service and no further | test_propelo_ai_is_the_only_ai_and_nobody_types_a_key | Done |
| DSK-AI-2 | Every question goes through the account service, which chooses the model: one for steps and chat, a stronger one for writing. What a plan allows is counted there, and when it is used up the service's own words reach the person | Chat, Ask, Applications | Service `POST /api/ai/v1/messages` | The service keeps no words, only the count | test_a_chat_and_a_step_go_through_the_account_service_and_its_words_reach_the_person | Done |
| DSK-APPLY-1 | An approved job's form is read, filled in and left for the person's yes, in a separate Chrome window (Mac) | Applications | `GET /v1/apply`, `POST /v1/apply/start`, `POST /v1/apply/fill`, `POST /v1/apply/show`, `POST /v1/apply/again`, `POST /v1/apply/stop` | One at a time, only after Approve, and only after the person has seen every answer | test_from_the_form_to_the_employers_thank_you | Done |
| DSK-APPLY-2 | Submit is pressed once ever for a job, only after a yes to exactly what the form holds; never past a check that you're a person, never on a site that forbids it, never when the form changed | Applications | `POST /v1/apply/send`, `POST /v1/apply/fill` with `send` | A no from the form frees it for a new yes; not knowing is asked | test_send_it_presses_submit_once_for_exactly_what_the_form_holds | Done |
| DSK-APPLY-10 | The whole posting is read again before its form is opened. A sentence in it that rules the person out, or a closed job, stops there and is shown; the person can go on anyway | Applications | `POST /v1/apply/start` with `anyway` | A page that can't be read rules nobody out | test_the_posting_is_read_again_and_only_its_own_words_can_rule_someone_out | Done |
| DSK-VOICE-1 | Speech is turned into words on the computer, with a model downloaded once after the person sees its size, and checked before use | Settings, Chat, Ask, helper, applications | `GET /v1/voice`, `PUT /v1/voice`, `POST /v1/voice/get`, `POST /v1/voice/stop`, `POST /v1/voice/remove`, `POST /v1/voice/warm`, `POST /v1/voice/hear`, `POST /v1/voice/learn` | The sound is never kept or sent; words go in the box, never straight out | test_talking_into_a_chat_puts_the_words_in_the_box_and_sends_nothing | Done |
| DSK-VOICE-2 | Holding the wake key by itself talks to Propelo; with any other key it is a shortcut and nothing is kept | Shell | | Half a second; five minutes at most | test_hold_say_what_you_need_let_go_and_it_is_done | Done |
| DSK-SKILL-1 | Skills in the open SKILL.md format: checked, shown whole with everything they may use, and off until the person turns on exactly what they read | Settings, Ask | `GET /v1/skills`, `POST /v1/skills/add`, `POST /v1/skills/turn`, `POST /v1/skills/remove` | Text only, nothing in one is run; what needs a yes still needs it | test_an_added_skill_is_off_until_exactly_what_was_shown_is_turned_on | Done |
| DSK-WISH-1 | What the person always wants is followed in every request, below the rules and below what they ask now | Settings, Ask | `PUT /v1/skills/wishes` | Never replaces a yes | test_a_standing_wish_does_not_replace_a_yes | Done |
| DSK-NOTCH-1 | The top of the screen shows what Propelo is doing and opens when the person is needed, around the camera where there is one | Notch | `GET /v1/now`, `POST /v1/now/hello` | Never takes the keyboard, never covers more than its shape, names no answer; can be turned off | test_it_shows_the_work_and_opens_when_the_person_is_needed | Done |
| DSK-APPLY-3 | Work and visa questions are answered only from what the person said for that country, with the date, and never assumed | Applications, My details | `PUT /v1/apply/rights`, `PUT /v1/apply/details`, `POST /v1/apply/answer`, `POST /v1/apply/change`, `POST /v1/apply/forget` | Two plain questions with nothing chosen beforehand; one answer alone is never saved | test_details_and_rights_are_given_not_guessed | Done |
| DSK-APPLY-4 | Dates of birth, ID and bank numbers are never filled in; agreeing to something is asked in the form's own words each time and never kept | Applications | | | test_from_the_form_to_the_employers_thank_you | Done |
| DSK-APPLY-5 | "Sent" is shown only with the employer's own words. Without them the person is asked, and it is never tried twice | Applications | `POST /v1/apply/said` | | test_no_clear_yes_is_a_question_and_never_a_second_try | Done |
| DSK-APPLY-6 | LinkedIn, Naukri, Indeed, Wellfound and likely scams are refused | Applications | | | test_what_it_refuses | Done |
| DSK-APPLY-7 | The whole journey works in light, dark and narrow windows and passes the accessibility rules at every step | Applications, My details | | | test_one_application_from_the_first_word_to_the_employers_thank_you | Done |
| DSK-APPLY-8 | Forms filled in on Windows | Applications | | | | Planned |
| DSK-APPLY-9 | A real employer's form filled in on a real Mac, and a real submission confirmed | Applications | | Needs a person: nothing here sends an application on its own | | Planned |
| DSK-VISA-1 | What the posting says about sponsorship, with its words and the date they were read, is kept apart from public records; E-Verify is not shown as sponsorship | Jobs | | | test_what_a_posting_says_is_kept_apart_from_public_records | Done |
| DSK-NET-1 | The packaged app makes verified connections on a Mac that has no Python | Runtime | | macOS's own certificate list | test_the_app_uses_the_macs_own_certificates_when_it_carries_none | Done |
| DSK-TEAM-1 | Ten bots, each doing at least one real task, on one shared engine | Team | `GET /v1/team`, `GET /v1/team/today`, `POST /v1/team/do` | | test_every_bot_works_from_its_own_page | Done |
| DSK-TEAM-2 | Every requested feature has one owner and an honest state, in the app and in the plan | Team | | | test_all_56_features_have_one_owner_and_an_honest_state | Done |
| DSK-TEAM-3 | A bot can be renamed, and the new name is used everywhere | Team | `PUT /v1/team/name` | | test_a_bot_can_be_renamed_and_the_activity_uses_the_new_name | Done |
| DSK-TEAM-4 | Bots draft; they send nothing | Team | | No code that sends | test_networker_drafts_and_sends_nothing | Done |
| DSK-WIN-1 | Today lists what needs the person now, most urgent first, and is empty when nothing does | Today | `GET /v1/team/today` | | test_today_lists_what_is_waiting_and_is_empty_when_nothing_is | Done |
| DSK-WIN-2 | Jobs can be worked from the keyboard, and a double press never decides a job that hasn't been shown | Jobs | | | test_stop_failure_and_empty_say_what_happened | Done |
| DSK-WIN-3 | Applications move with a button or from a menu, without a mouse; a move that makes no sense isn't offered | Applications | | | test_an_application_moves_along_and_refuses_what_makes_no_sense | Done |
| DSK-WIN-4 | Every screen, task and job can be found from one search | All | | | test_find_anything_opens_a_task_a_job_and_a_screen | Done |
| DSK-WIN-5 | No screen fails the WCAG 2.2 A and AA rules a scanner can check, in light and dark | All | | | test_no_screen_fails_the_accessibility_scan | Done |
| DSK-WIN-6 | The window fetches nothing from any other site | All | | Content security policy | test_one_version_everywhere_and_the_page_can_reach_only_the_shell | Done |
| DSK-WAKE-1 | A tap on Command (Ctrl on Windows) alone wakes Propelo in any app; shortcuts, holds and clicks don't | Shell | | No keyboard hook, no permission; can be turned off | smoke: wakeKey | Done |
| DSK-WAKE-2 | The helper opens beside the pointer, understands a request without AI, does it there and shows the result | Helper | | Esc stops the work | test_the_helper_understands_a_request_and_does_it_there | Done |
| DSK-WAKE-3 | The helper listens to speech while the key is held | Helper | | Microphone permission, asked for when first used | | Planned |
| DSK-WAKE-4 | The helper looks at the screen when asked, and shows what it is about to send | Helper | | Screen recording permission, asked for when first used | | Planned |
| DSK-WIN-7 | The window works with a real screen reader (VoiceOver, Narrator) | All | | | | Planned |
| DSK-WIN-8 | The click-through check of the installed Windows app (`desktop/audit/drive_ui.py`) follows the rebuilt window; it still looks for the old one | Workflow | | | | Planned |

Blocked rows wait for: an Apple Developer ID certificate and an app-specific password (macOS signing and
notarization), a Windows code-signing certificate, and a decision to create the update-signing key (its private
half must live in the repository's secrets, which is a security setting only the owner may change).

## Later releases (not built; nothing in the app pretends otherwise)

| Id | Requirement | Release | Status |
|---|---|---|---|
| DSK-MEM-1 | Memory the user approves, can read, edit, export and delete, kept apart from chats; never passwords, keys or payment details | V1.1 | Planned |
| DSK-FILE-1 | Attach and drag in files; a file is read only when the user adds it | V1.1 | Planned |
| DSK-SCREEN-1 | "Look at my screen" only when asked: a window or an area, shown before it is sent, with where it is sent; excluded apps; deletable | V1.2 | Planned |
| DSK-PERM-1 | A permission manager listing every access Propelo has, each one revocable | V1.2 | Planned |
| DSK-AGENT-1 | Agents with a name, purpose, model, tools, budget, limits and approval policy; pause, resume, delete | V1.3 | Planned |
| DSK-APPR-1 | Actions classed as read-only, reversible, external message, financial or sensitive, destructive; the last three always ask, showing the exact action, target and consequence | V1.3 | Planned |
| DSK-LOG-1 | A log of everything an agent did, which the user can read and export | V1.3 | Planned |
| DSK-USE-1 | Browser automation and computer use through a controlled layer, with cancel, time limits and isolation for code | V1.4 | Planned |
| DSK-AUTO-1 | Scheduled routines shown in full before they start; pause, edit, run now, delete; history; failure notices; no duplicate runs | V1.4 | Planned |
| DSK-CAREER-1 | A Career Agent on the existing Propelo services: sponsor-checked job search, tailoring, tracking, interview prep; a licensed sponsor is never shown as a sponsored vacancy; sources and dates on every claim; approval before anything is sent | V2 | Planned |
| DSK-INTEG-1 | Integrations through MCP, each with its own sign-in, scopes, status and disconnect; an agent gets only the tools its task needs | V2 | Planned |
| DSK-MULTI-1 | Several agents on one task, only where it improves the result | V2 | Planned |
| DSK-LINUX-1 | A Linux build | Later | Planned |
