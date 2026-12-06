#!/usr/bin/env python3
import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).parent

def read(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

apps = read("source-apps.csv")
mapping = read("screen-mapping.csv")
screens = read("screen-catalog.csv")
tests = read("function-test-catalog.csv")
captures = read("runtime-capture.csv")

expected = {"TOSS","TV","TICKERON","ZULU","INVESTING","SWST","THERICH"}
actual = {r["app_id"] for r in apps}
assert actual == expected, (actual, expected)
assert len(apps) == 7 and len({r["expected_package"] for r in apps}) == 7
assert not ({"MOOMOO","ETORO"} & actual)
assert len(mapping) >= 15
assert len(tests) >= 20
assert len(screens) >= 15
assert all(r["screen_status"] == "STATIC_CANDIDATE" for r in screens)
assert all(r["mapping_status"] in ("NOT_MAPPED","PROPOSED_NOT_VERIFIED") for r in mapping)
assert all(r["status"] == "NOT_RUN" for r in tests)
assert len(captures) == 1 and captures[0]["result"] == "FAIL_NATIVE_SIGSEGV"
assert all(r["source_app_id"] in expected for r in mapping)
assert all(r["app_id"] in expected for r in screens + tests + captures)
print("MTS_UI_REGISTER_VALIDATION_PASS")
print(f"apps={len(apps)} toss_and_support_mapping_rows={len(mapping)} screen_candidates={len(screens)} function_tests={len(tests)} historical_runtime_captures={len(captures)}")
