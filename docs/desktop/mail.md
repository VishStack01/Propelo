# Sending email from inside Propelo

**Status, 27 December 2026: built, and tried only against a stand-in for Google and Microsoft.** Nobody can connect an
account until Propelo is registered with them, which only the owner can do. The steps are below.

## How it works

1. The person presses Connect Gmail or Connect Outlook. Their own browser opens the provider's own sign-in page.
2. They allow Propelo to send. The provider sends their browser back to an address on this computer that Propelo opened for
   this one attempt, and Propelo exchanges the answer for a key. The key is kept in the system's credential store.
3. They write in Mail and press Send. The words, the address, the sender and the attachment are sealed together. If anything
   differs from what was on the screen, nothing goes.
4. The email goes from this computer straight to Google or Microsoft. It appears in the person's own Sent folder.

| Rule | Why |
|---|---|
| Permission to send only (`gmail.send`, or `Mail.Send`) | Propelo can't read mail, so it can't leak it |
| One person for each email, 25 in a day | This is for letters, not mailings. More hurts the person's own address |
| Addresses come from the person or from the posting itself | None is guessed or looked up |
| "Sent" means Google or Microsoft took it | Neither says whether it arrived or was read |
| A break in the connection is a question, never a second try | A hiring manager should never get the same email twice |

## What it can't do yet

- Read replies. That needs a stricter permission from Google.
- Wait for the other person's morning, or send by itself.
- Be used by the agent on the Ask screen. A model has no tool that writes or sends an email.

## Registering Propelo (owner)

Try it first as yourself: put the ID in Settings, Your email, Use your own registration.

**Google**

1. In [Google Cloud](https://console.cloud.google.com/), make a project and turn on the Gmail API.
2. Set up the consent screen: external, with the scope `https://www.googleapis.com/auth/gmail.send`.
3. Add yourself as a test user. While the app is in testing, a sign-in lasts seven days.
4. Make an OAuth client of the type **Desktop app**. Copy its ID and its secret. Google gives desktop apps a secret but
   doesn't treat it as one that can be kept.
5. Before strangers use it, ask Google to verify the app. `gmail.send` is a *sensitive* scope, so this is needed; until then
   at most 100 people can connect and they see a warning. ([scopes](https://developers.google.com/workspace/gmail/api/auth/scopes),
   [testing and limits](https://support.google.com/cloud/answer/15549945))

**Microsoft**

1. In [Microsoft Entra](https://entra.microsoft.com/), register an app for accounts in any organisation and personal accounts.
2. Add the platform *Mobile and desktop applications* with the redirect address `http://localhost`, and allow public client
   flows. ([setup](https://learn.microsoft.com/en-us/entra/identity-platform/scenario-desktop-app-configuration))
3. Add the delegated permission `Mail.Send`. There is no secret. Copy the application ID.

**In a build:** set `PROPELO_GOOGLE_CLIENT_ID`, `PROPELO_GOOGLE_CLIENT_SECRET` and `PROPELO_MICROSOFT_CLIENT_ID` where
`desktop/build_runtime.py` runs. They are not in this repository.

## Still to be proved, with real accounts

- One real email from Gmail and one from Outlook, to yourself, with and without the resume.
- Signing in again after the permission was withdrawn at Google and at Microsoft.
- A work account whose administrator doesn't allow it.
- The credential store of an installed Mac and Windows app holding the key after a restart. Windows limits one entry to 2,560
  bytes, so a long key is kept in pieces there; that was tried only with a stand-in for the store.
