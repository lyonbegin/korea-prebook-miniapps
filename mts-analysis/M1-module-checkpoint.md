# M1 module discovery checkpoint
Local source: three user-uploaded original APK/XAPK files, scanned directly.
| App | DEX | String table entries | Class definitions | Resource paths |
|---|---:|---:|---:|---:|
| moomoo | 36 | 1093909 | 265928 | 17010 |
| eToro | 8 | 413463 | 59481 | 2630 |
| Simply Wall St | 1 | 38886 | 9276 | 592 |
All three scans completed with no DEX parser errors.
Concrete lexical evidence: moomoo ScreenerListHostFragment, DiscoverIndicatorView, DividendDetailFragment, MarketDividendRankingsFragment, ValuationAnalysisChartWidget. eToro contains a copy-trader popup HTML path under a directory marked deprecated; current usage is not proven. Simply Wall St Java/Dex identifier evidence is insufficient for its business UI, requiring separate hybrid asset and runtime inspection.
The 15 feature buckets cover navigation, search, market, chart, screening, strategy, agents, copy, orders, portfolio, dividend, fundamentals, news, simulation, alerts. Counts are candidate matches, not modules or screens. Dependency noise, obfuscation and hybrid code prevent complete static separation.
Remote run 46748657318: five successful jobs, Toss DEX gate passed but decoded manifest XML parse failed. New workflow commit 0da8c500fb83a71a3de6dc4eaafd49750fc8a8b3 adds a binary-manifest fallback and feature discovery. Execution must be checked separately. No APK binaries or decompiled implementation source published in this public repo.
Next gates: actual UI string and resource graph extraction, screen and navigation evidence, runtime verification, licensed reusable component selection and native interfaces. No live transactions in this phase.
