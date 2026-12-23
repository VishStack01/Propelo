# Propelo desktop and phone audit

23 December 2026. Product audited: Propelo Desktop 0.1.0, the phone app, and the cloud parts they depend on.

**Decision: NO-GO as "a desktop app you control from your phone". That product does not exist yet.** The desktop app that exists is a private AI chat window. After this audit's fixes it is close to ready for a small test group, once it is signed.

## 1. Executive summary

- **What works.** The desktop app installs, opens, chats, stops, recovers from a crash and quits cleanly on macOS and Windows build machines. The phone app signs in and approves roles on an Android emulator.
- **What does not exist.** Nothing on a phone can see or control the desktop app: no pairing, no connection, no commands. None of the 17 parts that phone control would need is built. The desktop app also has no jobs, no resume and no Propelo sign-in.
- **What blocks everyone.** The Propelo server has never started, because `SMTP_URL` is not set on Render. The phone app therefore opens to an error page. The desktop installers are unsigned, so a Mac refuses to open them.
- **What the audit found.** 45 defects, 5 of them critical. 38 are fixed and re-tested. Two of the critical ones were in the main product: two computers could send the same application, and the card on the phone could change just before the person tapped Approve.
- **What was not tried.** A person's own Mac, PC or phone; a real AI account; a screen reader; a day of use. No feature is marked production-ready for that reason.

| Measure | Result | Out of |
| --- | --- | --- |
| Built | 72% | 130 features the brief or the app calls for; partly built counts as half |
| Working when run, on every system it is for | 44% | the same 130 features |
| The same, for the desktop app as it exists today | 54% | 67 features |
| Production-ready | 0% | 130 features |

## 2. Architecture

| Part | What it is | Where it runs |
| --- | --- | --- |
| Desktop window | Plain web pages in a Tauri 2 shell written in Rust | The person's Mac or PC |
| Desktop service | A Python program packed inside the app. It listens on this computer only and needs a new secret at each start | The same computer |
| Desktop data | One SQLite file; AI keys in Keychain or Credential Manager | The same computer |
| AI provider | Anthropic, OpenAI, Gemini, OpenRouter or Ollama, with the person's own key | The provider |
| Phone app | A shell around the Propelo web app | The phone |
| Propelo server | Python (FastAPI) with PostgreSQL | Render, not started yet |
| Route from phone to computer | The person approves on the phone. An AI app on the computer, following a pasted instruction text, asks the server for work with a "computer key" | Through the server |

The desktop app is not part of that last route. The two have never been joined.

## 3. Feature matrix

The full matrix has 196 rows, because macOS and Windows are judged separately, and 18 columns: `docs/desktop/audit/feature-matrix.csv`, and the spreadsheet that goes with this report. Statuses are computed from the recorded check results by a script, not typed in.

| Status | Built | Working when run | Production-ready |
| --- | --- | --- | --- |
| Yes | 157 | | |
| Partly | 5 | | |
| No | 34 | | |
| Pass | | 94 |  |
| Partially verified | |  | 94 |
| Partially implemented | | 1 |  |
| Fail | | 7 | 42 |
| Not tested | | 81 | 47 |
| Blocked | | 13 | 13 |

## 4. How the three statuses were given

- **Built**: the code is there.
- **Working**: it was run in this audit, on that system, and did what it should. "Not tested" means exactly that, even when the same code passed on another system.
- **Production-ready**: needs failure, security, recovery, speed and real-device tests. Nothing has had the last one, so the highest mark given is "partially verified".

### Built but not working

- Installer and programs signed (macOS, Windows): macOS and Windows warn or refuse
- The system lets a downloaded copy open (macOS): Not notarised
- Chats after uninstalling (macOS, Windows): Chats stay on the disk without a word
- What the app shows today (Android, iPhone): The live app has never started: SMTP_URL is missing on Render, and the address has no DNS entry
- The app on the internet (Render): Nothing online works until this is set

### Working but not production-ready

All 94 working rows. The common reasons: not signed, and never used on a person's own computer or phone.

### Partly built

- Signed release for Google Play (Android): No signing key, no Play account
- App Store release (iPhone): No Apple account
- Spoken interview practice in the app (Android): Not tried in the app
- Several computers on the phone (Server): The second overwrites the first
- The program on the computer that applies (Mac, Windows): Not run: it would send real applications

### Not built

