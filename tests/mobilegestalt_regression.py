#!/usr/bin/env python3
"""Run with python3 tests/mobilegestalt_regression.py; never touches a device plist."""

from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] / "mond/helpers/mg.swift").read_text()
apply_and_revert = source[source.index("func mg_apply() {"):source.index("private enum mg_write_err")]
assert 'guard !is_loading, mg_dict_now.count == 0 else { return }' in source

harness = r'''
import Foundation

enum AppPaths { static let backups = CommandLine.arguments[1] }
final class Alertinator {
    static let shared = Alertinator()
    func alert(title: String, body: String, actionLabel: String = "", action: (() -> Void)? = nil) {}
}
struct State { func respring() {} }
let state = State()
var mg_dict_now = NSMutableDictionary()
var product_type = ""
var selected_st_value = 123
var enable_device_name = false
var mg_device_name = ""
var written = Data()
func mg_write(_ data: Data) throws { written = data }
''' + apply_and_revert + r'''

func decode(_ data: Data) throws -> NSMutableDictionary {
    try PropertyListSerialization.propertyList(from: data, options: .mutableContainersAndLeaves, format: nil) as! NSMutableDictionary
}
func extra(_ dict: NSMutableDictionary) -> NSMutableDictionary {
    dict["CacheExtra"] as! NSMutableDictionary
}
let original = NSMutableDictionary(dictionary: [
    "OriginalKey": "preserved",
    "CacheExtra": NSMutableDictionary(dictionary: ["existing": "preserved", "tweak": "original"])
])
let backup = try PropertyListSerialization.data(fromPropertyList: original, format: .xml, options: 0)
try backup.write(to: URL(fileURLWithPath: AppPaths.backups).appendingPathComponent("SavedGestalt.plist"))
mg_dict_now = try decode(backup)
extra(mg_dict_now)["tweak"] = "applied"
for _ in 0..<2 {
    mg_apply()
    let saved = try decode(written)
    precondition(saved["OriginalKey"] as? String == "preserved")
    precondition(extra(saved)["existing"] as? String == "preserved")
    precondition(extra(saved)["tweak"] as? String == "applied")
    precondition((extra(saved)["oPeik/9e8lQWMszEjbPzng"] as? NSDictionary)?["ArtworkDeviceSubType"] as? Int == 123)
}
mg_revert()
precondition(written == backup)
precondition(extra(mg_dict_now)["tweak"] as? String == "original")
mg_apply()
let afterRevertApply = try decode(written)
precondition(afterRevertApply["OriginalKey"] as? String == "preserved")
precondition(extra(afterRevertApply)["existing"] as? String == "preserved")
precondition(extra(afterRevertApply)["tweak"] as? String == "original")
mg_revert()
// Model mg_load's empty-cache guard and disk reload using the mocked write.
if mg_dict_now.count == 0 { mg_dict_now = try decode(written) }
extra(mg_dict_now)["unrelated"] = "edited"
let edited = try PropertyListSerialization.data(fromPropertyList: mg_dict_now, format: .xml, options: 0)
let reopened = try decode(edited)
precondition(extra(reopened)["tweak"] as? String == "original")
precondition(extra(reopened)["unrelated"] as? String == "edited")
precondition(reopened["OriginalKey"] as? String == "preserved")
print("PASS: repeated apply and apply/revert/reopen/edit")
'''

with tempfile.TemporaryDirectory() as directory:
    script = Path(directory) / "regression.swift"
    script.write_text(harness)
    subprocess.run(["swift", str(script), directory], check=True)
