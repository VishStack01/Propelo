# Talking to Propelo, and the notch

Asked for on 27 December 2026: speech in the chat, a notch like NotchNook that works the way HeyClicky does, and the
useful parts of HeyClicky and Wispr Flow. This records what those apps do, what Propelo takes, what it leaves and why,
and whose code is used.

## What was looked at

| App | What it is | Licence | Used here |
|---|---|---|---|
| [HeyClicky](https://www.heyclicky.com/) | Hold a key and talk; it can look at the screen, point and act | Closed; [an early version](https://github.com/farzaa/clicky) is MIT | Ideas only |
| [Wispr Flow](https://wisprflow.ai/features) | Dictation into any app, tidied up | Closed | Ideas only |
| NotchNook, and the open notch apps (boring.notch, MewNotch, Atoll, DynamicNotch) | A shape around a Mac's camera that opens | Closed; the open ones are GPL 3.0 | Ideas only. GPL code can't go in Propelo |
| [Handy](https://github.com/cjpais/Handy) | Offline dictation, built with Tauri like Propelo | MIT | Read, to choose the parts. No code copied |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 2.0.4 | Runs speech models on an ordinary computer | Apache 2.0 | **Yes, this is the engine** |
| [cpal](https://github.com/RustAudio/cpal) 0.16 | Opens the microphone on a Mac and on Windows | Apache 2.0 | **Yes** |
| Moonshine tiny; Parakeet TDT 0.6B v3; Silero VAD | The models | MIT; CC BY 4.0; MIT | **Yes**, downloaded once when the person asks, named in Settings |

## Feature by feature

| Feature | Seen in | In Propelo |
|---|---|---|
| Hold a key, talk, let go | Both | **Built.** Hold Command (Ctrl on Windows) by itself for half a second. Any other key, and it forgets |
| It does what you said | HeyClicky | **Built.** Anything Propelo knows needs no AI; the rest goes to Ask, with its plan and its questions |
| A microphone in the chat | Wispr Flow | **Built**, in Chat, Ask, the helper, and the long questions of an application |
| Works in a window at the notch | NotchNook, HeyClicky | **Built.** Around the camera, or a small tab without one: listening, working, needs you, done |
| "Um" and "uh" go; "no wait, in Leeds" corrects | Wispr Flow | **Built**, as rules. When a rule isn't sure, every word stays |
| Names spelled your way, learned from corrections | Wispr Flow | **Built.** The employers on your list are known from the start |
| Say a few words, get a longer text | Wispr Flow | **Built**, as shortcuts in Settings |
| New line, new paragraph | Wispr Flow | **Built** |
| No internet, nothing sent | Neither | **Built.** The speech stays on the computer |
| Many languages | Wispr Flow | **Partly.** English, or 25 European languages with the larger model. No Hindi or Telugu yet |
| Typing into any other app | Both | Later. A Mac asks for the Accessibility permission for that, which lets an app control the others |
| "Make this shorter" on selected text, a tone for each app | Wispr Flow | Later, with the AI the person set up |
| Looking at the screen, pointing at things | HeyClicky | Later, only when asked each time. Needs the Screen Recording permission |
| Moving the pointer and typing for you | HeyClicky | Only in Propelo's own Chrome window, on an employer's form, after a yes |
| Speaking back | HeyClicky | Later, if people want it |
| Music, files and widgets in the notch | NotchNook | No. Propelo is only for the job hunt |

## Rules

- The microphone is open only between a press and a release, for at most five minutes. The bars move while it is open.
- The sound is kept in memory, never in a file, and dropped once it is words. The page never gets it.
- **A yes is pressed, never said.** Speech can be misheard, so it can't approve anything or send an application.
- Words land in the box. Only a held key acts at once, because letting go is the act.
- Each model is checked against a fingerprint in the code before it is used. Anything else is thrown away.
- The notch names a job and a step. It never shows an answer or anything private.

## What was measured, on the build computer (2 cores, Linux), 27 December 2026

Twelve clips of a made-up British and American voice, 55 seconds in all, about jobs.

| Model | Download | Time for a 3 to 7 second sentence | What it got wrong |
|---|---|---|---|
| Quick | 108 MB | 0.2 to 0.4 s, after 1 s to load | "Nanonets" once as "nanonez", "My" twice as "I" or "Why", "Draft" once as "Graf" |
| Best | 488 MB | 0.5 to 0.8 s, after 3 to 4 s to load | "no wait" once as "No weight", so that correction was missed |

Not tried yet: a real person, an Indian accent, a noisy room, and a real microphone. Those need people.