- **Install and release:** Automatic updates
- **App life:** Start at login; Notifications; Error log or 'send a report'
- **Career:** Sign in with a Propelo account; Career agent in the desktop app; Runs approved applications by itself
- **Assistant:** Memory across chats; Add files to a chat; See the screen; Act on the computer; Voice; Automations and schedules; Integrations (mail, calendar)
- **Interface:** Languages other than English
- **Phone control of the desktop app:** Pair a phone with the desktop app (QR or code); Phone and computer prove who they are; Encrypted connection between them; Find the computer on the same network; Connect from outside the home; Send a command from the phone to the app; See on the phone what the app is doing; Get the result back on the phone; Stop a running task from the phone; Ask on the phone before anything risky; Commands wait when the computer is asleep; Reconnect after the network drops; A repeated command runs once; Several computers or phones; Remove a lost phone; Send files between them; Notification on the phone
- **Phone app:** Phone notifications; Links in emails open the app

### Failed

- Installer and programs signed (macOS, Windows): macOS and Windows warn or refuse
- The system lets a downloaded copy open (macOS): Not notarised
- Chats after uninstalling (macOS, Windows): Chats stay on the disk without a word
- What the app shows today (Android, iPhone): The live app has never started: SMTP_URL is missing on Render, and the address has no DNS entry
- The app on the internet (Render): Nothing online works until this is set

### Could not be tested

See section 16.

### Passed everything

None. See the rule for production-ready above.

## 5. macOS

Machines: macOS 15 on Apple Silicon and on Intel, both GitHub build machines. On Apple Silicon the last two steps, removing the app and what stays behind, come from the run an hour earlier.

| Check | Result |
| --- | --- |
| Install, open, one copy, menu bar, quit, forced stop | Pass on both |
| Service checks | 44 of 44 pass; before the fixes 19 to 20 of 42 (two checks were added later) |
| Typing, streaming, Escape to stop, finishing a reply, recovery after a crash, in the real window by keyboard | Pass on both |
| Command+Shift+Space quick window | Opens |
| Key in Keychain, seen from outside, removed again | Pass |
| Time to open | under 1 s Apple Silicon, 1 to 3 s Intel |
| Memory, 5 minutes idle | 123 to 169 MB Apple Silicon, about 130 MB Intel; no growth |
| Signature, Gatekeeper, notarisation | **Fail**: a downloaded copy will not open |

Not tried: macOS 11 to 14, a person's own Mac, sleep and wake, two screens, VoiceOver. macOS offers no tool to click inside the window, so the buttons for rename, export, delete and drafts were only clicked in the real app on Linux.

## 6. Windows

Machine: Windows Server 2025, a GitHub build machine. This is not Windows 10 or 11 for home use.

| Check | Result |
| --- | --- |
| Silent install without administrator rights, Start menu, Installed apps | Pass |
| Service checks | 43 of 43 pass; before the fixes 19 to 20 of 41 (two checks were added later) |
| Typing, streaming, Escape to stop, finishing a reply, recovery after a crash, in the real window by keyboard | Pass |
| Ctrl+Shift+Space quick window | Opens and closes |
| Clicking inside the window | **Not tested**: Microsoft's test driver could not attach to the installed app in repeated tries. The same pages pass in the real app on Linux: 51 of 52 checks |
| Key in Credential Manager, seen from outside, removed again | Pass |
| Install again over a running app | Chats kept |
| Uninstall | Program, shortcut and list entry gone; **the chats stay without a word** |
| Time to open | 6 to 10 s on this machine: slow |
| Memory, 5 minutes idle | Falls from 370 to 160 MB |
| Signature | **Fail**: not signed |

## 7. Phone app

- **Android 15 emulator, app as shipped:** opens, then says it can't reach Propelo, because the server isn't there. First picture after 3.1 to 7.1 s on an emulator without a graphics card.
- **Android 15 emulator, pointed at a local server:** 16 of 16 checks pass. Wrong password, sign-in, the queue, approving, losing the connection, coming back, closing and reopening, 130% text.
- **iPhone simulator:** built, opened and photographed on an iPhone 16 Pro simulator. It shows the same "can't reach" page as shipped, and the sign-in page when pointed at a local server. Nothing was tapped: Apple's simulator tools offer no taps here.
- **Fixed here:** Retry opened Chrome instead of trying again; the message blamed the phone's connection; the server address given at build time was ignored; the card in the queue could change by itself; on an iPhone the sign-in header sat under the clock and camera.
- Missing: notifications, links from emails into the app, signed releases for either store. Stores can refuse an app that only wraps a website.

## 8. Phone to desktop

There is no phone-to-desktop control. The nearest thing is approving a role on the phone, which another AI app on a computer can then collect from the server. That route was tested with two scripted computers.

