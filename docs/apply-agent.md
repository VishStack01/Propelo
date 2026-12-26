# The apply agent

## Who presses Submit
You do. Propelo fills the form in, shows you every answer and where it came from, and stops.

It presses Submit itself only when all of these hold:
1. You named this exact site in `policy.auto_submit_sites`, because its owner allows it. LinkedIn, Naukri, Indeed and Wellfound can't be named.
2. **Every** answer in the form, required or optional, was given or checked by you. One it worked out ("1.2 years of Python", a notice period matched to a range) needs your look first.
3. The kill switch is off (`propelo resume`).
4. The role is `ready` with a passing review, or you approved it.
5. No captcha, login wall or "already applied" notice on the page.
6. The company has no submitted application in the last 180 days, and today's count is under your daily cap.

## How answers are resolved
`propelo/apply/answers.py`, in order:

1. **Never filled**: Aadhaar, PAN, passport, bank details, date of birth, passwords.
2. **What you checked**: an answer to this exact question in the package's `checked` list, with the date. For work and visas it also has to be for the same country.
3. **Work permission, sponsorship and visas**: only from `[work_rights.US]` (one block for each country, with `checked_on`). The country is the one in the question, else the one the job is in. "Do you need sponsorship" and "can you work without sponsorship" are read as opposites. An unclear question, country or list of choices goes to you, and so does an optional one.
4. **Diversity questions**: only what your profile says. Nothing there means it is left for you.
5. **Consent boxes and declarations**: always yours.
6. **Profile fields**: name, email, phone, links, location, education, pay, notice, start date, relocation, languages. An empty one is a question, not an answer.
7. **Worked out**: "years of experience with X" from the skill graph, numeric ranges, a similar question in the package (`medium`).
8. Anything else: optional is left blank, required goes to you.

## What happens on submit
1. `begin_submit` writes a `submitting` row keyed by company + canonical URL.
2. The form is filled and screenshotted (`receipts/<time>-<job>/filled.png`).
3. Submit is clicked once.
4. The page is checked for a confirmation ("Thank you for applying", "application received").
5. Confirmed → row becomes `submitted`, job becomes `applied`, `after-submit.png` saved.
6. Not confirmed → the row stays `submitting`. Every later attempt raises `NeedsHumanCheck` until you check the site or your inbox and clear it.

## Hosted auto-apply (Claude desktop app)
With the hosted dashboard, a scheduled task follows [prompts/scheduled-apply.md](../prompts/scheduled-apply.md).
It runs on your computer through the Claude desktop app, in its built-in browser
(or Claude in Chrome), so it uses the sign-ins you made there and never sees a
password.

1. **Check in.** It writes `settings/applyRunner`, which the dashboard shows as "Your computer: linked".
2. **Inputs.** Your saved application details (`profile/applicant`), the resume PDF you uploaded, and the Career Brain once built.
3. **Order.** Roles you queued, then roles you approved, then (with the switch on) roles whose must-haves your evidence covers. Newest and remote-worldwide first; at most one role per company per run; never past the daily cap.
4. **Fit check** for roles it picked itself: each must-have needs evidence in your resume or brain, and the evidence map and gaps are saved to the role.
5. **Fill.** Every field from your details; honest "No" where your evidence doesn't show a skill; short answers with one real proof point; diversity questions declined.
6. **Stop rules.** Sign-in or account pages, captchas, one-time codes, ID numbers, assessments, long essays and any guessed answer stop that role and list it under *Auto-apply needs you* with the reason, the form link, and *Try again* / *I applied* buttons.
7. **Submit once**, confirm from the page or your inbox, and record the confirmation and the resume version that was sent.

## Platform rules
- Company ATS pages (Greenhouse, Lever, Ashby, Workday, career sites) are the intended targets.
- No automation of LinkedIn (including Easy Apply) or Indeed Apply; both prohibit it.
- No account creation, passwords, OTPs or captcha solving.
- Polite pacing: one request per host per second in the scouts; one submission at a time.

## Timing
Submissions are most effective early in the employer's working day and soon
after posting. With a schedule, run the apply step in the morning of the
employer's time zone, and immediately for roles under 6 hours old.
