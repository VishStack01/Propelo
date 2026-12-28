# When something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| "Propelo's local service didn't start" | The runtime inside the app stopped before it was ready, or didn't come up within 2 minutes | Close Propelo and open it again. Antivirus software sometimes holds a new program back the first time; allow `propelo-runtime` if asked |
| "Sign in to use Propelo's AI" | Ask, Chat and help with answers use Propelo's AI, which comes with your account | Settings, Account, Sign in. There is no key to type |
| "You've used the AI that comes free" or "You've used this month's AI" | Your plan's AI is used up | A pass gives more every month, and a month's AI comes back on the 1st. Finding jobs and filling in forms go on working |
| "Propelo's AI is resting until next month" | Propelo reached the most it spends on AI in a month, for everyone together | Nothing you did is lost. It comes back on the 1st |
| "Rate limited or out of credit" | The provider is limiting you or the account has no credit | Wait, or add credit with the provider. Propelo will not switch to another model for you |
| "Couldn't reach the provider" | No internet, or the address in Settings is wrong | Check the connection. For Ollama, check it is running and a model is pulled |
| "You've reached the monthly limit you set" | Your own limit in Settings | Raise it or set it to 0 |
| A reply marked Stopped that you didn't stop | The app closed while it was being written | Ask again |
| The shortcut does nothing | Another app owns it; Settings → About says so | Use the tray icon's "Quick question" |
| macOS or Windows warns when opening the app | It is an unsigned test build | See [install.md](install.md) |
| Keys are gone after a restart | The computer has no credential store Propelo can use (Settings says so) | Paste the key again each time, for now |

Your chats are in one file (see [install.md](install.md), "Removing it"). Copy that file to back them up; put it
back to restore them. Reinstalling the app does not delete it.
