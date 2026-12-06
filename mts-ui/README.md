# MTS UI-first reverse engineering and acceptance

## Goal

Build the MTS by preserving the complete user-facing Toss securities experience as the baseline, then adding verified UI/function modules from six supporting apps. This branch is UI-first. It does not build a sample APK before source screens and mappings are established.

Active apps (exactly seven): Toss, TradingView, Tickeron, ZuluTrade, Investing.com, Simply Wall St, and The Rich. moomoo and eToro are excluded by user decision.

## Provenance and evidence classes

- USER_APK: an APK/APKM uploaded by the user; exact file SHA-256 and version are recorded.
- CI_RETRIEVED: APK retrieved by the prior GitHub Actions run; only its report artifact was retained.
- LATEST_RETRIEVAL: APK reacquired by the current inventory workflow; exact package, version, split set, and hashes are recorded.
- STATIC_CANDIDATE: DEX, manifest, XML, or asset evidence that suggests a component or route. It is not a confirmed screen.
- RUNTIME_CONFIRMED: the screen was reached in the original app on an emulator/device and captured with screenshot, UI hierarchy, route/Activity evidence, and log.
- MAPPED: a source screen/component is linked to an explicit target screen ID and placement rule. Static similarity alone is insufficient.

A layout XML, Activity, Fragment, Compose class, React Native bundle, or DEX string is not counted as a screen without runtime or equivalent route evidence. XML counts, DEX class counts, and screen counts are separate metrics.

## Required inventory files

1. source-apps.csv: exact seven-app scope, package IDs, source version, provenance, and source hash.
2. xml-inventory.csv: every decoded XML resource with category, root, node count, UI classes, IDs, references, short labels, and file hash. Layout, menu, navigation, values, drawable, and asset XML are separated.
3. manifest-inventory.csv: Activity, Activity Alias, Service, Receiver, Provider, and intent-filter declarations.
4. component-candidates.csv: DEX class candidates. Candidate is not runtime confirmation.
5. navigation-candidates.csv: route/deep-link/navigation string candidates and XML navigation references.
6. asset-hints.csv: JS, HTML, HBC, Flutter, and other hybrid asset metadata and bounded UI keyword evidence.
7. screen-mapping.csv: source screen → Toss baseline/target screen, XML or runtime evidence, placement, preserve/extend decision, and mapping status.
8. function-test-catalog.csv: per-feature test scenario, expected behavior, observed behavior, emulator evidence, fix commit, and regression result.
9. runtime-capture.csv: device image/ABI/API, app version/hash, route, screenshot, UI hierarchy, Logcat, result, and auth gate.

## Toss baseline rule

Every confirmed user-facing Toss securities screen and state must be represented in screen-mapping.csv. The default decision is PRESERVE; supporting apps can add subviews, tabs, panels, or new destinations, but cannot silently replace or remove a Toss baseline screen. New functions without a Toss counterpart are marked ADD_ON and receive their own target screen ID.

Toss 5.285.0 is the user-supplied reference APKM. Its prior static report records 30 DEX files and zero conventional res/layout XML files. It also has React Native/Hermes, native ViewModel, WebView, and Compose indicators. Therefore its screen inventory must include runtime screenshots/UI hierarchy and dynamic WebView/React Native/Compose evidence; a res/layout scan alone cannot represent its screens.

## Acceptance gates

- All seven packages are verified against the expected package IDs; no wrong-package file is accepted.
- Every XML resource is indexed and categorized; parse errors are reported, not silently omitted.
- All Activity/Fragment/route candidates are separated from confirmed screens.
- Every runtime-confirmed Toss screen/state has an explicit target mapping; unmapped Toss screens block the UI baseline.
- Every supporting-app feature has a source evidence row and an explicit placement rule.
- Every implemented feature has an individual emulator test with expected/actual result, log, screenshot, and regression result.
- Authentication, real account access, and live orders are not bypassed. Order workflow tests use a mock/sandbox or stop at a non-transmitting confirmation boundary.
- No APK is released while UI or function gates are incomplete.

## UI scoring adapted from the property project's acceptance method

Each target screen is scored only when evidence exists:
- Source/behavior specification: 20
- XML or native/hybrid implementation evidence: 30
- Navigation wiring and back behavior: 20
- Emulator screenshot and UI hierarchy: 20
- User acceptance: 10

A blank or candidate-only row scores zero. UI score and functional test pass rate are reported separately. Passing a module unit test does not prove full UI or end-to-end acceptance.

## Public repository handling

This repository is public. The workflow must not commit APK binaries, proprietary source XML contents, decompiled Java/Smali, or full third-party bundles. It stores derived inventory metadata, hashes, paths, structural summaries, and short UI-label candidates only. Original binaries remain in the user's private source locations or ephemeral Actions runners. This allows full comparison and mapping without republishing app source code.

## Current status

This branch starts from the approved seven-app analysis baseline before the discarded sample UI/APK commits. No MTS UI implementation or release APK is included in this branch.