| Situation | Before | After (PR 52) |
| --- | --- | --- |
| Two computers start the same application | Both allowed in 22 of 30 tries | 0 of 30 |
| Pause on the phone, computer already has the role | Still allowed to send | Refused |
| Dismiss on the phone just before sending | Still allowed to send | Refused |
| A role nobody approved | Allowed to send | Refused |
| The computer dies half way | Phone shows "approved" for ever | "Needs you" within about 90 minutes |
| Two computers linked | Only the last is shown | Unchanged |
| Approve by a tap on the Android emulator | | The computer is offered the role 1.4 to 3.5 s later |

### The six workflows

| Workflow | Result |
| --- | --- |
| New person installs and uses the app | Works on the build machines with a stand-in AI provider. Blocked for real people by signing |
| Close and reopen: state kept | Works |
| Pair a phone and send a command | Does not exist |
| The phone loses its connection | Works for approvals: it says the approval was not saved, and agrees with the server afterwards |
| Recovery from a refused permission or a failed network | Works for a bad key, an unreachable provider, a locked password store and a crashed service |
| Update and uninstall | Reinstall and uninstall work on Windows. There is no update mechanism |

## 9. Interface and accessibility

- Automatic accessibility checks (WCAG 2.2 AA) on 12 screens in light and dark: one failure, fixed (the "Failed" label in dark mode).
- Every control has a label and can be reached by keyboard; focus is always visible.
- Fixed: Enter cancelled a rename; a draft moved to another chat; asking while another chat was being answered did nothing; the window opened partly behind the taskbar on a small screen; a locked password store left the window blank.
- The desktop app now carries your icon.
- Open: web addresses in replies are not links; no real screen reader was used; one reply at a time.

## 10. Backend, database and integration

- 921 tests pass with the cloud tests on both SQLite and PostgreSQL. None covered two computers at once before; now two do.
- The live service has one deployment, of 22 December, and it failed: "SMTP_URL is required".
- Email has only been caught locally, never sent to a real inbox. A database restore has never been tried.
- The Chrome extension was not part of this run beyond its own tests.

## 11. Security and privacy

| Finding | State |
| --- | --- |
| Deleted chats stayed readable in a second file on the disk | Fixed |
| An AI key was sent on when an address redirected to another server | Fixed |
| An AI key could be sent over plain http to the internet | Fixed: refused outside this computer and its local network |
| Chats could be read by other accounts on a Mac if the folder was opened up | Fixed: file and folder closed |
| Three known weaknesses in a Rust part (serde_json) | Fixed by updating |
| Phone backups could copy the app's data | Fixed: turned off |
| Chats are not encrypted on the disk | Open: a decision for you |
| Chats stay after uninstalling, without saying so | Open |

Held up: only the app can reach its service; a web page, another computer or a wrong secret is refused; replies cannot run code in the window; keys never appear in answers or files; another member cannot reach your roles. This was not a penetration test, and nothing here is a legal opinion.

## 12. Speed and reliability

- 2,000 chats and 60,000 messages: listing, searching and opening each stayed under 0.4 s, on Windows too.
- The service restarts itself after a crash, up to three times a minute.
- Longest run: five minutes idle. A day of real use is untested.
- Opening on Windows is slow. The packed Python service is the likely cause; that has not been measured.

## 13. Installing, updating and releasing

- Installers build for macOS (two processors) and Windows, from a clean checkout.
- **Unsigned.** You need an Apple Developer ID and a Windows signing certificate.
- **No automatic update** and no published release, so nobody could receive a fix.
- Data written by a newer version is now left alone if someone goes back to an older one.

## 14. Tests

- **Before:** 21 desktop tests, covering 84% of the desktop service. They missed most of the defects below.
- **Added:** 9 desktop tests, 3 for the computer route, 4 for the phone app and its queue. Each was written for a defect found here.
- **Audit tools kept in the repo:** `desktop/audit/` and `mobile/audit/`. They install the real app on macOS and Windows, use its window, and run the phone app on an emulator, on every push to an `audit/` branch.
- Full suite on the desktop branch: 788 passed; PR 52: 921; PR 53: 759.
- One of my own fixes had a bug: for a moment while a chat was opening, a quick Enter could send its draft to the chat being left. The window test on GitHub caught it, and it is fixed.
- Some of my own checks were wrong and were corrected, among them a Retry check that passed while Chrome was opening, and an offline check whose connection was still open.

## 15. Defects

All 45 with steps, evidence and corrections: `docs/desktop/audit/defects.csv` and the second sheet of the spreadsheet.

