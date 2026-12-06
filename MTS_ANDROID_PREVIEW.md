# MTS Investment Hub — installable preview

This is the first installable Android preview for the approved seven-app scope:
Toss, TradingView, Tickeron, ZuluTrade, Investing.com, Simply Wall St, and The Rich.
moomoo and eToro are excluded.

## Build

GitHub Actions workflow: `.github/workflows/mts-android-apk.yml`

On a successful run, download the artifact named `MTS-Investment-Hub-Preview-APK`.
It contains `MTS-Investment-Hub-preview.apk` and `SHA256SUMS.txt`.

## Included in this preview

- Native Android shell with Home, Watchlist, Strategies, and Portfolio tabs.
- Local search over a small sample Korean-stock watchlist.
- Strategy selection stored in memory for the current app session.
- Simulated buy/sell confirmation that only increments a local counter.
- The shared Java `MtsHub` dispatches 15 feature routes to seven in-app preview adapters.
- Minimum Android version: Android 8.0 (API 26).

## Explicitly not included

- No broker or securities-account login.
- No live market-data connection; prices and returns are illustrative sample values.
- No actual order transmission, deposits, withdrawals, or payments.
- No production adapters extracted from the seven source apps.
- No AI agent or copy-trading execution yet.
- No guarantee that source-app UI components can be redistributed; component reuse requires license and runtime verification.

This build is a navigable UI/architecture preview for device installation and feedback, not a production trading application.
