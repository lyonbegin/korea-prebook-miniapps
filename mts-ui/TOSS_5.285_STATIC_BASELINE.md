# Toss 5.285.0 user-supplied APKM — static UI baseline

Source file:
- viva.republica.toss_5.285.0-50528500_2arch_7dpi_809cc8cba2488dbcdc2169cf48ab4a37_apkmirror.com (1).apkm
- APKM SHA-256: 3757c1f52bf5ef47febd98266b81dd016174085278f5cd0db31cfa7526c70a95
- Package: viva.republica.toss
- Version: 5.285.0 / versionCode 50528500
- Extracted base.apk size: 188,975,467 bytes
- Extracted base.apk SHA-256: 0c7b153518eb00bc0a931dbeb081a14c924c97e1804639bd81d2f68cd881d87d
- Base archive entries: 7,380
- DEX files: 30
- ARM64 shared libraries: 55; ARMv7 shared libraries: 55

## XML classification performed directly against the user-uploaded base.apk

Total XML archive entries: 5,340.

| Path group | XML entries | UI interpretation |
|---|---:|---|
| res/layout | 0 | No conventional Android layout XML |
| res/menu | 0 | No conventional menu XML |
| res/navigation | 0 | No Android Navigation resource XML |
| res/raw | 5,322 | Raw data/resource XML; not screen layouts |
| assets/template | 13 | Dynamic/template XML; inspect separately, not automatically screens |
| res/xml | 1 | XML configuration resource; not a screen by itself |
| other assets | 2 | Asset XML; classify by contents before assigning UI role |
| AndroidManifest.xml | 1 | Component declarations, not a screen |
| other path | 1 | Non-layout XML |
 
The 5,340 total XML count must not be reported as 5,340 screens. In this exact 5.285.0 source, the 5,322 res/raw XML entries are not conventional screen layout files. The 13 assets/template XML files include advertising/video/custom-WebView templates and are not automatically Toss securities screens.

## Hybrid and native UI indicators

The base APK contains:
- assets/kr/core/shared.hbc (Hermes bytecode)
- assets/kr/core/shopping.hbc (Hermes bytecode)
- React Native/Hermes and native Android/Compose/WebView indicators from the prior DEX/ELF report.
- Toss securities ViewModels and Activity hosts listed in screen-catalog.csv.

Consequently, the Toss baseline must be reconstructed from several evidence sources:
1. Runtime screenshot of each actual securities screen/state.
2. UIAutomator/accessibility hierarchy and ActivityManager route/transition logs.
3. Compose/React Native/Hermes and WebView surface evidence, where accessible without bypassing authentication.
4. Manifest and DEX candidate mapping.
5. XML/resource inventory for supporting native resources, not as a proxy for screen count.

## Confirmed static candidates, not confirmed visible screens

Prior static analysis identified:
- Main tab keys: toss_sec_main_tab_home, toss_sec_main_tab_discovery, toss_sec_main_tab_watchlist.
- Classes: TossSecMainViewModel, TossSecHomeViewModel, SecuritiesDiscoveryViewModel, WatchlistPagerViewModel, EarningCallDetailViewModel, SecuritiesIntelligenceResponse, TossSecuritiesWebView.
- Manifest Activity names: AssetInvestmentHomeActivity, HomeDstInvestmentPortfolioActivity, TossSecBaseActivity, TossSecuritiesWtsBridgeActivity.
- Route-like strings: /stocks/[stockCode], /stocks/, /trading.
- UI text candidates: AI analysis labels and simplified-home description.
- Data/model candidates: AiRankingBannerSection, EtfUserSettings, OptionUserSettings.

These are static evidence only. The user-visible route, actual menu position, state transitions, and full screen inventory require runtime capture. The screen-catalog rows are intentionally marked STATIC_CANDIDATE until that work is complete.

## Runtime blocker carried forward

The prior Android 14 x86_64 emulator attempt installed the original split package and started SplashActivity, but the process crashed with SIGSEGV after approximately four seconds. This does not prove the app is blocked by security checks. The next valid comparison is a native ARM64 runtime, without bypassing authentication or app protections. See runtime-capture.csv.
