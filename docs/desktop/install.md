# Installing Propelo Desktop

You don't need a terminal, Python or anything else.

**Today's builds are test builds.** They are not signed yet, so macOS and Windows will warn you before opening
them. Signed builds need the project's Apple and Windows certificates, which are not set up. Don't pass a test
build to anyone else as a finished product.

## macOS (11 or later)

1. Download the `.dmg` for your Mac: "aarch64" for Apple Silicon (M1 and later), "x64" for Intel.
2. Open it and drag Propelo into Applications.
3. Open Propelo from Applications. With a test build, macOS says it can't check the app: open
   **System Settings → Privacy & Security**, scroll down, and choose **Open Anyway**.

## Windows (10 or 11)

1. Download `Propelo_…_x64-setup.exe` and run it. It installs for your user only and needs no administrator.
2. With a test build, Windows SmartScreen may say "Windows protected your PC": choose **More info → Run anyway**.
3. Propelo appears in the Start menu. If your PC has no WebView2 (most have), the installer downloads it.

## First run

1. Propelo says "Connect an AI provider to start". Press **Set up a provider**.
2. Paste an API key for Anthropic, OpenAI, Google Gemini or OpenRouter, or use Ollama if it runs on this
   computer. Press **Save and check**. Checking a key uses no tokens.
3. Press **Back to chat** and ask something.

Press **Ctrl+Shift+Space** (Windows) or **Command+Shift+Space** (Mac) anywhere for a quick question. Closing the
main window quits Propelo completely.

## Removing it

- **macOS:** quit Propelo, then drag it from Applications to the Bin. Your chats are in
  `~/Library/Application Support/org.propelo.desktop`; delete that folder too if you want them gone. Saved keys
  are in Keychain Access under "Propelo Desktop".
- **Windows:** **Settings → Apps → Installed apps → Propelo → Uninstall**. Your chats are in
  `%APPDATA%\org.propelo.desktop`; saved keys are in Credential Manager under "Propelo Desktop".
- Or, before removing it: **Settings → Privacy and your data → Delete all chats and saved keys**.

Propelo leaves nothing running after it closes.
