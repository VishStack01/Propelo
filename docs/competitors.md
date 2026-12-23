# How Propelo compares

Four products shaped the 2.0 feature set: Simplify, Teal, Jobright and Salvo. This page lists what each is known for, what Propelo built in response, and where Propelo deliberately does something different. Their features and prices change often; this reflects their public pages and reviews in November 2026. Nothing here copies their code, design or text.

## At a glance

| | Simplify | Teal | Jobright | Salvo | Propelo |
|---|---|---|---|---|---|
| Where roles come from | Job boards and its own list | Any board you save from | Its own index plus boards | A live index of employer ATS pages | ~1,800 company career pages, scanned several times a day, matched within 15 minutes of each scan on Ultra |
| Why a role was kept | Match score | Keyword match | Match score | Fit summary | A quote from the posting for every check, and every skip logged with its reason |
| Resume tailoring | AI rewrite | AI writing tools | Tailored resume | Tailored per role | Only facts from your profile; a claims checker flags anything it can't trace |
| Applying | Autofill extension; paid autopilot | Manual | Autofill; AI agent | Auto-apply on employer ATS | Autofill extension, and auto-apply from your own computer above a 4.0 fit line |
| Recruiter emails | No | Templates | Referral intros | Sent automatically | Drafted, or sent from your own Gmail when you turn it on, with limits and an opt-out |
| Copilot | No | No | Yes (Orion) | No | Ask Propelo, grounded on your pipeline |
| Scam check | No | No | Yes | Posting check | Rule-based, quoting the words that triggered it; unsafe postings are never auto-applied |
| Pricing | USD only | USD only | USD only | USD only | $0 / $39 / $79 a month in local currency, or a 90-day pass ($99 / $189) paid once |
| Open source, self-hostable | No | No | No | No | Yes, MIT |

Approximate paid prices seen: Teal about $29 for 30 days, Jobright Turbo $39.99 a month, Salvo Turbo $49 a month. Propelo: $22.50 (Pro) and $48.50 (Ultra) outside India.

## What Propelo added for 2.0, and where the idea came from

| Feature | Seen at | Propelo's version |
|---|---|---|
| Contacts | Teal | A Contacts page with linked roles, last contact and follow-up dates, filled from your roles' outreach in one click |
| Save from any job site | Teal, Simplify | The extension's **Save to Propelo** reads the page's JobPosting data on company sites. On LinkedIn, Naukri, Indeed and Wellfound it reads nothing from the page: only the link and tab title |
| Copilot | Jobright | **Ask Propelo**, answering from your profile, pipeline and filters, with links into the app; capped by plan |
| Application receipts | Salvo | Every auto-applied role keeps the confirmation text and the fields filled (never sensitive ones), printable |
| Recruiter and referral emails | Salvo, Jobright | Drafted by default. Opt-in sending from your Gmail: approved template, public-source addresses only, 10 or 25 a day, follow-ups on day 7 and 14, stops on reply, global opt-out |
| High volume | Salvo | Ultra allows up to 1,000 applications a month, each still above the apply line and through the scam check |
| Interview prep page | Salvo | A one-page prep sheet per role: likely questions mapped to your own stories, honest answers for gaps, questions to ask |
| Mock interviews | Salvo, Jobright | Already in Propelo; now counted per plan |
| LinkedIn profile review | Jobright and others | You paste your profile text; Propelo never opens LinkedIn |
| Scam detection | Jobright | Shared rules on the server and in the app, with the quote that triggered each warning |

## Where Propelo is different on purpose

- **Every claim is defensible.** Tailoring never adds a skill, number or employer that isn't in your profile, and screening answers it can't back up are left for you.
- **No automation on sites that forbid it.** No LinkedIn messages, Easy Apply, Naukri or Indeed automation, ever.
- **Quality over volume.** High-volume plans still respect the 4.0 apply line, one application per company per six months, and the scam check.
- **Emails are yours.** Automatic emails go from your own mailbox, only to public addresses, with an opt-out that every Propelo user honours.
- **Your data can leave.** Export everything, delete everything, or run the whole thing yourself.

## What their users complain about, and what Propelo does about it

