#!/usr/bin/env bash
set +e
mkdir -p artifacts
adb wait-for-device

BOOT_OK=0
for i in $(seq 1 90); do
  BOOT_STATE="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')"
  if [ "$BOOT_STATE" = "1" ]; then
    BOOT_OK=1
    break
  fi
  sleep 2
done

echo "BOOT_OK=$BOOT_OK" > artifacts/emulator-boot-status.txt
adb shell getprop ro.build.version.release > artifacts/android-version.txt 2>&1
adb shell getprop ro.build.version.sdk >> artifacts/android-version.txt 2>&1
adb shell df -h /sdcard > artifacts/emulator-storage.txt 2>&1
adb shell ls -ld /sdcard /sdcard/Android /sdcard/Android/media > artifacts/emulator-storage-paths.txt 2>&1
adb shell mkdir -p /sdcard/Android/media/com.hitel.life/additional_test_output
STORAGE_RC=$?
echo "STORAGE_MKDIR_RC=$STORAGE_RC" >> artifacts/emulator-storage-paths.txt
adb shell ls -ld /sdcard/Android/media/com.hitel.life/additional_test_output >> artifacts/emulator-storage-paths.txt 2>&1

if [ "$BOOT_OK" != "1" ]; then
  adb logcat -d -v threadtime > artifacts/android-emulator-logcat.txt 2>&1
  adb shell dumpsys activity activities > artifacts/android-emulator-activities.txt 2>&1
  exit 90
fi

gradle -p android-life :app:connectedDebugAndroidTest --stacktrace 2>&1 | tee artifacts/android-emulator-tests.log
TEST_EXIT=${PIPESTATUS[0]}
echo "INSTRUMENTATION_EXIT=$TEST_EXIT" > artifacts/instrumentation-exit.txt

# UTP uninstalls test APKs after execution. Reinstall the app so the final
# screenshot always shows the actual XOS home, even when tests fail.
adb install -r android-life/app/build/outputs/apk/debug/app-debug.apk > artifacts/reinstall-after-test.txt 2>&1
INSTALL_EXIT=$?
echo "REINSTALL_EXIT=$INSTALL_EXIT" >> artifacts/instrumentation-exit.txt
if [ "$INSTALL_EXIT" -eq 0 ]; then
  adb shell monkey -p com.hitel.life 1 > artifacts/launch-after-test.txt 2>&1
  sleep 5
fi

adb logcat -d -v threadtime > artifacts/android-emulator-logcat.txt 2>&1
adb shell dumpsys activity activities > artifacts/android-emulator-activities.txt 2>&1
adb shell dumpsys package com.hitel.life > artifacts/hitel-package-state.txt 2>&1
adb shell pidof com.hitel.life > artifacts/hitel-process-id.txt 2>&1
adb exec-out screencap -p > artifacts/hitel-home-after-tests.png 2> artifacts/screencap-error.txt
exit "$TEST_EXIT"
