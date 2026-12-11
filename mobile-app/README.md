# FoodSave Kuwait — Flutter mobile app (Android & iOS)

Native client for the FoodSave Kuwait API: OTP sign-in (+965), home feed, Google Maps explore, listing
detail with allergens/safety, cart + KNET checkout (mock in demo), QR/PIN pickup, orders, favorites,
rewards & impact, notifications, the FoodSave AI assistant, English/Arabic with full RTL, light/dark themes.

> **Build status:** this source was written in an environment without the Flutter SDK, so it has **not been
> compiled yet**. Run `flutter analyze` first and fix anything it reports before building release artifacts.

## 1. Generate native platform folders (one time)
```bash
cd mobile-app
bash tool/prepare_platforms.sh YOUR_GOOGLE_MAPS_ANDROID_KEY   # key optional; map stays blank without it
```
The script runs `flutter create`, adds Android permissions (internet, location, biometrics), the Maps key,
switches `MainActivity` to `FlutterFragmentActivity` (required by `local_auth`) and adds iOS permission strings.
Manual reference: `platform-config/`. For HTTP (non-HTTPS) local testing on Android, add
`android:usesCleartextTraffic="true"` to the `<application>` tag.

Optional fonts: download Inter and Tajawal (SIL OFL), add them under `assets/fonts/` and declare them in
`pubspec.yaml` (`fonts:` section). Without them the system font is used.

## 2. Run against the local backend
```bash
# Android emulator (host machine is 10.0.2.2)
flutter run --dart-define=API_BASE=http://10.0.2.2:8000
# iOS simulator
flutter run --dart-define=API_BASE=http://localhost:8000
# Physical device on the same Wi-Fi
flutter run --dart-define=API_BASE=http://192.168.x.x:8000
```
Demo sign-in: any Kuwait number, e.g. `55123456`. The development OTP is shown on screen (local only).

## 3. Test
```bash
flutter analyze
flutter test
```

## 4. Release builds
```bash
flutter build apk --release --dart-define=API_BASE=https://api.your-domain.kw
flutter build appbundle --release --dart-define=API_BASE=https://api.your-domain.kw   # Google Play (AAB)
flutter build ipa --release --dart-define=API_BASE=https://api.your-domain.kw         # needs macOS + Xcode + Apple signing
```
Configure Android signing (`key.properties`) per https://docs.flutter.dev/deployment/android before publishing.

## Production integrations still to add
- Firebase Cloud Messaging (`firebase_messaging`) — register the FCM token via `POST /api/v1/devices`.
- Real payment gateway hosted page (open the provider URL from `/checkout`'s `payment.redirect_url` in a WebView).
- Google / Apple Sign-In (backend `POST /api/v1/auth/social` must be configured first).
