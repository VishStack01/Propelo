# Propelo Desktop: the whole job hunt in one app

Written 24 December 2026, after the owner chose this product. It replaces the general assistant as the purpose of
the desktop app. The chat stays, as one screen of five.

**In one sentence:** a Mac and Windows app where ten bots run your job hunt, from the first search to the visa
dates after the offer, on your own computer, and nothing is sent or submitted without you.

## How the bots work

One engine, ten names. The bots share one profile, one resume, one set of visa dates, one list of jobs, one
activity list and one Stop. A bot is an owner for part of the work, not a separate program: ten separate agents
would ask the same questions ten times, cost more and disagree with each other.

Each task is ordinary code with tests wherever there is a right answer (is this employer on the register, how many
days are left, is this pay above the minimum). An AI model will be used only for writing and reading, from step 2,
and what it writes is checked before the person sees it.

| Bot | Part of the hunt | What it does in version 0.4 |
|---|---|---|
| Gatekeeper | Are you allowed to work there? | Check my visa |
| Brain builder | Your resume and profile | Check my resume |
| Scout | Finding jobs | Open Jobs |
| Researcher | Other ways in | Find employers that sponsor |
| Tailor | Applications | Fill in an application form, Compare my resume with a job |
| Networker | People and messages | Find who to ask, Write the sponsor cost sheet |
| Tracker | Keeping track | What needs a follow-up?, Open Applications |
| Coach | Interviews | Practise my resume |
| Analyst | Offers and pay | How is it going?, Check an offer |
| Guide | After the offer | Show my dates |

The names are the agent roles already used in `AGENTS.md`, plus Guide. Each can be renamed in the app.

## Steps

Each step ends with something that can be opened and used, and waits for the owner before the next one starts.

