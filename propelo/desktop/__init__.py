"""Propelo Desktop's local runtime: the part of the desktop app that talks to AI providers and keeps your chats.

It runs on the user's own computer as a child of the desktop shell, listens on 127.0.0.1 only, and answers only
requests that carry the token the shell made for this launch. API keys live in the operating system's credential
store (macOS Keychain, Windows Credential Manager), never in a file and never in the window that shows the chat.
See docs/desktop/.
"""

VERSION = "0.1.0"
