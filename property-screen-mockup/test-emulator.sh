#!/usr/bin/env bash
set -euo pipefail
cd property-screen-mockup
adb install -r evidence/Property_All_Screens_FPO.apk
adb install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell am instrument -w -r kr.property.mockup.test/kr.property.mockup.RouteRunner | tee evidence/emulator-tests.log
grep -E 'MOCKUP_SUMMARY\|1523\|1522\|[0-9]+\|19\|PASS' evidence/emulator-tests.log
for f in $(adb shell run-as kr.property.mockup ls files | tr -d '\r' | grep '^screen-.*\.png$'); do adb exec-out run-as kr.property.mockup cat "files/$f" > "evidence/$f"; done
test "$(find evidence -name 'screen-*.png' | wc -l)" -eq 19
