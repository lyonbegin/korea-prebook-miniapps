# 부동산 Android native prototype
Original UI and source, no commercial APK code/assets. Native Android Java, local synthetic data.
Functional paths: condition-first residential/commercial exploration, text search, listing detail, wishlist, viewing request, contact drafts, tenant listing registration, move-in/out inspection, repair draft, contract preparation draft, sample commercial cash-flow calculator. Persistence via SharedPreferences. No live third-party service, property data, email sending, official contract or commercial dataset. Not a production release.
Analysis: read-only DEX aggregates and cross-namespace call counts; source APKs are not committed. Counts are static occurrences, not dynamic observed calls or exact user-page counts.
CI: build debug APK, archive checksum, install on Android 34, test filters/detail/save/viewing/commercial/inspection/restart persistence. Failure is not a pass.
