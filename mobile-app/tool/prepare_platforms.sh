#!/usr/bin/env bash
# Generates android/ and ios/ folders and applies FoodSave-specific platform settings.
# Usage (from mobile-app/):  bash tool/prepare_platforms.sh [MAPS_API_KEY]
set -euo pipefail
KEY="${1:-${MAPS_API_KEY:-}}"
flutter create --platforms=android,ios --org kw.foodsave --project-name foodsave_kuwait .
M=android/app/src/main/AndroidManifest.xml
grep -q "android.permission.INTERNET" "$M" || sed -i.bak 's#<application#<uses-permission android:name="android.permission.INTERNET"/>\n    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION"/>\n    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION"/>\n    <uses-permission android:name="android.permission.USE_BIOMETRIC"/>\n    <application#' "$M"
sed -i.bak 's#android:label="foodsave_kuwait"#android:label="FoodSave Kuwait"#' "$M"
if [ -n "$KEY" ]; then
  grep -q "com.google.android.geo.API_KEY" "$M" || sed -i.bak "s#</application>#    <meta-data android:name=\"com.google.android.geo.API_KEY\" android:value=\"$KEY\"/>\n    </application>#" "$M"
fi
# Demo builds talking to http:// backends need cleartext allowed (never for production builds)
if [ "${ALLOW_CLEARTEXT:-false}" = "true" ]; then
  grep -q usesCleartextTraffic "$M" || sed -i.bak 's#<application#<application android:usesCleartextTraffic="true"#' "$M"
fi
# local_auth (biometrics) needs FlutterFragmentActivity
ACT=$(find android/app/src/main -name 'MainActivity.kt' | head -1)
if [ -n "$ACT" ]; then
  sed -i.bak 's/import io.flutter.embedding.android.FlutterActivity/import io.flutter.embedding.android.FlutterFragmentActivity/; s/: FlutterActivity()/: FlutterFragmentActivity()/' "$ACT"
fi
# iOS permission strings
P=ios/Runner/Info.plist
if ! grep -q NSLocationWhenInUseUsageDescription "$P"; then
  sed -i.bak 's#<dict>#<dict>\n\t<key>NSLocationWhenInUseUsageDescription</key>\n\t<string>FoodSave Kuwait uses your location to show surplus food near you.</string>\n\t<key>NSFaceIDUsageDescription</key>\n\t<string>Unlock FoodSave Kuwait with Face ID.</string>#' "$P"
fi
find android ios -name '*.bak' -delete
flutter pub get
echo "Platforms ready. Next: flutter run --dart-define=API_BASE=http://10.0.2.2:8000"
