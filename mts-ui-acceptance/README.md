# MTS UI-first implementation and acceptance baseline

기준일: 2026-12-06 KST. Active scope: exactly seven apps. moomoo and eToro are excluded.

## Delivery rule

The earlier `MTS-Investment-Hub-preview.apk` is superseded and is not an accepted build. Do not ask the user to install it. No new APK is an acceptance candidate until the Toss MTS screen baseline, source UI inventories, screen-to-resource mappings, and per-feature emulator tests are linked to the same build SHA.

## Active source applications

1. Toss — `viva.republica.toss`, 5.287.0; primary shell and MTS baseline.
2. TradingView — `com.tradingview.tradingviewapp`, 1.20.87.2.1002610; charts, indicators, ideas, alerts.
3. Tickeron — `com.tickeron.mobile`, 1.58-stocks; agent/strategy discovery and performance.
4. ZuluTrade — `zulu.trade.app`, 5.0.29; trader following and copy-trade configuration.
5. Investing.com — `com.fusionmedia.investing`, 6.53.1; market data, news, economic calendar.
6. Simply Wall St — `com.simplywallst.app`, 2.15.20; company/fundamental analysis.
7. The Rich — `io.therich.app`, 7.2.0; dividend and portfolio views.

The target is the complete Toss stock/securities-related experience and its MTS navigation shell, not unrelated Toss banking, payments, shopping, or other non-MTS products. The full Toss APK XML inventory is still indexed so that relevant resources are not missed.

## Evidence already recovered from GitHub Actions

- Run 46564398089: package-verified APK decode inventories for Toss, TradingView, Tickeron, ZuluTrade, Investing.com, and The Rich.
- Run 47218450302: Toss and The Rich full DEX structural analysis.
- Run 47258991551: Simply Wall St full DEX structural analysis.
- Run 47258964850: Toss/The Rich module-boundary candidate reports.
- The source APK binaries and decoded XML source are not committed to this public repository. The recovered artifacts contain resource path inventories and selected structural summaries. The new UI inventory workflow must reacquire current APKs and produce complete XML/manifest metadata.

## Current static baseline (path indexes, not screen counts)

| App | APK splits | XML entries indexed | res/layout XML | DEX class definitions retained | Manifest component names retained |
|---|---:|---:|---:|---:|---|
| Toss | 3 | 5,649 | 3,245 | 270,143 root + 3,605 embedded | Aggregate counts only |
| TradingView | 1 | 3,878 | 1,631 | Not retained in current artifact | Not retained |
| Tickeron | 1 | 1,051 | 180 | Not retained in current artifact | Not retained |
| ZuluTrade | 5 | 748 | 216 | Not retained in current artifact | Not retained |
| Investing.com | 20 | 2,390 | 1,182 | Not retained in current artifact | Not retained |
| Simply Wall St | 1 | 406 | 96 | 9,276 | Aggregate counts only |
| The Rich | 1 | 1,280 | 216 | 49,611 | Aggregate counts only |
| **Total** | **32** | **15,402** | **6,766** | **329,030 root + 3,605 embedded** | **Incomplete** |

XML entries include resources, split manifests and other XML; they are not all UI layouts. Layout XML counts include SDK/dependency layouts. None of these counts may be presented as a screen count. Toss's 3,245 layout XML names are mostly numeric resource names and require resource-table, DEX, menu/navigation and runtime correlation.

For Toss, the retained graph covers 273,748 classes, 1,609,558 methods, 7,252,611 invoke sites and 6,083,087 field-reference sites; DEX count reconciliation passed with zero parser errors. The manifest fallback reported 1,270 activities, 1 activity-alias, 61 services, 70 receivers and 21 providers. These include dependency declarations and are not 1,270 user screens.

For The Rich, the retained graph covers 52,941 classes, 305,028 methods, 1,088,907 invoke sites and 643,860 field-reference sites. For Simply Wall St, it covers 9,276 classes, 46,433 methods, 160,559 invoke sites and 82,968 field-reference sites. Name-based feature matches are discovery candidates only; they are not confirmed module boundaries or active screens.

