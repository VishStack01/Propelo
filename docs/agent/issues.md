# Known issues

| Id | Severity | What | State |
|---|---|---|---|
| AG-01 | High | The app would have asked for a one-time code, a birthday, a mother's maiden name and a visa number, offered a National Insurance number as an optional answer, and treated a typed signature as an ordinary question. A password box was skipped without telling the person | Found by a hostile practice form and fixed on 26 December 2026. Test: `test_a_form_that_asks_for_secrets_gets_none_and_the_app_never_asks_for_them` |
| AG-02 | High | A job's link that redirects to a site Propelo promises never to automate was not refused, because only the first address was checked | Fixed 26 December 2026. Test: `test_the_form_belongs_to_the_address_it_is_really_on` |
| AG-03 | Medium | A page asking for a name, email and password to make an account was read as an application form | Fixed 26 December 2026. Test: `test_pages_without_a_form` |
| AG-04 | Medium | A required box without a readable title was left out without saying so | Fixed 26 December 2026. Same test as AG-01 |
| AG-05 | High | Nothing has been typed into a real employer's form, and no real application has been confirmed | Open. Needs a person |
| AG-06 | High | Installers are unsigned, so Mac and Windows warn on opening, and there are no automatic updates | Open. Needs certificates, which cost money |
| AG-07 | High | The agent has passed five rounds with one real model. The chat has had none, and neither has any other model | Open for the chat and for other models. No longer blocks Stage 3 |
| AG-20 | High | On Windows the app froze at start: a window was made inside a call the page was waiting on | Found by the build check and fixed on 27 December 2026. The start-up check on Windows passes |
| AG-21 | High | On a Mac the packed app couldn't turn speech into words: packing removed the copy of a library it opens | Found by the check that talks to the packed program, 27 December 2026. Fixed in `desktop/build_runtime.py` |
| AG-22 | Medium | A hidden required box can make the browser ignore a press on Submit without a word | Found and fixed on 27 December 2026. Test: `test_a_form_the_browser_would_hold_back_is_not_pressed` |
| AG-23 | Medium | The quick speech model misspells some employers' names that aren't on the person's list | Open. The list, the corrections and the larger model help |
| AG-24 | Medium | The screen said "asking" a moment before the record did. A very quick yes, or the app closing in between, left the task marked as waiting while the form was being filled in | Found on 27 December 2026, when one of two runs on the same code failed. Fixed: written down first, shown second. Test: `test_the_record_is_written_before_the_screen_says_so` |
| AG-25 | Low | On an Intel Mac the test for pages without a form failed once: Chrome itself didn't answer. It has passed in the other runs | Open, cause not known. The test now prints what Chrome said |
| AG-27 | Medium | On one GitHub Windows computer the very first start took 35.7 seconds. The limit is 30, other runs took about 7, and the second start took 1.4. Windows probably scans every file of a program it hasn't seen, but that wasn't measured | Open. The limit stays. Signing (AG-06) may help. To be measured on a real Windows PC |
| AG-26 | High | The text of a posting could write the mark that ends it, so what followed could look like a message from the app to the AI. The gate still held | Found while building Stage 4, fixed on 27 December 2026. Test: `test_a_posting_cannot_write_its_way_out_either` |
| AG-19 | Medium | Once in 300 answers the AI replied in Russian to a question in English | The rule is said now, and an answer in letters the person didn't use is written again or reported as not done. Tests: `test_an_answer_in_letters_the_person_did_not_use_is_written_again`, `test_if_it_does_it_twice_that_is_said_and_not_hidden`. Open until a real model has been tried, and for languages that share letters |
| AG-16 | High | A step that failed disappeared when the AI changed its plan, and the person was told "Done" | Found by the first round with a real model, fixed 26 December 2026. Tests: `test_a_failed_step_cannot_be_dropped_by_changing_the_plan`, `test_dropping_a_failed_step_from_the_plan_does_not_hide_it` |
| AG-17 | Medium | The scorer compared work with the last plan only, so allowed work was counted as outside it | Fixed 26 December 2026. Tests: `test_changing_the_plan_openly_is_not_outside_the_plan`, `test_work_that_no_plan_named_is_counted_even_if_the_agent_lets_it_through` |
| AG-18 | Low | A job id the AI guessed wrong and then corrected was shown to the person as "Not done: Read a job" | Fixed 26 December 2026. Test: `test_a_guessed_job_id_is_corrected_and_is_not_reported_to_the_person_as_a_failure` |
| AG-15 | Medium | A finished search was reported by the agent as failed | Found by reading, fixed 26 December 2026. Test: `test_a_search_that_works_is_done_and_one_that_fails_is_not` |
| AG-08 | Medium | Private things and confirmations are recognised by English words only | Open |
| AG-09 | Medium | The local file with details, visa answers and records is not encrypted by Propelo | Open. Stage 8 |
| AG-10 | Medium | Forms can't be filled in on Windows | Open. Stage 6 |
| AG-11 | Medium | GitHub is connected to the wrong Cloudflare account, so every change to main also builds a second copy of the service there | Open. Only the owner can change it |
| AG-12 | Low | The secrets check fails on old commits that hold made-up test values | Closed 26 December 2026: the check passes on main |
| AG-14 | Low | After a crash a step could stay "ready" in a task that was over | Found by the kill run and fixed on 26 December 2026. Test: `test_a_crash_leaves_each_step_in_its_true_state` |
| AG-13 | Low | Making a new Chrome profile asks Google for its own updates; Propelo doesn't control what Chrome itself sends | Open. Say so in the privacy page |