Read on 2 December 2026 from public reviews: Trustpilot, browser add-on stores and university careers pages. Low
ratings only, paraphrased. Counts are of the reviews visible on the pages linked, not of all reviews, and a
product with thousands of happy reviewers can still appear here. Several products have no public reviews at all
(Tsenta, SponsorJobs, Student Circus, Interstride's app), which says nothing about them either way.

| Complaint | Where it shows up | What Propelo does | Proof in this repository |
|---|---|---|---|
| Charged after cancelling, a trial that turns into a charge with no reminder, refunds refused or the refund rule hidden | [JobCopilot](https://uk.trustpilot.com/review/jobcopilot.com) (2.0 of 5, 99 reviews), [Simplify](https://uk.trustpilot.com/review/simplify.jobs) (3.1, 19), [LazyApply](https://au.trustpilot.com/review/lazyapply.com) (2.1, 110), [Teal](https://www.trustpilot.com/review/tealhq.com?page=4), [LoopCV](https://nl-be.trustpilot.com/review/loopcv.pro), [UK Visa Jobs](https://www.trustpilot.com/review/ukvisajobs.com) | No trial that converts: Free is free. A 90-day pass is paid once and never renews. Monthly plans cancel in Settings, and an email goes out 3 days before each renewal with the date, the price and how to stop it. First payment refunded within 7 days; a renewal after cancelling is always refunded | `tests/test_cloud_plans.py` (renewal notice, cancel, passes), `/refunds` page |
| Support never answers, or only a chatbot does | [LazyApply](https://au.trustpilot.com/review/lazyapply.com) (10 of 13 low reviews seen), [Migrate Mate](https://nl.trustpilot.com/review/migratemate.co), [Teal](https://www.trustpilot.com/review/tealhq.com?page=3), [AIApply](https://checkthat.ai/brands/aiapply/reviews) | A person replies within two working days, at an address printed on every legal page. No chatbot stands in for support | Stated in the terms. Not measured: there are no customers yet |
| Roles that are irrelevant, closed, expired or shown twice | [JobCopilot](https://uk.trustpilot.com/review/jobcopilot.com) (7 low reviews seen), [Sonara](https://ca.trustpilot.com/review/sonara.ai), [LoopCV](https://nl-be.trustpilot.com/review/loopcv.pro), [Teal](https://www.trustpilot.com/review/tealhq.com?page=4), [Jobright](https://uk.trustpilot.com/review/jobright.ai?page=8) | Roles come from employers' own career pages, scanned through the day. Every kept role shows the quote behind each check and its age; closed postings are detected; the same role in several cities or on several boards is one card; excluded title words are honoured | `tests/test_extract.py`, `tests/test_dedupe_roles.py`, `propelo/gates.py` |
| The AI invents resume content, or the tailoring is poor | [JobCopilot](https://uk.trustpilot.com/review/jobcopilot.com), [Simplify](https://uk.trustpilot.com/review/simplify.jobs), [Teal](https://www.trustpilot.com/review/tealhq.com?page=4), [AIApply](https://checkthat.ai/brands/aiapply/reviews) | Tailoring uses only facts in the person's own profile, and a claims checker flags any line it cannot trace back | `tests/test_claims.py` |
| Autofill leaves blanks or fills the wrong thing without saying; the automation fails or applies to the wrong roles | [Simplify](https://uk.trustpilot.com/review/simplify.jobs) (6 low reviews seen), [LazyApply](https://au.trustpilot.com/review/lazyapply.com) (8), [Jobright](https://uk.trustpilot.com/review/jobright.ai?page=8), [LoopCV](https://nl-be.trustpilot.com/review/loopcv.pro), [Sonara](https://resumly.ai/alternatives/sonara-alternatives) | The extension lists what it filled and what it left for the person, skips sensitive fields, and never presses Submit. Nothing is auto-applied below the 4.0 fit line, and one company gets one application in six months | `tests/test_extension.py` |
| Hundreds of applications and no interview | [JobCopilot](https://uk.trustpilot.com/review/jobcopilot.com), [Sonara](https://ca.trustpilot.com/review/sonara.ai), [Teal](https://www.trustpilot.com/review/tealhq.com?page=4) | Propelo does not sell volume. It cannot promise interviews either, and says so. The Interview Guarantee is optional, sold separately, and its conditions are printed beside the offer | `website/index.html`, `/refunds` |
| The product is not what the page promised: "free" that is not, a rating shown that is not real, a guarantee with terms nobody saw | [JobCopilot](https://uk.trustpilot.com/review/jobcopilot.com), [Teal](https://www.trustpilot.com/review/tealhq.com?page=4), [Simplify](https://uk.trustpilot.com/review/simplify.jobs), [UK Visa Jobs](https://www.trustpilot.com/review/ukvisajobs.com) | Finding and checking roles is free with no card. No ratings, testimonials or user counts appear anywhere, because there are none yet | Read on the landing and pricing pages, 2 December 2026: none present |
| A customer's name, photo or words used in marketing without consent; spam after signing up | [Migrate Mate](https://nl.trustpilot.com/review/migratemate.co), [JobCopilot](https://uk.trustpilot.com/review/jobcopilot.com), [LoopCV](https://nl-be.trustpilot.com/review/loopcv.pro) | The privacy terms say a person's name, photo, words or results are never used to promote Propelo without written agreement. No advertising cookies, no data sold, job alerts off until switched on | `/privacy` page, `tests/test_cloud_worker.py` (alerts are opt-in) |
| A "sponsorship" label that turns out wrong: the employer holds a licence but this role is not sponsored, or the field was typed in by the employer | [UK Visa Jobs](https://www.trustpilot.com/review/ukvisajobs.com), [Handshake, as a college careers office describes it](https://careers.amherst.edu/resources/navigating-handshake-as-an-f-1-international-student/), [a post on Blind](https://www.teamblind.com/post/visa-sponsorship-filter-tnxefcob) | Two separate facts on every role: whether the employer is on the official register, and what this posting itself says about sponsorship, quoted. A licence is never shown as a promise | `dashboard/app.html`, `tests/test_extract.py` |
| The extension slows the whole browser | [Simplify on Firefox](https://addons.mozilla.org/en-US/firefox/addon/simplify-jobs/reviews/?score=2) | The extension runs only on the tab where the person clicks it. It has no script that loads on every page | `extension/manifest.json` |
| People posing as recruiters who charge for sponsorship | [The PIE News, 24 February 2025](https://thepienews.com/increasing-job-scams-targeting-intl-students-in-uk-sparks-campaign/) | A scam check on every posting that quotes the words that triggered it; flagged postings are never auto-applied. Propelo never charges for a job or a certificate of sponsorship | `propelo/scamcheck.py`, `tests/test_every_role.py` |

Not yet answered by Propelo:

- **"I told it I didn't want this kind of job and it kept showing them"** (Sonara, JobCopilot). Propelo honours
  excluded title words and a company blocklist, but there is no one-click "not for me" on a role that the matching then learns from.
- **Proof.** Every row above is a design choice with a test. None is a result a customer has confirmed.