| Step | What a person can do after it | State |
|---|---|---|
| 1 | Find real jobs, see why each fits, approve or skip, open the application, keep track, and ask each bot for its first task | Built, 24 December 2026 |
| 2a | Approve a job and have the form filled in, in a separate Chrome window, from their own details, resume and answers. After their yes the app presses Submit once, or they press it, and the app records the employer's confirmation | Built, 26 December 2026; sending added 27 December. Works with practice forms in Chrome on a build Mac. Not yet tried with a real submission |
| 2b | A resume and written answers drafted for that job, each line tied to something in their own record | Next |
| 3 | Approve an email to a hiring manager or recruiter and have it go from their own Gmail or Outlook | Built, 27 December 2026, and tried only against a stand-in for Google and Microsoft. It needs [Propelo's registration with them](mail.md) before anyone can connect. Sending in the other person's morning isn't built |
| 4 | Have replies read, applications moved along, and follow-ups stopped when someone answers | Planned |
| 5 | Prepare for each interview and compare offers | Planned |
| 6 | Voice, approving from a phone, signed installers that update themselves | Planned |

Step 3 needs Google's approval to send from Gmail, and step 4 the stricter approval to read it, with a yearly
outside security check. Steps 2b to 5 need a decision on who pays for the AI.

How step 2a will be tried with real people first: [the pilot](pilot.md).

## All 56 features asked for

The owner's two lists hold 82 lines; the first list is inside the second, which leaves these 56.
6 work now, 17 partly work, 10 are coming in a numbered step, 19 are wanted but not scheduled, and 4 are done differently from
the request, with the reason. The app shows the same list on each bot's page.

| No. | Feature | Bot | State | Note |
|---|---|---|---|---|
| 1 | Degree recognition check | Gatekeeper | Later | Needs each country's official list, checked and dated. |
| 2 | Shortage occupation match | Gatekeeper | Later | Needs each country's official list, checked and dated. |
| 3 | Visas that need no employer | Gatekeeper | Later | A checklist from the official pages, not a verdict: that is legal advice. |
| 4 | English test waivers | Gatekeeper | Later |  |
| 5 | Resume store and reader | Brain builder | Partly works | One resume for now, kept on this computer and attached for you. |
| 6 | Resume layout for each country | Brain builder | Coming | Step 2 |
| 7 | Work permission line for your resume | Brain builder | Coming | Step 2 |
| 8 | Explain local results to foreign employers | Brain builder | Coming | Step 2, with your figures only |
| 9 | LinkedIn and GitHub profile help | Brain builder | Later | Drafts only. LinkedIn doesn't allow software to edit profiles. |
| 10 | One-page portfolio link | Brain builder | Later |  |
| 11 | Jobs straight from career pages | Scout | Works now |  |
| 12 | Government sponsor records | Scout | Partly works | UK, US, Ireland and Netherlands. Not the EU Blue Card. |
| 13 | Fine print that rules you out | Scout | Works now |  |
| 14 | Sponsor numbers and visa pay levels | Scout | Partly works | US filing counts and UK, Irish and Dutch pay minimums. No approval rates. |
| 15 | Companies that just raised money | Scout | Later |  |
| 16 | Match and missing skills | Scout | Works now | Shows the skills found and missing instead of a made-up percentage. |
| 17 | Filters for pay, remote and visa | Scout | Partly works | Country, remote, visa and experience. A pay filter comes in step 2. |
| 18 | US employers outside the H-1B lottery | Researcher | Later | Needs a checked list of exempt employers. |
| 19 | Company transfer routes | Researcher | Later |  |
| 20 | Remote first, move later | Researcher | Later |  |
| 21 | E-Verify check for STEM OPT | Researcher | Partly works | When the posting says so. The official list comes later. |
| 22 | Resume for each job | Tailor | Partly works | Puts your lines that answer the posting first and shows what is missing. It adds nothing you didn't say. One plain layout, and it needs Chrome or Edge to make the PDF. |
| 23 | Fill in application forms | Tailor | Partly works | On a Mac, in a separate Chrome window. Sent once, after you say yes to that one. Not LinkedIn: it bans this and can close your account. |
| 24 | Answer the sponsorship question | Tailor | Works now | Always your own answer, asked country by country. It never guesses and never hides that you need a visa. |
| 25 | Cover letters and written answers | Tailor | Partly works | Asks you and keeps your answers. Drafting them for you needs an AI key and comes next. |
| 26 | Find the hiring manager | Networker | Partly works | Opens the right search for you to pick the person. |
| 27 | Work email addresses | Networker | Done differently | Step 3. Only addresses published by the company. No guessing, no copying from LinkedIn. |
| 28 | People who made the same move | Networker | Partly works | By shared school or employer. Never by nationality. |
| 29 | Personal cold emails | Networker | Partly works | Written in Mail, sent from your own Gmail or Outlook when you press Send. Works once Propelo is registered with Google and Microsoft. |
| 30 | Answer worries about visas | Networker | Partly works | In the cost sheet. |
| 31 | Sponsor cost sheet for employers | Networker | Works now |  |
| 32 | Referral requests | Networker | Works now | Drafts. You send them. |
| 33 | Recruiters who place people from abroad | Networker | Later |  |
| 34 | Send in their morning | Networker | Coming | Step 3 |
| 35 | Follow-ups that stop on a reply | Networker | Coming | Step 4 |
| 36 | Board of applications | Tracker | Partly works | Marks an application sent when the employer's page confirms it. Reading replies from your inbox is step 4. |
| 37 | Know when an email is opened | Tracker | Done differently | Not hidden tracking: it breaks trust and many mail apps block it. Visits to your portfolio link could come later. |
| 38 | One inbox and reminders | Tracker | Partly works | Follow-up reminders now; replies in step 4. |
| 39 | Company and interviewer brief | Coach | Coming | Step 5 |
| 40 | Practice interviews | Coach | Partly works | Questions on your resume. Role practice comes in step 5. |
| 41 | Past interview questions | Coach | Later | Only with a source for each question. |
| 42 | Thank-you notes | Coach | Coming | Step 5 |
| 43 | Compare the pay | Analyst | Partly works | Against the posting and visa minimums. No market data yet. |
| 44 | Tax and cost of living | Analyst | Later | Needs each country's official tax tables. |
| 45 | Visa time and moving costs | Analyst | Partly works | The employer's costs and waiting times, in Networker's cost sheet. |
| 46 | Negotiation scripts | Analyst | Coming | Step 5 |
| 47 | Notice period plan | Analyst | Later |  |
| 48 | Document checklist | Guide | Later |  |
| 49 | Visa appointment slots | Guide | Done differently | Reminders and the right page to open. The booking sites ban software that watches for slots. |
| 50 | Can my partner work? | Guide | Later | From the official pages only. |
| 51 | Route to permanent residence | Guide | Later | From the official pages only. |
| 52 | If you lose your job | Guide | Partly works | The 60-day count for H-1B. Other visas later. |
| 53 | Visa questions | Guide | Done differently | Answers that quote the official page, never a verdict on your case: that needs a licensed adviser. |
| 54 | Bank, tax number and credit | Guide | Later |  |
| 55 | First place to live | Guide | Later |  |
| 56 | Renewals and registration dates | Guide | Partly works | Your visa dates now. Registration and tax dates later. |

## What we take from other projects

| Project | Licence | Used | Not used |
|---|---|---|---|
| [freefall](https://github.com/walidboulanouar/freefall) | MIT: code may be used with credit | Ideas in step 1: it can always be stopped (Esc), everything done is written down, and it shows real work before asking for a key. For step 2: ask only before what can't be undone, a dry run that shows and touches nothing, and never logging what was typed. No code copied so far | Controlling the whole screen by picture. It sends the screen to an AI company and is slower and less exact than filling a form through the browser |
| [agentes.chat](https://github.com/agentes-chat/agentes-chat) | AGPL-3.0: copying code would put Propelo under the same licence | Ideas only, from its public description: bots with a role and an owner, approval cards, an approved action that runs once exactly as approved | All of its code |

## Limits we keep

- **Not "entire control" of the computer.** Propelo works in its own window and on the one form the
  person approved. In a public test of long computer tasks (OSWorld 2.0), the best
  general agent fully finished 44%.
- **Not "perfect accuracy".** No software has it. Instead each result shows where it came from, a task that can't
  be done says so, and nothing is called sent or received without proof.
- **LinkedIn, Naukri, Indeed and Wellfound are never automated.** LinkedIn bans it and closes accounts.
- **No passwords, one-time codes, captchas, new accounts, passport, Aadhaar, PAN, bank details or dates of birth.**
- **No visa verdicts.** Official rules with their source and the date they were checked. A person's own case needs
  a licensed adviser.
