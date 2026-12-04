# MTS active analysis scope — 2026-12-04
Exactly seven active target apps. User explicitly removed moomoo and eToro; historical analysis is retained for audit only. No additional MTS or web-only services.
- Toss: main shell, search, quotes, portfolio.
- TradingView: ideas, strategies, charts.
- Tickeron: agent catalog and performance.
- ZuluTrade: copy-trade configuration.
- Investing.com: market and calendar.
- Simply Wall St: fundamentals visualization.
- The Rich: dividends and portfolios (correct package io.therich.app).

Prior Actions run 46540547878: first five download gates passed; originals not retained; verify packages and decoded resources again.
Historical uploaded files inspected locally (excluded apps are not active targets):
| App | Package | Version | DEX | Class definitions | XML archive entries | Status |
|---|---|---|---:|---:|---:|---|
| moomoo | com.moomoo.trade | 16.40.27608 | 36 | 265928 | 8290 | matched; Flutter/native/WebView indicators; ARM only |
| eToro | com.etoro.openbook | 651.1145.1 | 8 | 59481 | 1530 | matched; base + 3 splits, ARM64; native/Compose/WebView indicators |
| Simply Wall St | com.simplywallst.app | 2.15.20 | 1 | 9276 | 284 | matched; Capacitor/Cordova/WebView indicators |
| rejected the-rich.apk | cm.aptoide.pt | 10.0.3 | 4 | 32182 | 506 | wrong package; exclude |
Class counts include dependencies; resource filenames do not establish screen counts. Original signatures and runtime behavior remain unverified. APKs are not published to this public repo.
Milestones: M0 verify all seven active packages; M1 static resource/DEX and architecture inventory; M2 authorized runtime UI capture and module mapping; M3 select reusable licensed components and assemble Android-native shell; M4 functional verification with mock data. No brokerage API integration or live orders in this stage. AI/K-Skill later. Keep stages evidence-gated; no claiming completion on tool invocation alone.
