# MTS UI-first work log

## 2026-12-06 — Initial recovery and scope reset

- Created branch feature/mts-ui-first-mapping-20261206 from the approved seven-app analysis baseline commit 0503a47e70b5752700f88a06641193788bce642f. The discarded sample UI/APK commits are not in this branch.
- Recovered the property/Airbnb acceptance workflow as a process reference: screen catalog, XML inventory, navigation inventory, manifest inventory, function test catalog, emulator evidence, release gate.
- Verified the retained seven package IDs and identified the previously uploaded the-rich.apk as a wrong-package Aptoide file (cm.aptoide.pt); the correct The Rich package is io.therich.app.
- Added seven-app source register, wrong-package/exclusion audit, proposed Toss-preserve/add-on mapping table, 20 feature-level emulator test cases, screen acceptance scorecard, and runtime capture register.
- Added a metadata-only XML/manifest/DEX/hybrid asset extractor and synthetic unit tests.
- GitHub Actions preflight on run 47607807041 passed: Python compilation and synthetic parser tests.
- Started seven-app latest-package inventory run 47607829128. This run is still in progress at the time of this update.

## Evidence rules

No source component is marked as a confirmed screen until it has runtime capture evidence. No function test is marked PASS until actual emulator execution and evidence are attached. A successful static inventory or APK package download does not count as UI or functional completion.
