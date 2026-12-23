#!/bin/bash
# Runs inside a started emulator: the app as shipped, then the same app pointed at a server on this machine.
adb install -r shipped.apk; adb logcat -c
python mobile/audit/phone.py shipped --out phone-android-shipped.json
adb uninstall org.propelo.app; adb install -r local.apk; adb logcat -c
python mobile/audit/phone.py local --server main --out phone-android-local.json
true
