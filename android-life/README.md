# HITEL AI Life Android MVP

Build in CI with JDK 17, Android SDK 35, Android Gradle Plugin 8.7.3 and Gradle 8.9.

Debug APK output: `android-life/app/build/outputs/apk/debug/app-debug.apk`.

The APK loads the existing HITEL portal as local WebView assets using AndroidX WebViewAssetLoader. It provides a launcher grid for allowlisted external apps and a local JSON/JSONL file picker.

Scope of this first installable shell:
- The app UI is bundled locally; it does not require a hosted web page.
- Place records appear after importing an authorized normalized JSON/JSONL export.
- Search filters imported records only; live Naver search is not connected.
- Reservation forms create local drafts only; no booking, payment or order is submitted.
- External app launch depends on each target app being installed and its package identifier remaining valid.
- PocketClaw/K-Skill automation and voice recognition are not connected in this first APK.
