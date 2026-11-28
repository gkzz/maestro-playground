"""Dismiss a Pixel Launcher ANR found in a failed Maestro run."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


PANEL_ID = "android:id/parentPanel"
TITLE_ID = "android:id/alertTitle"
CLOSE_ID = "android:id/aerr_close"
WAIT_ID = "android:id/aerr_wait"
PIXEL_LAUNCHER = re.compile(r"^「?Pixel (?:Launcher|ランチャー)(?:$|[\s」はが])")
BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def maestro_nodes(node):
    yield node
    for child in node.get("children", []):
        yield from maestro_nodes(child)


def find_anr(attributes):
    by_id = {node.get("resource-id"): node for node in attributes}
    title = by_id.get(TITLE_ID, {}).get("text", "")
    if PIXEL_LAUNCHER.match(title) and WAIT_ID in by_id:
        return by_id
    return None


def has_saved_anr(directory, started):
    for path in directory.glob("*.json"):
        try:
            if path.stat().st_mtime_ns <= started:
                continue
            root = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for panel in maestro_nodes(root):
            if panel.get("attributes", {}).get("resource-id") == PANEL_ID:
                attributes = (node.get("attributes", {}) for node in maestro_nodes(panel))
                dialog = find_anr(attributes)
                if dialog is not None and CLOSE_ID in dialog:
                    return True
    return False


def live_anr(adb, timeout):
    remote_path = "/data/local/tmp/maestro-anr-window.xml"
    subprocess.run(
        [*adb, "shell", "uiautomator", "dump", remote_path],
        stdout=subprocess.DEVNULL,
        check=True,
        timeout=timeout,
    )
    dump = subprocess.check_output(
        [*adb, "exec-out", "cat", remote_path],
        timeout=timeout,
    )
    root = ET.fromstring(dump)
    if root.tag != "hierarchy":
        raise ValueError("ADB did not return a UI hierarchy")
    for panel in root.iter("node"):
        if panel.get("resource-id") != PANEL_ID:
            continue
        dialog = find_anr(node.attrib for node in panel.iter("node"))
        if dialog is not None:
            return dialog
    return None


def dismiss_anr():
    serial = os.environ.get("ANDROID_EMULATOR_SERIAL") or os.environ.get("ANDROID_SERIAL")
    adb = ["adb", "-s", serial] if serial else ["adb"]
    dialog = live_anr(adb, timeout=20)
    if dialog is None:
        return
    close = dialog.get(CLOSE_ID, {})
    bounds = BOUNDS.fullmatch(close.get("bounds", ""))
    if not bounds or close.get("enabled") != "true":
        raise ValueError("Close app button is unavailable")
    left, top, right, bottom = map(int, bounds.groups())
    if left >= right or top >= bottom:
        raise ValueError("Close app button has invalid bounds")
    subprocess.run(
        [*adb, "shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2)],
        check=True,
        timeout=10,
    )
    for _ in range(3):
        if live_anr(adb, timeout=5) is None:
            return
        time.sleep(0.5)
    raise ValueError("Pixel Launcher ANR remained visible after tapping Close app")


def main():
    if sys.argv[1] == "detect":
        return 0 if has_saved_anr(Path(sys.argv[2]), Path(sys.argv[3]).stat().st_mtime_ns) else 1
    try:
        dismiss_anr()
    except (OSError, subprocess.SubprocessError, ET.ParseError, ValueError) as error:
        print(f"Could not dismiss the Pixel Launcher ANR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