| No. | Defect | Severity | State |
| --- | --- | --- | --- |
| 01 | Two computers could both send the same application | Critical | Fixed, PR 52 |
| 02 | The card in the phone's Review queue could change by itself | Critical | Fixed, PR 53 |
| 03 | 'Export all chats' left out chats without saying so | Critical | Fixed, PR 54 |
| 04 | 'Delete everything' left chat text on the disk | Critical | Fixed, PR 54 |
| 05 | The Propelo server has never started | Critical | Open: owner |
| 06 | Installers and programs are not signed or notarised | High | Open: owner |
| 07 | A role dismissed on the phone could still be sent | High | Fixed, PR 52 |
| 08 | Pause on the phone did not stop a role already handed out | High | Fixed, PR 52 |
| 09 | A role nobody approved could be started | High | Fixed, PR 52 |
| 10 | A computer that dies half way is invisible | High | Fixed, PR 52 |
| 11 | Retry in the phone app opened Chrome | High | Fixed, PR 53 |
| 12 | Stop was labelled Failed | High | Fixed, PR 54 |
| 13 | A message vanished when the local service had crashed | High | Fixed, PR 54 |
| 14 | A reply cut off half way looked finished | High | Fixed, PR 54 |
| 15 | Deleting chats lifted the monthly limit | High | Fixed, PR 54 |
| 16 | A key was sent over plain http to the internet | High | Fixed, PR 54 |
| 17 | A key was sent on after a redirect | High | Fixed, PR 54 |
| 18 | A damaged data file stopped the app from opening | High | Fixed, PR 54 |
| 19 | A locked password store left a blank window | High | Fixed, PR 54 |
| 20 | No automatic update and no release | High | Open |
| 36 | Chats stay after uninstalling without a word | Medium | Open |
| 37 | The phone shows only the last linked computer | Medium | Open |
| 38 | Slow first start on Windows | Medium | Open |
| 45 | Web addresses in replies are not links | Low | Open |

## 16. Not tested or blocked

| What | Why | What is needed |
| --- | --- | --- |
| Real AI providers | No account was used | You: type your own key into the app and send one message to each |
| Windows 10 and 11, macOS 11 to 14, a person's own machine | Only build machines were available | One or two testers |
| Opening a downloaded copy | Not signed | Apple and Windows certificates |
| A real update | One version exists and there is no updater | A second version, and the updater |
| Screen readers, sleep and wake, two screens, tray menu clicks, shortcut already taken | Needs a person at a real computer | About an hour with a checklist |
| A real Android phone or iPhone | No device; the iPhone also needs an Apple account | A phone, then store accounts |
| Anything online: sign-up email, the live phone app, backups | The server has not started | Set `SMTP_URL` on Render |
| The AI app that fills in applications | It would send real applications | A test employer page, or your decision to build it into the desktop app |
| A day or more of use | Not in one audit | Testers |

The matrix marks each row that depends on these.

## 17. Corrections and priorities

| Order | What | Who |
| --- | --- | --- |
| 1 | Merge PR 52 and PR 53: they stop double and wrong applications | You say yes |
| 2 | Set `SMTP_URL`, `MAIL_FROM` and `SUPPORT_EMAIL` on Render, then the DNS entry for app.propelo.org | You |
| 3 | Decide what the desktop app is for (section 18) | You |
| 4 | Apple Developer ID and Windows certificate | You |
| 5 | Automatic updates; an error log the person can send | Claude |
| 6 | One hour with a real Mac, PC and phone, using a checklist | You, or a tester |
| 7 | Show every linked computer on the phone; say that chats stay after uninstalling; links in replies | Claude |

## 18. Recommendation and roadmap

| Product | Decision |
| --- | --- |
| Desktop app controlled from a phone, as in the brief | **NO-GO**: not built |
| Desktop AI chat app, for the public | **NO-GO**: unsigned, no updates, never used on a real person's machine |
| Desktop AI chat app, for a few invited testers | **CONDITIONAL GO**: after signing and one hour on a real Mac and PC |
| Phone app | **NO-GO** until the server runs; then test on real phones |

**Decide first: should there be a desktop app at all now?** Today it is a general AI chat app and does nothing for a job search. The website and phone app are what people would pay for, and neither is live. My advice is to finish those first. Then turn the desktop app into the part that applies on the person's computer, controlled from the phone. That would join the two halves.

1. **Get live.** Merge the two fixes, start the server, test sign-up with a real inbox and a real phone.
2. **Make the desktop app releasable.** Signing, updates, an error log, real machines.
3. **Agree the phone link before building it.** Suggested: through the Propelo server, not directly between devices. The computer shows a code; the phone, already signed in, scans it; the computer keeps its own key in Keychain or Credential Manager. Every command has a number so it runs once, an end time, and a Stop. Anything that sends an application asks on the phone first. A lost phone or computer can be removed in one tap.
4. **Build it in this order:** pairing and removal; live status; Stop; approve one application; several computers. Test each on real devices before the next.
5. **Then** voice, files, memory and automations, if people ask for them.
