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

1. Say what job you want, where you live and where you want to work. Add your resume if you like. Press
   **Find my jobs**. The first search downloads today's jobs, about 60 MB.
2. **Approve** or **Skip** each one. Approved jobs move to **Applications**.
3. On a Mac, press **Start the application**. Propelo asks what it doesn't know, fills in the employer's form in a
   separate Chrome window and shows you every answer. **Send it** sends it once. On Windows, open the employer's page
   from there, fill it in yourself, and tell Propelo when you have applied.
4. Open **Team** to ask a helper for something: check your visa, your resume, an offer, or who to ask at a company.
5. **Ask**, **Chat** and help with answers use Propelo's AI. It comes with your account: sign in under Settings, Account. There is no key to type.
6. To talk, download a speech model in Settings, then hold Command (Ctrl on Windows) by itself.

Press **Ctrl+Shift+Space** (Windows) or **Command+Shift+Space** (Mac) anywhere for a quick question. Closing the
main window then keeps Propelo ready by the clock (menu bar on a Mac, notification area on Windows). Choose Quit
Propelo there to stop it.

**Tap Command by itself** (Ctrl on Windows) and Propelo appears beside your pointer, in any app. Say what you need or
press what it offers. Shortcuts such as Command with C are not affected. Turn it off in Settings, under Waking Propelo;
closing the window then quits Propelo completely.

## Removing it

- **macOS:** quit Propelo, then drag it from Applications to the Bin. Your data is in
  `~/Library/Application Support/org.propelo.desktop`; delete that folder too if you want them gone. Saved keys
  are in Keychain Access under "Propelo Desktop".
- **Windows:** **Settings → Apps → Installed apps → Propelo → Uninstall**. Your data is in
  `%APPDATA%\org.propelo.desktop`; saved keys are in Credential Manager under "Propelo Desktop".
- Or, before removing it: **Settings → Privacy and your data → Delete everything**.

Propelo leaves nothing running after it closes.
