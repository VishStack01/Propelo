# The hourly job scan

> **On 27 December 2026** the scan knew 28,184 career pages in 13 hiring systems, read about 2,400 of them each run
> with the ones waiting longest first, and published 120,000 open jobs from 117 countries. It began as a feed for
> India, and this page still explains it that way: the hand-picked company list, the file name `india.jsonl.gz` and some
> examples come from then. The steps are the same.

Most openings at Indian product companies never reach a job board, or reach it
days later with hundreds of applicants already in. They are first posted on the
company's own careers page, and most careers pages are a thin skin over a hiring
system (ATS) that publishes every opening as public JSON. Propelo reads those
feeds directly, for about 1,400 companies, every hour.

```mermaid
flowchart LR
  List["config/companies/<br/>companies.csv<br/>(1,396 companies)"] --> Discover["propelo discover<br/>find each company's board"]
  Discover --> Boards[("feed/boards.json")]
  Boards --> Scan["propelo scan<br/>8 hiring systems"]
  Remote["9 remote job boards<br/>(public JSON / RSS)"] --> Scan
  Scan --> Feed[("india.jsonl.gz<br/>feed-latest release")]
  Feed --> Filter["propelo filter-feed<br/>your settings, known roles"]
  Filter --> Dash["dashboard"]
  Platforms["config/platforms.toml<br/>(96 platforms)"] --> Agent["agent run<br/>login-free pages, x-ray searches"]
  Agent --> Dash
```

## 1. The company list

`config/companies/curated.txt` holds about 800 hand-picked Indian product
companies and India engineering centres, grouped by category: AI-native, dev
tools and infra, SaaS, fintech, consumer, mobility / industrial / climate /
space, global companies hiring engineers in India, remote-first global companies
and more. `scripts/build_company_list.py` merges it with
[moreThanFAANGM](https://github.com/Kaustubh-Natuskar/moreThanFAANGM) (483 product
companies and startups with their careers pages, MIT licensed; saved in
`config/companies/morethanfaangm.csv`) and the Y Combinator directory (active
Indian companies plus YC companies hiring remotely) into
`config/companies/companies.csv`: 1,396 companies after removing duplicates.

Each line is `Name | aliases | city | ats:token`. The ATS part is optional:
discovery finds it.

## 2. Discovery: which hiring system does each company use?

`propelo discover` tries each company's likely board names (its name, aliases
and website domain, slugified) on ten hiring systems, most common first:
Greenhouse, Lever, Ashby, SmartRecruiters, Recruitee, Breezy, Personio,
Pinpoint, Teamtailor and Workable. Workday and iCIMS boards come from the
curated list, links found by the hiring radar, and the deep sweep's inventory.
A board counts only if it checks out:

- the board's own company name matches ours, when the feed reports one;
- for India-headquartered companies, at least one opening is in India or remote
  (a board full of US roles under the same name is usually a different company).

Results are cached in `feed/boards.json`. Companies whose careers page runs on a
system without a public feed (Darwinbox, Keka, Zoho Recruit, Freshteam, custom
pages) are listed in `feed/unmapped.csv`; the agent visits about ten of them per
run in rotation. Discovery re-checks unmapped companies every 14 days and boards
that errored on the next run, at most 400 companies per run, about 4 requests a
second per hiring system.

## 3. The scan

`propelo scan` reads every mapped board plus nine remote job boards with
public feeds (Remote OK, Remotive, Himalayas, Jobicy, Working Nomads, We Work
Remotely, Hacker News jobs, HN "Who is hiring?", Arbeitnow). It keeps tech
roles that are in India or remote and, for each, extracts the facts the gates
need from the **full** posting once: minimum years (highest figure wins,
nice-to-haves ignored), whether freshers are welcome, who can apply to a remote
role, pay in LPA, closed notices and applicant counts. Each fact keeps the
sentence it came from.

When a remote board re-lists a role that is also on the company's own board, the
company's posting wins. Boards that ask for gentle polling are respected:
Remotive is read every 6 hours, Jobicy at most hourly.

Output, published as assets of the `feed-latest` release by `.github/workflows/scan.yml` (download from `https://github.com/VishStack01/Propelo/releases/download/feed-latest/<file>`):

| File | What |
|---|---|
| `feed/india.jsonl.gz` | one open role per line, with facts and a 1,500-character summary |
| `feed/summary.json` | counts by system and region, errors, boards that failed this scan |
| `feed/boards.json` | each company's hiring system and board name |
| `feed/unmapped.csv` | companies whose careers page has no public feed |
| `feed/propelo.pyz` | the whole tool in one file, for agents that can download files but not clone: `python3 propelo.pyz filter-feed ...` |
| `feed/scan.log`, `feed/discover.log` | the last run's logs |

The feed is a public list of openings. It holds nothing about you.

### Who reads what, and when a job goes

Three jobs make a scan (`.github/workflows/scan.yml`, `propelo/shards.py`):

1. **prepare** brings back the saved state (`scripts/feed_release.py restore`) and refreshes the company and sponsor lists.
2. **read**, twelve at a time. Each career page belongs to one runner, decided by its hiring system and name. A runner first looks for new
   boards for ten minutes, then reads its pages, the ones waiting longest first. Hiring systems whose public feeds are made for this are shared by
   two to four runners. Workday and Workable answer "too many requests" when read fast, so one runner each goes at their pace.
3. **scan** puts the shares together and publishes.

