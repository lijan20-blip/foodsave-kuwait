#!/usr/bin/env bash
# Installs the release APK on a running emulator, walks through the main screens, and fails on any crash.
# Usage: bash tool/android_smoke.sh path/to/app.apk
set -uo pipefail
APK="$1"; PKG=kw.foodsave.foodsave_kuwait
adb wait-for-device
adb install -r "$APK"
adb logcat -c
alive() { adb shell pidof "$PKG" >/dev/null 2>&1; }
tap_text() {  # tap the first on-screen element whose text/content-desc contains $1
  adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1; adb pull /sdcard/ui.xml /tmp/ui.xml >/dev/null 2>&1
  local b; b=$(python3 - "$1" <<'PY'
import re,sys
x=open('/tmp/ui.xml',encoding='utf-8').read(); t=sys.argv[1]
for m in re.finditer(r'<node [^>]*>', x):
    n=m.group(0)
    if t in (re.search(r'text="([^"]*)"',n) or [0,''])[1] or t in (re.search(r'content-desc="([^"]*)"',n) or [0,''])[1]:
        a=list(map(int,re.findall(r'\d+',re.search(r'bounds="([^"]*)"',n).group(1))))
        print((a[0]+a[2])//2,(a[1]+a[3])//2); break
PY
)
  if [ -n "$b" ]; then echo "tap '$1' at $b"; adb shell input tap $b; else echo "not found: $1"; fi
}
step() { sleep "${2:-4}"; if ! alive; then echo "::error::App crashed after: $1"; FAIL=1; fi; }
FAIL=0
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 >/dev/null; step "launch" 12
adb exec-out screencap -p > /tmp/smoke-1-launch.png
tap_text "Skip"; step "skip onboarding" 6
adb exec-out screencap -p > /tmp/smoke-2-home.png
for t in Explore Orders Favorites Profile Home; do tap_text "$t"; step "open $t tab" 5; done
adb exec-out screencap -p > /tmp/smoke-3-home-again.png
# cold restart (onboarding skipped this time) — the original crash scenario
adb shell am force-stop "$PKG"; adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 >/dev/null; step "relaunch" 10
tap_text "Explore"; step "Explore after relaunch" 6
adb exec-out screencap -p > /tmp/smoke-4-explore.png
# random UI exercise
adb shell monkey -p "$PKG" --pct-syskeys 0 --throttle 250 -s 42 300 >/dev/null 2>&1; step "300 random UI events" 3
echo "----- crash scan -----"
adb logcat -d -b crash > /tmp/crash.txt; adb logcat -d > /tmp/logcat.txt
grep -E "FATAL EXCEPTION|Process: $PKG|Exception|Caused by" /tmp/crash.txt | head -40
if [ -s /tmp/crash.txt ] && grep -q "$PKG" /tmp/crash.txt; then echo "::error::Crash recorded in logcat"; FAIL=1; fi
grep -E "flutter|FoodSave" /tmp/logcat.txt | grep -iE "error|exception" | head -20
[ "$FAIL" = 0 ] && echo "SMOKE TEST PASSED: app stayed open through launch, all tabs, relaunch and 300 random events."
exit $FAIL
