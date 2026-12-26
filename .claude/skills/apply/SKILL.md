---
name: apply
description: Submit approved or auto-eligible applications on the company's own application page, filling every field from the profile, brain and reviewed package, stopping for anything that needs the user. Use for "apply to X" and for scheduled apply runs.
---

# Apply

An application can't be taken back. This skill submits only when every rule
below holds, and otherwise leaves the job in the batch with the exact reason.

## Before opening any page
- `propelo` is not paused (`propelo resume` was the last kill-switch command).
- The job is at stage `ready` with `review.json` verdict `pass` (or `approved` by the user).
- Today's submissions are under the daily cap in `config/settings.toml`.
- The company has no application in the last 180 days (the store enforces this).
- The role is scored (`evaluate` skill) at 4.0 or more, or the user pressed
  "Apply anyway" (`scoreOverride`). `propelo apply --submit` refuses otherwise.
  A role the user chose that scores under 4.0 gets needsYou "Scored X, under the
  4.0 apply line" with needsYouKind "score", never a quiet skip.

## Greenhouse, Lever, Ashby (and simple forms)
Fill it in, show the user what is in it, and leave Submit to them:
```bash
propelo apply "<apply url>" --job-id <id> --package packages/<id>/package.json
```
The runner reads every field, resolves answers with a confidence, fills,
screenshots, and stops. `--submit` presses Submit only on a site the user named in
`policy.auto_submit_sites`, and only when they gave or checked every answer. Save an
answer they confirm in the package's `checked` list with today's date. It also stops on
captchas, login walls and "already applied" notices, and its state machine
makes a second submit impossible.

## Other forms (Workday, custom sites) in a browser
Use the browser the user prefers (Claude in Chrome, Claude's built-in browser,
or Antigravity's browser agent) and follow the same rules by hand:
1. Open the company's own apply page.
2. Answer each field with the rules in `propelo/apply/answers.py`: profile first, brain second, reviewed package answers third. Diversity questions use only what the profile says; with nothing there, leave them.
   Work permission, sponsorship and visas: only from `[work_rights.<country>]` with a `checked_on` date, for the country in the question. Never infer one.
3. Stop and hand to the user for: captcha, account creation, passwords, OTPs, Aadhaar/PAN/passport/bank/date of birth, legal attestations, assessments, an essay with no reviewed answer, or any answer you'd have to guess.
4. Before submit, check: right resume version uploaded, email and phone match the profile, no placeholder text, every required field filled. Screenshot it.
5. The user presses Submit. If they allowed this site, submit once. Wait for the confirmation page or email. Screenshot it.

## Answers that get read
- Short written questions (up to about 150 words): one specific reason from the posting and one real proof point from the brain or resume, first person, no buzzwords.
- Yes/no and years-with-a-tool questions: only what the brain or resume shows. An honest "No" beats a guess that fails at the interview.
- Diversity questions: only what the profile says.
- Apply early: roles posted in the last 72 hours go first.

## Hosted dashboard
Scheduled auto-apply from the Claude desktop app follows `prompts/scheduled-apply.md`:
it reads `profile/applicant` and the uploaded resume, applies to roles you queued
(and, with auto-apply on, roles whose must-haves your evidence covers), and writes
`needsYou` with the exact reason whenever a role needs you.

## After
- Confirmed → stage `applied`, `appliedAt`, receipt path, timeline event.
- Not confirmed → leave it marked as submitting, tell the user, and don't retry until they've checked the site or their email.
- Then hand off to `outreach` for the hiring-manager note and to `tracker`.

## Never
- Apply through LinkedIn Easy Apply, Indeed Apply or any platform whose terms forbid automation.
  That includes Naukri, Wellfound, Internshala, Unstop, Instahyre, Cutshort, Hirist, iimjobs and campus
  placement portals (Superset and the like): hand those roles to the person (needsYouKind "platform"); the
  extension fills those forms when they ask, and they press Submit.
- Create accounts or enter passwords on the user's behalf.
- Solve or bypass a captcha.
