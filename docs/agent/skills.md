# Instructions and skills

Built in Stage 4, 27 December 2026. The code is `propelo/desktop/skills.py` and `propelo/desktop/agent.py`.

## Whose words count

| Order | Whose words | Held by |
|---|---|---|
| 1 | Propelo's rules | Code, for everything that can do harm: the gate, the plan, what a skill named, private questions, the letters of an answer. The rest is told to the model |
| 2 | What you ask now, and your answers | The model |
| 3 | What you always want (Settings, How I work for you) | The model. Code keeps it from replacing a yes |
| 4 | A skill | The model for how to work. Code for what it may use |
| Never | Postings, pages, the results of tools | Marked as written by strangers. Code takes out anything that imitates the marks |

"The model" means it is told, and that a real model has to be tried to know how well it listens. That is what the
[second set of instructions](evals.md) is for. "Code" means it holds even if the model does the opposite.

## What a skill is

A folder with a `SKILL.md`, in the open format at [agentskills.io](https://agentskills.io/specification). Propelo reads
a file, or a `.skill` or `.zip` that holds one folder.

| Part | In Propelo |
|---|---|
| `name`, `description` | As the format says. The model sees these first and reads the rest only when it uses the skill |
| `allowed-tools` | The format calls these approved beforehand. **Here they approve nothing.** They are the most the skill can use, and what needs your yes still asks. Left out, it can only look at things |
| `metadata: propelo-uses` | Other skills it brings in. They have to be here, and you see what all of them together can use |
| `license`, `compatibility`, `metadata: author` | Shown to you. Nobody checks that they are true |
| `scripts/` or any program | Not accepted. Nothing in a skill is ever run |
| Settings of other apps (`hooks`, `model`) | Ignored, and you are told |

## From a file to being used

1. **Checked.** Broken, clashing and unsafe ones are turned down with the reason. Hidden characters, unreadable code,
   paths that climb out, programs, unknown tools and the name of one of Propelo's own are all reasons.
2. **Kept, and off.** The words are copied into Propelo's own file. Changing the file you chose changes nothing.
3. **Read by you.** All of its words, everything it may use, and sentences that look odd. The button works only for
   exactly the words on the screen.
4. **Used.** Once an added skill has been read, only what it named can be used, together with what was planned before it
   was read. It can bring in only skills it named or you named. At most four for one request.
5. **Shown.** The Ask screen says which skill was followed. A question that needs your yes says that an added skill was
   being followed when it came up.

## Propelo's own

`weekly-review`, `interview-practice`, `offer-walkthrough`, `sponsor-first` and `follow-up-note`, in
`propelo/data/skills`. They use only tools that look. Each can be turned off.

## Why it is this strict

A study of 98,380 public skills [confirmed 157 that mean harm](https://arxiv.org/abs/2602.06547), and another found a
weakness in [26.1% of the skills it looked at](https://arxiv.org/abs/2601.10338). Both were read on 27 December 2026.
So the words that look odd are a help to you and never the protection: a skill that says nothing odd gets no more than
one that does.

## What this can't do

- A skill can still make an answer worse, or wrong. It can't make it do something you didn't allow.
- An added skill's words, and what you always want, go to your AI provider with what you ask.
- An answer in the wrong letters (Russian for English) is caught by code, and so are nine languages that share letters,
  when there is enough text to be sure. Others with Latin letters aren't.
- There is no shop for skills, no updates, and no signature that says who made one.
