# MTS seven-app static UI inventory checkpoint
Date: 2026-12-06 KST
Scope: Toss + six supporting apps. moomoo/eToro excluded.

## Source and run
GitHub Actions run 47610855226 succeeded for all seven APK collection/decode jobs.
Branch: `feature/toss-mts-apk-analysis-20261201`
Commit: `1caa114eee577e50b5fc34c969e15f89cb2f4617`

## Static inventory totals
- APK parts: 32
- XML entries: 15,337
- layout XML entries: 6,766
- Manifest audit rows: 1,807
- Navigation audit rows: 1,913
- Screen/controller candidates: 2,195
- String resource rows: 472,410

These are resource/component indexes and candidate rows, not confirmed user-facing screen counts. SDK, framework, payment, ads, challenge, internal and duplicated split resources may be present. Runtime UI hierarchy and navigation are not yet verified.

## Per-app index
See `source-ui-inventory.csv` for package/version/split and per-app XML, layout, manifest, navigation and candidate counts.

## Critical Toss finding
Toss 5.287.0 has 5,642 XML entries, 3,245 layout XML paths, 1,423 manifest audit rows, 1,423 navigation candidates and 1,866 screen/controller candidates in the latest artifact. The APK-wide UI surface cannot be reconstructed by treating all 3,245 layout paths as screens. The latest artifact's Toss DEX summary reports zero retained class definitions, while an earlier retained DEX graph in the acceptance baseline describes 273,748 classes and 1,609,558 methods. These are separate runs/artifacts; the DEX graph must be reacquired/reconciled with the current APK SHA before exact XML-to-controller mapping is accepted.

## Current gates
- M0 APK acquisition/package decode: 7/7 successful in run 47610855226.
- M1 static XML/manifest/navigation indexes: 7/7 artifacts produced.
- Toss XML-to-screen mapping: not yet verified.
- Other six apps' screen-to-Toss mapping: not yet verified.
- M2 runtime capture and screen transition proof: 0 verified in this checkpoint.
- UI approval: not requested.
- Feature functional tests: not passed by this static inventory.

## Next mandatory work
1. Reconcile APK SHA-256 and all split identities for each source.
2. Retain complete DEX call graph for all seven, especially Toss, TradingView, Tickeron and ZuluTrade.
3. Extract Compose/ViewModel/WebView route and menu candidates in addition to XML layouts.
4. Generate exact per-screen evidence rows, linking source XML/resource IDs, DEX caller/controller, manifest entry point and runtime capture.
5. Run source apps in Android emulator, capture each reachable MTS screen and UI hierarchy.
6. Only after Toss MTS scope is complete, create six-app one-to-one extension mapping.
7. No new APK candidate before baseline approval and emulator feature acceptance.
