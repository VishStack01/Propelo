# 14 · Change history

| version | date | product version | change | why |
| --- | --- | --- | --- | --- |
| 1.8 | 15 Dec 2026 | 2.16.2 (unreleased) | Redesign inventory added (16); Fresh roles gained a Swipe view and "Companies to hide"; one glossy button style on every page family; the owner's new app icon built into every size from `design/app-icon/source`. Register: R-065 to R-067 added. QA-043 to QA-045 | The owner asked for a swipe option built on research, glossy buttons, and a full list of pages and frames before the redesign |
| 1.7 | 2 Dec 2026 | 2.16.2 | Four entry documents added or rewritten from the code: product requirements (`docs/prd.md`), design system, architecture, AGENTS.md, with `tests/test_foundation_docs.py` to keep them true. Readiness re-checked for real users (12). R-063 added (dead style blocks, open); R-064 added and fixed (every scan run ended as failed) | The owner asked for the product's foundations to be written down and the product made ready for real users |
| 1.6 | 23 Nov 2026 | 2.15.0 | R-060 fixed (perk read as open worldwide); R-059 partial (sponsor sweep added, yield not yet measured) | Thin lists outside the US and India |
| 1.5 | 23 Nov 2026 | 2.14.0 | R-055 to R-058 added and fixed (matching memory and speed, first-run questions, match quality abroad); R-059 to R-062 added, open (thin results outside the US and India, India remote rule, model key for paid plans, rupee prices abroad) | New-member walkthrough and eight profiles run against the live feed |
| 1.4 | 23 Nov 2026 | 2.13.0 | R-053 added and fixed (one-server mode for a free host), R-054 added (limits of free hosting, open) | The owner's Render service was failing; first deploy on the free tier |
| 1.3 | 22 Nov 2026 | 2.11.0 | R-020 and R-022 fixed; R-050 to R-052 added (job board sign-up link, Pro pass, sponsor check and visa-jobs pages) | 14-day growth plan |
| 1.2 | 22 Nov 2026 | 2.10.0 | Register R-045 to R-049 (feed intake memory, sponsor data per country, continuous scans, database size) | Scan expansion for students abroad |
| 1.1 | 22 Nov 2026 | 2.9.1 | Interview Guarantee now ₹4,999 for 3 interviews or a second round; simpler site menu | Founder's decision |
| 1.0 | 22 Nov 2026 | 2.9.0 | Repository created: 01-15, register (44 items), QA log (35 tests), generated routes/database/workflows, sync test | Launch audit requested by the founder |

## Decisions recorded
| date | decision | reason |
| --- | --- | --- |
| 15 Dec 2026 | The app icon is the owner's own artwork, used whole at every size | The owner supplied it after declining two proposed marks; simplifying it for tab sizes is theirs to decide |
| 15 Dec 2026 | A swipe saves or passes; it never applies | The main complaint about swipe-to-apply apps is not knowing what was sent |
| 15 Dec 2026 | Buttons are the one glossy element; cards, notes and pages stay flat | The owner asked for glossy buttons; gloss everywhere would bury the notes that carry the facts |
| 15 Dec 2026 | Design skills from other authors are pinned, not committed | Their licences differ and they are 9 MB; `skills-lock.json` restores them |
| 22 Nov 2026 | Two-step sign-in required for staff and admin in production, optional for members | Staff and admin can see cases and change plans; members choose |
| 22 Nov 2026 | Copy says "several times a day", not "hourly" | Measured cadence is 5-9 h between landed feeds |
| 22 Nov 2026 | Scan stops at 60 minutes and keeps late boards' previous roles | A hung board had cancelled whole runs at the 150-minute job limit |
| 22 Nov 2026 | Register items are never deleted | Master-prompt rule: never silently remove an unresolved issue |
| 21 Nov 2026 | Site on propelo.org, app on app.propelo.org | Founder's choice |
| 17 Nov 2026 | Business plans prepaid for 30 days, nothing renews by itself | Simpler for consultancies; no surprise charges |

## How to add an entry
Bump the version (minor for new documents or sections, patch for corrections), add a row above, and note which
register items changed status.
