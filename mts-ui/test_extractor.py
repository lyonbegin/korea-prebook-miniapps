import importlib.util
import pathlib
import struct
import tempfile
import zipfile

SPEC = importlib.util.spec_from_file_location("extract_ui_inventory", pathlib.Path(__file__).with_name("extract_ui_inventory.py"))
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

def uleb(value):
    out = bytearray()
    while True:
        b = value & 0x7f
        value >>= 7
        if value:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)

def fake_dex():
    strings = ["Lcom/example/ChartActivity;", "/stock/quote"]
    header = bytearray(112)
    header[:8] = b"dex\n035\0"
    string_off = 112
    type_off = string_off + 4 * len(strings)
    class_off = type_off + 4
    data_off = class_off + 32
    string_data = bytearray()
    string_offsets = []
    for value in strings:
        string_offsets.append(data_off + len(string_data))
        raw = value.encode("utf-8")
        string_data += uleb(len(value)) + raw + b"\0"
    struct.pack_into("<I", header, 56, len(strings))
    struct.pack_into("<I", header, 60, string_off)
    struct.pack_into("<I", header, 64, 1)
    struct.pack_into("<I", header, 68, type_off)
    struct.pack_into("<I", header, 96, 1)
    struct.pack_into("<I", header, 100, class_off)
    body = bytearray()
    for offset in string_offsets:
        body += struct.pack("<I", offset)
    body += struct.pack("<I", 0)  # type descriptor points to string 0
    body += struct.pack("<I", 0) + bytes(28)  # one class_def
    return bytes(header + body + string_data)

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        decoded = root / "decoded-base"
        (decoded / "res/layout").mkdir(parents=True)
        (decoded / "res/menu").mkdir(parents=True)
        (decoded / "AndroidManifest.xml").write_text(
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="fixture.app">'
            '<application><activity android:name=".MainActivity" android:exported="true">'
            '<intent-filter><action android:name="android.intent.action.MAIN"/>'
            '<category android:name="android.intent.category.LAUNCHER"/></intent-filter>'
            '</activity></application></manifest>', encoding="utf-8")
        (decoded / "res/layout/activity_main.xml").write_text(
            '<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android" android:id="@+id/root">'
            '<TextView android:id="@+id/title" android:text="Portfolio"/>'
            '<include layout="@layout/stock_row"/>'
            '<Button android:onClick="openTrade" android:text="Trade"/>'
            '</LinearLayout>', encoding="utf-8")
        (decoded / "res/menu/main.xml").write_text(
            '<menu xmlns:android="http://schemas.android.com/apk/res/android">'
            '<item android:id="@+id/watch" android:title="Watchlist"/></menu>', encoding="utf-8")
        apk = root / "fixture.apk"
        with zipfile.ZipFile(apk, "w") as z:
            z.writestr("classes.dex", fake_dex())
            z.writestr("assets/index.html", "<html>stock chart portfolio</html>")
        dex_count, strings, classes, dex_errors = MOD.dex_inventory(apk)
        assert dex_count == 1 and not dex_errors, (dex_count, dex_errors)
        assert any("ChartActivity" in x[1] for x in classes), classes
        assert any(x[3] == "/stock/quote" for x in strings), strings
        xml_rows, xml_errors = MOD.inspect_xml([decoded])
        assert not xml_errors, xml_errors
        assert any(x[1] == "res/layout/activity_main.xml" and x[2] == "layout" for x in xml_rows), xml_rows
        assert any(x[2] == "menu" for x in xml_rows), xml_rows
        manifest_rows, permissions = MOD.manifest_inventory([decoded])
        assert len(manifest_rows) == 1 and manifest_rows[0][1] == "activity", manifest_rows
        assert not permissions
        assets = MOD.asset_inventory(apk)
        assert len(assets) == 1 and "chart" in assets[0][5], assets
    print("MTS_UI_EXTRACTOR_TEST_PASS")

if __name__ == "__main__":
    main()
