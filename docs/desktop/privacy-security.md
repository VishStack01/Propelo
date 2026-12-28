# Propelo Desktop: privacy and security

This describes version 0.4 as built. It makes no claim of certification or outside audit; there has been none.

## What stays on your computer

| Data | Where | How to remove it |
|---|---|---|
| Chats, settings, token counts | One SQLite file in the app's data folder | Delete a chat, or Settings → Delete all |
| What you are looking for, the text of your resume, your visa dates, your jobs, decisions and activity | The same file | Settings → Delete everything |
| Your details, your work and visa answers for each country, the answers you chose to reuse, and what was in each form you sent | The same file | My details → Forget, or Settings → Delete everything |
| Each step of an application, what you said yes to, and what the app was refused | The same file | Settings → Delete everything |
| Your resume file | A `resume` folder beside it, readable only by your user account | Settings → Delete everything |
| The resumes made for one job, and the lines you added for them | A `fitted` folder beside it, and the same file as your chats | Use my own file on that job, or Settings → Delete everything |
| A picture of the employer's confirmation page | A `records` folder beside it | Settings → Delete everything |
| Sign-ins you make in the Chrome window Propelo opens | A `chrome` folder beside it, apart from your own Chrome | Settings → Delete everything |
| The speech model, 124 or 672 MB, if you downloaded one, and the names and shortcuts you gave it | A `voice` folder beside it, and the same file | Settings → Remove, or Delete everything |
| The public list of jobs, about 60 MB | A `jobs` folder beside it | Settings → Delete everything |
| API keys | macOS Keychain or Windows Credential Manager, under "Propelo Desktop" | Remove key, or Delete all |
| The emails you write and send here, and the address they go from | The same file as your chats | Remove one in Mail, or Settings → Delete everything |
| The key that lets Propelo send from your email | macOS Keychain or Windows Credential Manager | Settings → Disconnect, or Delete everything |
| Exports you make | Your Downloads folder | Delete the file |

The chat file is not encrypted by Propelo; it is protected by your user account like your other documents.
If a computer has no credential store Propelo can use, keys are kept only in memory until the app closes, and
Settings says so.

## What leaves your computer

| What | To whom | When |
|---|---|---|
| The messages of the chat you are in | The AI provider you picked for that chat | When you press Send |
| What you ask on the Ask screen, and what the tools found for it: jobs, skills found in your resume, your visa dates, notes on your applications. Also what you always want, and the words of a skill it uses. Your email address, phone number and profile links are taken out | The AI provider marked as default in Settings | When you press Ask, and again after each step |
| Your API key | That provider, as the sign-in for each request | With each request |
| A request for the public list of jobs. It says nothing about you | GitHub | When you press Find, at most every 6 hours |
| A request for one job's posting | The hiring system that published it | When you start its application, or ask for your resume to be compared with it |
| The posting, and up to 12 lines of your resume without your name, email address or phone number at the top of it | The AI provider you connected | Only when you press Suggest other words |
| The answers you checked, and your resume | The employer's form, in the Chrome window you can see. The employer's page may save what is typed before it is sent | When you press Fill in the form |
| Your application | The employer | Only when you press Send it, Fill it in and send, or Submit on the page |
| An email you wrote, and your resume if you attached it | Google or Microsoft, whichever you connected, and through them the person you wrote to | Only when you press Send on that email |
| Your sign-in to Google or Microsoft | They ask for it on their own page, in your own browser. Propelo never sees the password | When you connect your email |
| A request for the speech model you chose. It says nothing about you | GitHub | When you press Download, once |
| A request for the list of releases | GitHub | Only when you press Check for updates |

Nothing is sent to Propelo. There is no account, no analytics and no crash reporting in this version. With
Ollama, nothing leaves the computer at all.

The microphone is open only while you hold the key or have it turned on. What you say is turned into words on this
computer, kept only as those words, and sent nowhere: words you then send in a chat go to your AI provider like typed
ones. Holding the key acts on what you said at once; the microphone button only puts words in a box. The speech model is
downloaded from GitHub once, when you press Download, and says nothing about you.

This version cannot see the screen, and reads no file except a resume you choose. It opens a page in your browser only
when you press a button. Copy puts a draft on your clipboard when you press it.

## How the parts are kept apart