| What happened to a page | What happens to its jobs |
|---|---|
| Read, and a job isn't on it any more | That job goes at once |
| The page is gone (404 or 410) | All its jobs go at once |
| Busy, down or not reached | They stay until nobody has seen them for 72 hours |
| It listed nothing for us | It is looked at twice a day instead of every scan |

**Files.** `jobs-us.jsonl.gz`, `jobs-gb.jsonl.gz` and so on hold every job in that country, `jobs-remote.jsonl.gz` remote jobs that are open to other countries
or don't say, and `jobs-other.jsonl.gz` the rest. `summary.json` lists them under `files`. `india.jsonl.gz` keeps its old name and at most
120,000 jobs, for apps installed before January 2027 and for the website.

**Never left with nothing.** A new file goes up under another name before it replaces the old one, the state before this one is kept, a
restore that finds no state stops the scan, and a scan that knows fewer than half the pages of the last one is not published.

**A trial.** Started by hand on a branch, the scan reads everything and publishes nothing.

### Rotation, countries and visa lines

- **Back to back.** Each scan starts the next one when it finishes, so boards are re-read about once an hour whatever GitHub's
  schedule does. (`propelo scan` on your own computer still reads everything in one go; `PROPELO_SCAN_MAX_BOARDS` caps it.)
- **`countries`** on each record lists ISO codes for where the role is, including places that never name the country
  ("Austin, TX", "Toronto, ON", "Eindhoven"). `summary.json` has `byCountry`.
- **`facts.visa`** holds what is known about sponsorship: the posting's own words (`status`, `quote`; `why: "citizens"` for
  citizens-only or cleared roles), for US roles `opt` and `eVerify`, for UK roles `ukRegister` and `ukSalary`, and for roles in
  the Netherlands `nlRegister` (the immigration service's public register of recognised sponsors, `propelo nl-sponsors`).
  Being on a register means the employer can sponsor, not that this role is sponsored.
- **Lists of employers that have sponsored** (`registers.yml`, weekly; `propelo registers`): `us-sponsors.csv` from the US
  Department of Labor's LCA disclosure data (certified H-1B applications), `ca-sponsors.csv` from Canada's positive LMIA
  employers (Open Government Licence - Canada) and `ie-sponsors.csv` from Ireland's employment permits issued to companies.
  Roles in those countries get `facts.visa.usLca`, `caLmia` or `iePermits` when the employer matches. A missing name is never
  reported: unlike a licence register, these lists can't say an employer cannot sponsor.

## 4. Your filters

`propelo filter-feed` runs the same gates as everything else, using your
dashboard settings, and skips roles you already have (same URL, or same company
and title). It writes ready-to-store dashboard documents:

- `kept/`: roles that pass every gate, ordered remote worldwide → remote India →
  south India, newest first;
- `skipped/`: near-misses that fail exactly one gate (experience, posting age,
  location, pay or seniority), with what would change the decision;
- `index.json`: counts, plus `gone` (roles on your dashboard whose board was
  read successfully and no longer lists them, so they closed) and `expired`
  (roles posted before your window).

The scheduled agent run spot-checks roles whose remote eligibility or
experience the posting leaves unclear, writes the rest, then spends its own
budget on the platforms the feed can't read (see [platforms.md](platforms.md)).

## Running it yourself

Fork the repo and enable Actions: the `scan` workflow runs every hour on
GitHub's free runners and publishes your fork's `feed-latest` release. Or run it locally:

```bash
propelo discover            # first run: ~40 minutes for 1,396 companies
propelo scan                # a few minutes
propelo filter-feed --feed feed/india.jsonl.gz --settings config/settings.toml --out new
```

GitHub pauses scheduled workflows in repositories with no activity for 60 days;
re-enable it from the Actions tab if that happens.

## Adding companies

Add a line to `config/companies/curated.txt` and run
`python scripts/build_company_list.py`. If you know the board (for example
`ats:lever:acme`), add it; otherwise discovery finds it. Pull requests welcome.

## Sponsor sweep

The sponsor registers say who can sponsor; the sweep finds where those employers post their jobs.

- `propelo sponsor-candidates --feed feed --boards feed/boards.json --out feed/sponsor-companies.csv` writes one row per register employer that has no mapped board yet: a readable name, the country, and one or two likely board addresses ("Monzo Bank Limited" gives `monzobank` and `monzo`). Lists with counts (US, Ireland, Canada) are taken biggest first; the UK and Dutch lists put likelier names first. Takeaways, care homes, places of worship, farms and similar are left out.
- `propelo discover --extra feed/sponsor-companies.csv` tries `PROPELO_SPONSOR_SWEEP` of them a run (500 by default, 0 turns it off), spread through the run.
- A board is kept only when it lists at least one role in that country **and** the board's own name leads back to the same register entry (exact name, or the only entry that starts with it). A board that gives no name is kept only under the employer's full name as the address, with two or more roles in the country.
- An employer with no board found is looked at again after 120 days. Only checked names are stored in `boards.json`.
- Boards found this way are read every four hours when they had roles last time, once a day when they had none.
- `summary.json` reports `sponsorSweep: {checked, kept}`.

## New boards from Common Crawl

`propelo crawl-boards` (weekly, in `registers.yml`) asks Common Crawl's public index which companies have a board on the hiring systems
we read. It reads addresses from the index only and visits no career page. Boards that neither the scan nor the open inventory knows go into
`crawl-companies.csv`, and the scan looks at each of them once like any other. The index often times out, so it asks for small parts, passes
over the ones that don't answer, and starts somewhere else the next week.
