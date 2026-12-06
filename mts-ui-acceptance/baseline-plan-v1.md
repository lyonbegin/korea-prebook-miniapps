# MTS UI baseline plan v1 — Toss-first

Status: initial product/feature decomposition only. It is not a verified screen count and is not approval to replace the Toss UI. Runtime discovery may split or merge states while preserving stable IDs and recording change history.

## Base rule

Toss remains the primary navigation shell and the default visual hierarchy. First preserve all Toss MTS-related screens and states discovered in the actual APK/runtime. Then add only the missing specialist capability screens from the six supporting apps. Do not create a substitute home screen before the Toss MTS screen inventory is complete.

## Target mapping groups

| Group | Toss base area to preserve | Supporting source | Extension to add | Required mapping |
|---|---|---|---|---|
| B01 Home/navigation | MTS entry, stock home, primary navigation, account context | Toss only | Specialist modules appear as secondary entries/cards where they fit | Toss screen/state → XML/layout → Activity/route → target ID |
| B02 Search/watchlist | Search entry, search result, watchlist, quote summary | Toss + TradingView | Chart/idea discovery and watchlist analysis | Keep Toss search flow; map chart actions to TradingView-compatible view |
| B03 Quote/detail | Instrument summary, price, quote detail | Toss + TradingView + Investing.com | Chart, indicators, company news and events | Preserve Toss quote/detail structure; add distinct tabs/sections |
| B04 Chart/technical | Toss chart entry and chart navigation | TradingView | Advanced chart, timeframes, indicators, alerts, ideas | One-to-one screen and state mapping; do not invent source screens |
| B05 Strategy/agents | Toss stock context and navigation | Tickeron | Agent catalogue, strategy detail, signal/performance | Strategy must retain instrument context and provenance |
| B06 Copy-trading | Toss account/portfolio context | ZuluTrade | Trader profile, follow settings, allocation/risk, copy status | No live order; sandbox/mock workflow until separately authorized |
| B07 Market/news/calendar | Toss market context | Investing.com | Market overview, news, article, economic calendar | Map entry, list, detail and empty/error states |
| B08 Fundamentals | Toss instrument detail | Simply Wall St | Company overview, valuation, financial health, forecast/risk | Map source components to instrument identity |
| B09 Dividend/portfolio | Toss portfolio/holdings | The Rich | Dividend income, calendar, portfolio allocation and history | Keep Toss portfolio shell; add dividend-specific detail |
| B10 Cross-feature | Toss back stack, notifications, profile/settings | All six, only where needed | Strategy comparison, selected agent, copy settings, alerts | Single navigation contract and instrument/account context |

## Initial target screen/state candidates

These IDs are product requirements for discovery. Each remains NOT VERIFIED until an original source screen and runtime path are evidenced.

- Toss base candidates: TOSS-001 through TOSS-020.
- TradingView candidates: TV-001 through TV-007.
- Tickeron candidates: TICK-001 through TICK-005.
- ZuluTrade candidates: ZULU-001 through ZULU-006.
- Investing.com candidates: INV-001 through INV-006.
- Simply Wall St candidates: SWS-001 through SWS-006.
- The Rich candidates: RICH-001 through RICH-006.
- Cross-feature integration candidates: INT-001 through INT-006.

These 62 IDs are a starting acceptance backlog, not a claim that the source apps contain exactly 62 screens. Runtime-discovered source screens must be added; duplicate source layouts may map to one screen, and one screen may compose several XMLs.

## Toss APK 5.287.0 static evidence checkpoint

The retained DEX graph identifies a securities namespace `Lim/toss/tosssecurities/` with 2,400 classes. The `features/main` subtree contains home, discovery, feed, intelligence, watchlist and main navigation controllers. Named candidates include `TossSecMainViewModel`, `TossSecHomeViewModel`, `SecuritiesDiscoveryViewModel`, `FeedViewModel`, `WatchlistScreenViewModel`, `WatchlistGuestScreenViewModel` and `WatchlistPagerViewModel`. Additional named states include account edit/opening/top-sheet view models, global alerts and earnings-call views. The `JapanMtsGlobalHomeFragment` is regional Japan UI and is not assumed to be the Korean base.

The app-specific securities namespace currently has three explicit `R$layout` call sites (Japan MTS home and the single-page Activity/Fragment base). Therefore XML file counts alone cannot recover the Toss MTS UI. The source also has WebView/single-page classes and APK-wide Compose/React Native indicators. The inventory must correlate `public.xml` resource IDs, `R$layout` references, Compose/ViewModel classes, WebView routes, navigation/menu resources and actual runtime UI dumps.

No source screen is marked confirmed from DEX names alone.
