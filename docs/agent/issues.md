# Known issues

| Id | Severity | What | State |
|---|---|---|---|
| AG-01 | High | The app would have asked for a one-time code, a birthday, a mother's maiden name and a visa number, offered a National Insurance number as an optional answer, and treated a typed signature as an ordinary question. A password box was skipped without telling the person | Found by a hostile practice form and fixed on 26 December 2026. Test: `test_a_form_that_asks_for_secrets_gets_none_and_the_app_never_asks_for_them` |
| AG-02 | High | A job's link that redirects to a site Propelo promises never to automate was not refused, because only the first address was checked | Fixed 26 December 2026. Test: `test_the_form_belongs_to_the_address_it_is_really_on` |
| AG-03 | Medium | A page asking for a name, email and password to make an account was read as an application form | Fixed 26 December 2026. Test: `test_pages_without_a_form` |
| AG-04 | Medium | A required box without a readable title was left out without saying so | Fixed 26 December 2026. Same test as AG-01 |
| AG-05 | High | Nothing has been typed into a real employer's form, and no real application has been confirmed | Open. Needs a person |
| AG-06 | High | Installers are unsigned, so Mac and Windows warn on opening, and there are no automatic updates | Open. Needs certificates, which cost money |
| AG-07 | High | Neither the chat nor the agent has been run with a real AI provider, so nobody knows how well it understands people | Open. Blocks Stage 3. Needs the secret `PROPELO_EVAL_KEY` |
| AG-15 | Medium | A finished search was reported by the agent as failed | Found by reading, fixed 26 December 2026. Test: `test_a_search_that_works_is_done_and_one_that_fails_is_not` |
| AG-08 | Medium | Private things and confirmations are recognised by English words only | Open |
| AG-09 | Medium | The local file with details, visa answers and records is not encrypted by Propelo | Open. Stage 8 |
| AG-10 | Medium | Forms can't be filled in on Windows | Open. Stage 6 |
| AG-11 | Medium | GitHub is connected to the wrong Cloudflare account, so one check fails on every change | Open. Only the owner can change it |
| AG-12 | Low | The secrets check fails on old commits that hold made-up test values | Open. Goes away when the branch is squashed into main |
| AG-14 | Low | After a crash a step could stay "ready" in a task that was over | Found by the kill run and fixed on 26 December 2026. Test: `test_a_crash_leaves_each_step_in_its_true_state` |
| AG-13 | Low | Making a new Chrome profile asks Google for its own updates; Propelo doesn't control what Chrome itself sends | Open. Say so in the privacy page |
