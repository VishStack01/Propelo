#!/bin/bash
# Builds the iPhone app for the simulator, opens it as shipped, then pointed at a server on this machine. Pictures and the server's log are the evidence.
set -x; mkdir -p shots; cd main/mobile; npm ci >/dev/null; npx cap sync ios | tail -3
build(){ (cd ios/App && xcodebuild -project App.xcodeproj -scheme App -sdk iphonesimulator -configuration Debug -derivedDataPath /tmp/dd CODE_SIGNING_ALLOWED=NO build 2>&1 | tail -4); }
time build; APP=$(find /tmp/dd/Build/Products -name App.app | head -1); echo "PASS-OR-FAIL IOS-01 build: ${APP:-FAILED}"; [ -z "$APP" ] && exit 0
ID=$(xcrun simctl list devices available | grep -m1 -oE "iPhone 1[5-9][^(]*\([0-9A-F-]{36}" | grep -oE "[0-9A-F-]{36}"); xcrun simctl list devices available | grep "$ID"; xcrun simctl boot "$ID"; xcrun simctl bootstatus "$ID" -b | tail -1
xcrun simctl install "$ID" "$APP"; xcrun simctl launch "$ID" org.propelo.app; echo "IOS-02 launch exit $?"; sleep 20; xcrun simctl io "$ID" screenshot ../../shots/ios-1-shipped.png
xcrun simctl spawn "$ID" launchctl list | grep -c propelo | sed 's/^/IOS-03 still running: /'
cd ..; export APP_ENV=development PUBLIC_URL=http://localhost:8010 DATABASE_URL=sqlite:////tmp/t.db SMTP_URL=console:// PYTHONUNBUFFERED=1
(python -m propelo cloud serve --host 127.0.0.1 --port 8010 > /tmp/server.log 2>&1 &); sleep 12; curl -s -o /dev/null -w "server %{http_code}\n" localhost:8010/healthz
cd mobile; python - <<'P'
import json; f="capacitor.config.json"; c=json.load(open(f)); c["server"].update(url="http://localhost:8010", cleartext=True); json.dump(c, open(f,"w"))
P
/usr/libexec/PlistBuddy -c "Add :NSAppTransportSecurity dict" -c "Add :NSAppTransportSecurity:NSAllowsArbitraryLoads bool true" ios/App/App/Info.plist
npx cap sync ios | tail -1; build; xcrun simctl terminate "$ID" org.propelo.app; xcrun simctl install "$ID" "$APP"; xcrun simctl launch "$ID" org.propelo.app; sleep 20; xcrun simctl io "$ID" screenshot ../../shots/ios-2-local-server.png
echo "IOS-04 what the phone app asked the server for:"; grep -E '"(GET|POST) ' /tmp/server.log | grep -v healthz | head -12
xcrun simctl ui "$ID" appearance dark; xcrun simctl ui "$ID" content_size extra-extra-large; sleep 4; xcrun simctl io "$ID" screenshot ../../shots/ios-3-dark-large-text.png
xcrun simctl terminate "$ID" org.propelo.app; xcrun simctl launch "$ID" org.propelo.app; sleep 8; xcrun simctl io "$ID" screenshot ../../shots/ios-4-reopened.png
find ~/Library/Logs/DiagnosticReports -name "App*" | sed 's/^/IOS-05 crash report: /'; echo "IOS-05 crash reports: $(find ~/Library/Logs/DiagnosticReports -name 'App*' | wc -l)"
