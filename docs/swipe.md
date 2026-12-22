# Swiping through roles: what was learned, and what Propelo does

Fresh roles has a second view, **Swipe**: one role at a time, right to save, left for "Not for me". This page
records the research behind it (read on 15 December 2026) and the rules that came out of it.

## What already exists

**Sorce** calls itself "Tinder for jobs": swipe right and its AI applies for you
([Y Combinator launch](https://www.ycombinator.com/launches/OYV-sorce-tinder-for-jobs-ai-applies-for-you),
[App Store](https://apps.apple.com/us/app/sorce-ai-job-search/id6504584959)). On Google Play it showed 4.5 stars
from about 4,200 reviews and more than 100,000 downloads when read. The company's own figures, repeated in press
coverage, are 7.5 million swipes since August 2024 and 1.6 million jobs
([Daily Dot, 8 October 2025](https://www.dailydot.com/culture/sorce-tinder-for-jobs-reactions),
[Yahoo Finance](https://finance.yahoo.com/news/tinder-jobs-app-claims-apply-173148641.html)). These are the
company's claims, not measured here.

**Earlier attempts.** Switch (2014) and Jobr used the same gesture with a two-sided match: the employer had to
swipe back. Neither is a going product today. This comes from press coverage read during the research; the
links were not kept, so treat it as background, not as a cited fact.

## What people complain about

From store reviews, [Product Hunt reviews](https://www.producthunt.com/products/sorce/reviews) and the Daily Dot
piece:

| Complaint | What it means for Propelo |
|---|---|
| A swipe right applies, and people are unsure whether anything was sent, or find a swiped job gone without an application | A swipe must never apply. Saving is the only thing a right swipe does, and the card says so |
| The same resume goes to every job | Applying stays a separate step with a tailored resume and a review |
| Few or irrelevant listings, and no way to exclude a company or a technology | "Not this company" after a pass hides that employer from then on, and it can be undone |
| No facts on the card: you swipe on a title and a logo | The card carries place, pay, the sponsor record and what the posting says about sponsorship |
| Critics say swiping on jobs cheapens hiring and feeds an arms race of automated applications | The swipe is triage only. It sits beside the list, it is never the default, and nothing leaves the account |
| A paid tier is needed to keep swiping (about $15 a week or $40 a month, by a competitor's comparison dated 14 April 2026; a rival's figure, not checked) | Swipe is in the free plan. It only sorts roles already matched |

## What the accessibility rules require

- [WCAG 2.5.1 Pointer Gestures](https://www.w3.org/WAI/WCAG22/Understanding/pointer-gestures.html) (Level A):
  anything done by a path-based gesture such as a swipe must also work with a single tap or click.
- [WCAG 2.5.7 Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)
  (Level AA): anything done by dragging must also work without dragging.

So the deck has three buttons (Not for me, Undo, Save), works from the keyboard (left arrow, right arrow, U),
announces each result to a screen reader, and fades instead of flying when the reader asks for reduced motion.

## The rules Propelo follows

1. **Right saves. Left is "Not for me". Neither applies.** The line under the buttons says: "Saving keeps the
   role for you; it never applies."
2. **The facts are on the card**: company, title, place, pay when stated, the fit score, the employer's sponsor
   record, and what this posting says. "Read the posting and every check" opens the full sheet.
3. **Everything a drag does, a button and a key do.** The buttons are 52 px tall; Undo is 44 px on a phone.
4. **The last action can be undone**, including "Not this company".
5. **A pass can say why.** "Not this company" adds the employer to "Companies to hide" in Settings, which the
   matcher already honours. The other reasons (wrong kind of role, wrong place, pay too low, too senior or too
   junior) are saved on the role's skip record.
6. **The list stays the default.** The choice of view is remembered on the device.
7. **The card moves like an object**: it follows the finger exactly from where it was grabbed, tilts slightly,
   commits on distance or a flick, and springs back otherwise. A card in flight can be caught.

## What it does not do yet

- The reasons other than "Not this company" are recorded but do not change matching. Using them needs enough
  passes to learn from, and a way to show the person what was learned.
- It has been run on the demo data in a browser (desktop, phone width, dark mode, reduced motion). It has not
  been used by a real member or tried with a screen reader by a person.
- There is no "super like", no daily limit and no streak. None is planned: they reward swiping, not finding work.

## How it is tested

`tests/test_swipe_and_gel.py`: a drag past the threshold saves and a short one springs back; the keys and the
buttons reach the end of the deck; "Not this company" appears in Settings and Undo removes it; the buttons stay
above the phone dock; reduced motion removes the tilt; and the code that handles a swipe contains nothing that
applies, submits or queues.
