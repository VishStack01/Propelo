# When something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| "Propelo's local service didn't start" | The runtime inside the app stopped before it was ready, or didn't come up within 2 minutes | Close Propelo and open it again. Antivirus software sometimes holds a new program back the first time; allow `propelo-runtime` if asked |
| "Check your API key" | The provider refused the key | Paste it again without spaces. Check on the provider's site that the key is active |
| "Rate limited or out of credit" | The provider is limiting you or the account has no credit | Wait, or add credit with the provider. Propelo will not switch to another model for you |
| "Couldn't reach the provider" | No internet, or the address in Settings is wrong | Check the connection. For Ollama, check it is running and a model is pulled |
| "You've reached the monthly limit you set" | Your own limit in Settings | Raise it or set it to 0 |
| A reply marked Stopped that you didn't stop | The app closed while it was being written | Ask again |
| The shortcut does nothing | Another app owns it; Settings → About says so | Use the tray icon's "Quick question" |
| macOS or Windows warns when opening the app | It is an unsigned test build | See [install.md](install.md) |
| Keys are gone after a restart | The computer has no credential store Propelo can use (Settings says so) | Paste the key again each time, for now |

Your chats are in one file (see [install.md](install.md), "Removing it"). Copy that file to back them up; put it
back to restore them. Reinstalling the app does not delete it.
