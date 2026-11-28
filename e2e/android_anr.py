"""Dismiss a Pixel Launcher or System UI ANR found in a failed Maestro run."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
import xml.etree.ElementTree as ET


PANEL_ID = "android:id/parentPanel"
TITLE_ID = "android:id/alertTitle"
CLOSE_ID = "android:id/aerr_close"
WAIT_ID = "android:id/aerr_wait"
RECOVERABLE_APP = re.compile(
    r"^「?(Pixel (?:Launcher|ランチャー)|System UI|システム UI)(?=$|[\s」はが])"
)
BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def maestro_nodes(node):
    if not isinstance(node, dict):
        return
    yield node
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            yield from maestro_nodes(child)


def find_anr(attributes):
    by_id = {
        node["resource-id"]: node for node in attributes
        if isinstance(node, dict) and isinstance(node.get("resource-id"), str)
    }
    title = by_id.get(TITLE_ID, {}).get("text", "")
    if isinstance(title, str) and RECOVERABLE_APP.match(title) and WAIT_ID in by_id:
        return by_id
    return None


def failed_screenshot_assertion(path, started):
    try:
        if path.stat().st_mtime_ns <= started:
            return False
        entries = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(entries, list):
        return False
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        command = entry.get("command")
        metadata = entry.get("metadata")
        if (isinstance(command, dict) and "assertScreenshotCommand" in command
                and isinstance(metadata, dict) and metadata.get("status") == "FAILED"):
            return True
    return False


def has_saved_anr(directory, started):
    for path in directory.glob("*.json"):
        try:
            if path.stat().st_mtime_ns <= started:
                continue
            root = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for panel in maestro_nodes(root):
            panel_attrs = panel.get("attributes")
            if isinstance(panel_attrs, dict) and panel_attrs.get("resource-id") == PANEL_ID:
                attributes = (node.get("attributes") for node in maestro_nodes(panel))
                dialog = find_anr(attributes)
                if dialog is not None and CLOSE_ID in dialog:
                    title = dialog[TITLE_ID]["text"]
                    print(f"[android-anr] Detected: {RECOVERABLE_APP.match(title)[1]}")
                    return True
    return False


def live_anr(adb, timeout):
    remote_path = f"/data/local/tmp/maestro-anr-{uuid.uuid4().hex}.xml"
    try:
        subprocess.run(
            [*adb, "shell", "uiautomator", "dump", remote_path],
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=timeout,
        )
        dump = subprocess.check_output([*adb, "exec-out", "cat", remote_path], timeout=2)
    finally:
        try:
            subprocess.run(
                [*adb, "shell", "rm", "-f", remote_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass  # A later dump uses a different path even if cleanup fails.
    root = ET.fromstring(dump)
    if root.tag != "hierarchy" or root.find("node") is None:
        raise ValueError("ADB did not return a usable UI hierarchy")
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
    print(f"[android-anr] Device: {serial or 'ADB default'}")
    dialog = live_anr(adb, timeout=20)
    if dialog is None:
        print("[android-anr] Dialog is already gone")
        return
    close = dialog.get(CLOSE_ID, {})
    bounds = BOUNDS.fullmatch(close.get("bounds", ""))
    if not bounds or close.get("enabled") != "true":
        raise ValueError("Close app button is unavailable")
    left, top, right, bottom = map(int, bounds.groups())
    if left >= right or top >= bottom:
        raise ValueError("Close app button has invalid bounds")
    print("[android-anr] Tapping Close app")
    subprocess.run(
        [*adb, "shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2)],
        check=True,
        timeout=10,
    )
    # UI Automator can spend up to 10 seconds waiting for the UI to become idle.
    for attempt in range(3):
        if attempt:
            time.sleep(0.5)
        try:
            remaining_dialog = live_anr(adb, timeout=12)
        except (subprocess.TimeoutExpired, ET.ParseError, ValueError) as error:
            print(f"[android-anr] Verification {attempt + 1}/3: {error}")
            continue
        if remaining_dialog is None:
            print(f"[android-anr] Verification {attempt + 1}/3: dialog dismissed")
            return
        print(f"[android-anr] Verification {attempt + 1}/3: dialog still visible")
    raise ValueError("Could not confirm Android ANR recovery after tapping Close app")


def main():
    if sys.argv[1] == "detect":
        artifacts = Path(sys.argv[2])
        started = Path(sys.argv[3]).stat().st_mtime_ns
        if failed_screenshot_assertion(artifacts / "commands.json", started):
            print("[android-anr] Screenshot assertion failed; skipping ANR retry")
            return 1
        return 0 if has_saved_anr(artifacts / "screen-hierarchy", started) else 1
    try:
        dismiss_anr()
    except (OSError, subprocess.SubprocessError, ET.ParseError, ValueError) as error:
        print(f"Could not dismiss the Android ANR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