## Initial Toss DEX screen/controller candidates

The retained Toss 5.287.0 graph contains 2,400 classes under `Lim/toss/tosssecurities/`. The main feature subtree has 983 classes: `main` 983, `earning_call` 314, `option_practice` 48, `japan` 20, `global_alert` 13, and `allservice` 6. Core subtrees include watchlistv2 94, storage 87, account 34, indicator 19, alarm 7, option 7, company 2 and price 2 classes. These are class counts, not screen counts.

Named main-flow candidates include `TossSecMainViewModel`, `TossSecHomeViewModel`, `SecuritiesDiscoveryViewModel`, `FeedViewModel`, `WatchlistScreenViewModel`, `WatchlistGuestScreenViewModel`, `WatchlistPagerViewModel`, account edit/opening/top-sheet view models, global alerts and earnings-call view models. The separate candidate register is `toss-dex-screen-candidates.csv`.

A first DEX query found only three `R$layout` references within the `tosssecurities` feature namespace: Japan MTS home, the securities single-page activity base and its single-page fragment base. This does not prove the other screens lack layouts; it shows that a conventional XML-only mapping will miss Compose/WebView/dynamic surfaces. The APK-wide graph also reports Compose and React Native framework indicators and securities WebView classes. The new inventory run must map public resource IDs, DEX callers, menus/navigation and runtime UI hierarchy before a screen is confirmed.

The first product acceptance backlog contains 62 screen/state candidates and 47 functional test cases. All start at `PLANNED_NOT_VERIFIED` / `NOT_RUN`; neither count is presented as the source apps' final screen count.

## Required inventories

- `source-apps.csv`: package, version, APK split identity, SHA-256 and scan status.
- `xml-audit.csv`: every decoded XML path with root tag, node count, IDs, include references, custom views and resource references.
- `manifest-audit.csv`: every Activity/alias/Service/Receiver/Provider with exported state, permission and intent-filter summary.
- `navigation-audit.csv`: menu/navigation XML, manifest entry points, DEX navigation candidates and runtime-confirmed transitions, kept as separate evidence classes.
- `screen-acceptance.csv`: product screen/state ID, source screen, source XML/DEX evidence, Toss base mapping, target module, navigation and runtime evidence.
- `functional-cases.csv`: individual executable scenarios with expected/actual result, log, screenshot and build SHA.
- `dex-feature-candidates.csv`: candidate classes and call graph evidence, explicitly not a pass/fail screen inventory.

## Per-screen UI scoring (100 points)

- 20: detailed source-to-target screen/state specification.
- 30: independently implemented UI resource/layout and verified component tree.
- 20: actual navigation and back-stack behavior.
- 20: screenshot + UI hierarchy dump from the same candidate APK build.
- 10: user's explicit review/approval.

A score is awarded only with evidence. A filename index is not an implementation. A build success is not a functional pass. A synthetic fixture is not a live third-party feature. Unknown/blank means NOT VERIFIED.

## Functional verification

Each feature must have one or more deterministic test cases. Test with mock/local data unless an authorized sandbox is available. Never transmit live brokerage orders. For each case preserve the device/API, APK SHA-256, commit SHA, action sequence, expected result, observed result, logcat excerpt and screenshot/UI dump. A failure is fixed in source, rebuilt, reinstalled and rerun, including regression cases.

## Release gate

No APK is delivered as functionally complete unless:
- all in-scope screen IDs have evidence-backed UI scores and the agreed screen coverage target is met;
- every required feature case is PASS on the candidate build;
- all FAIL/BLOCKED/NOT VERIFIED items are listed with reasons;
- install, launch, navigation, persistence and regression tests pass;
- artifact APK SHA-256 matches the tested build;
- the user has reviewed and approved the UI baseline.

Source-app XML is analyzed as structural evidence. The implementation must use independently authored UI or components whose licenses permit reuse; proprietary source XML is not copied into the deliverable.
