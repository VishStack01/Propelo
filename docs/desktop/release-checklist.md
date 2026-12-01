# Before a desktop version goes to users

Nothing is ticked on behalf of a system it wasn't run on.

- [ ] `python -m pytest tests/test_desktop_runtime.py tests/test_desktop_ui.py tests/test_desktop_docs.py` passes.
- [ ] The `desktop` workflow is green for macOS Apple Silicon, macOS Intel and Windows, and each build's
      measurements are inside the budgets in [requirements.md](requirements.md).
- [ ] [compatibility.md](compatibility.md) has this version's numbers and links to the workflow run.
- [ ] macOS builds are signed with the Developer ID certificate and notarized; `spctl -a -vv Propelo.app` accepts them.
- [ ] Every program file in the app's `runtime/` folder is signed with the same certificate (set `PROPELO_CODESIGN_IDENTITY` when running `desktop/build_runtime.py`). Not yet exercised: no certificate exists.
- [ ] The Windows installer is signed; SmartScreen shows the publisher.
- [ ] A person installed it from the DMG and from the setup program on a clean account, set up a provider with a
      real key, chatted, stopped a reply, quit, reopened and found the chat.
- [ ] A person uninstalled it on both systems and found no Propelo process running.
- [ ] Upgrading from the previous version keeps chats and keys.
- [ ] The version in `desktop/src-tauri/tauri.conf.json`, `Cargo.toml` and `propelo/desktop/__init__.py` is the same.
- [ ] Release notes say what changed, what is still not built, and list the SHA-256 of each installer.
- [ ] The release is tagged `desktop-vX.Y.Z` (the app's update check looks for that prefix).
- [ ] The existing website and cloud app's tests still pass; nothing in `propelo/cloud` changed for this release.