| Risk | Control | Checked by |
|---|---|---|
| A web page or another program on the computer calling the runtime | It listens on 127.0.0.1 only; every request needs a random token made at launch and passed in the environment; requests with a non-loopback Host header are refused; no cross-origin headers are ever sent | test_nothing_answers_without_the_launch_token |
| The page leaking a key | The page never receives a key after you paste it: the runtime returns only its last four characters. The page never holds the runtime's token or address; it asks the shell | test_a_key_is_checked_for_free_and_never_shown_again |
| Injected content in a model's reply running as code | Replies are shown as text; only code blocks, inline code, bold and lists get markup, built from escaped text. The content security policy allows scripts only from the app itself | test_first_run_to_first_answer_then_stop_and_restart (no script errors), the policy in `tauri.conf.json` |
| The page doing more than it should | The shell exposes seventeen commands of its own and no file, shell, network or clipboard plugin (`capabilities/default.json`) | Review of that file |
| The runtime outliving the app | It exits when the shell's end of its input closes | test_the_runtime_announces_itself_and_stops_with_its_parent, and the build check on each system |
| Propelo sending an application you didn't agree to | One step presses Submit. The gate lets it through only with your yes to exactly what the form holds, once ever for each job, and the form is read again just before. A model has no tool for it. It never presses past a check that you're a person, or when the employer asks for applications without AI | test_one_place_can_press_submit_and_only_the_gate_leads_there, test_an_answer_the_page_swaps_is_never_sent, test_when_it_will_not_press, test_killed_at_any_write_it_tells_the_truth_and_nothing_is_sent_twice |
| Something untrue in your resume | A suggested line is compared with yours. A new number, skill, name, time or a bigger claim throws it away. Words that are only new are marked and wait for your yes. The PDF is read back before it is used. The comparison knows English words, so read a line before you take it | tests/test_desktop_fit.py |
| An email you didn't agree to | One step sends. The gate lets it through only for a press of Send on exactly those words, that address and that attachment, once ever. A model has no tool for it. When the connection breaks in between, you are asked whether it went | test_the_engine_alone_never_sends, test_words_that_changed_after_the_look_are_not_sent, test_two_presses_at_once_send_one, test_when_nobody_knows_it_asks_and_never_sends_again_by_itself |
| Propelo reading your mail | It never asks for that permission, so Google and Microsoft would refuse | test_connecting_asks_only_to_send_and_keeps_the_key_out_of_the_file |
| Another page or program finishing your email sign-in | The answer must carry a random word made for that one attempt, and only this app holds the secret that turns it into a key | test_an_answer_that_isnt_from_this_sign_in_is_ignored |
| Another program taking over the Chrome window Propelo opened | It is controlled over a private pipe, not a network port, and it is not your own Chrome | test_stopping_and_closing_send_nothing |
| A posting causing actions or running code | Its text is data: shown escaped, never followed. Pages are opened by saved job or by number, never by an address the window supplies | test_a_posting_can_never_run_code_in_the_window, test_links_are_opened_by_number_only_and_only_from_the_last_answer |
| A model's instructions causing actions | The chat has no tools. On the Ask screen a model may only propose: a tool outside its plan is refused, and anything that matters needs your yes to exactly that | test_a_posting_that_gives_orders_gets_nothing_and_private_details_stay_here |
| A skill that means harm | It is text, never run, and off until you have read it. It can use only what it named, everything that needs your yes still asks, and the question says which skill was being followed | test_a_hostile_skill_gains_nothing_even_if_it_is_on_and_obeyed |
| Text that imitates the app to the AI | The marks around a posting or a skill are taken out of the text inside them | test_a_posting_cannot_write_its_way_out_either |
| Being listened to | The microphone opens on a press and closes on a release, after five minutes at most. The shell records; the page never gets the sound; it is never written to a file. Holding the wake key with any other key forgets what was heard | holding_it_alone_is_talking_until_it_is_let_go (in the shell), the packaged check `desktop/audit/probe_voice.py`, which looks for the sound on disk |
| Speech misheard as a yes | A yes is only ever a button | test_a_yes_is_pressed_never_said_and_a_question_can_be_answered_aloud |
| A speech model swapped for something else | Its size and fingerprint are in the code; anything else is thrown away, and only files known by name are unpacked | test_a_download_that_is_not_the_expected_file_is_thrown_away |
| Spending more than intended | Token counts on every reply, a monthly limit you set, no automatic change of model | test_the_monthly_limit_the_user_set_is_kept_and_nothing_is_sent_past_it |

## Known gaps

- Your details, visa answers and the record of each form are in the same unencrypted file as your chats.
- Builds are not code-signed, so the operating system cannot confirm who made them.
- Updates are not installed automatically, so a security fix needs a manual download.
- The chat file is not encrypted at rest.
- Another program running as you can read the chat file and, with your approval on macOS, the saved keys. That
  is true of any desktop app.

## Later versions

Screen, files, agents and automations each add a permission. The rule for all of them is already written
in [requirements.md](requirements.md): nothing is captured without a user action or a policy the user set, the
app shows when it is capturing and where it sends it, and sending messages, submitting forms, paying, deleting
and changing security settings always ask first.

## The wake key

Propelo wakes when Command (Ctrl on Windows) is tapped by itself. It does this without a keyboard hook. A few dozen
times a second it asks the system whether that key is down and, on a Mac, how many keys and clicks there have been in
all; on Windows, whether any other key is down at the same time. It never learns which key, keeps nothing, and needs no
permission. The code is `desktop/src-tauri/src/wake.rs`, and a test fails if a hook is ever added. It can be turned off
in Settings.
