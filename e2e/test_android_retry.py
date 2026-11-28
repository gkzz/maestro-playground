"""Test Android flow retry, ANR recovery, and Android configuration."""

from contextlib import contextmanager
from io import StringIO
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from e2e import android_anr

SCRIPTS = Path(__file__).resolve().parent


@contextmanager
def exercise(title="", *, device_info=False, retry_status=0, tap_status=0,
             live_window="dismissible", stale_artifacts=False, invalid_json=False,
             android_config=None, screenshot_failed=False):
    with tempfile.TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "e2e").symlink_to(SCRIPTS)
        if android_config is not None:
            (workspace / "local").mkdir()
            (workspace / "local/android.env").write_text(android_config)
        output = workspace / "artifacts/maestro/android/unicode"
        if screenshot_failed:
            (workspace / "commands.json").write_text(json.dumps([{
                "command": {"assertScreenshotCommand": {}},
                "metadata": {"status": "FAILED"},
            }]))
        attributes = [
            {"resource-id": "android:id/alertTitle", "text": title},
            {"resource-id": "android:id/aerr_close", "bounds": "[10,20][50,60]", "enabled": "true"},
            {"resource-id": "android:id/aerr_wait"},
        ]
        panel = {"resource-id": "android:id/parentPanel"}
        (workspace / "hierarchy.json").write_text(json.dumps({
            "attributes": panel,
            "children": [{"attributes": node} for node in attributes],
        }))
        if invalid_json:
            (workspace / "hierarchy.json").write_text("{")
        if stale_artifacts:
            hierarchy = output / "android/screen-hierarchy"
            hierarchy.mkdir(parents=True)
            stale = hierarchy / "old-failure.json"
            stale.write_text((workspace / "hierarchy.json").read_text())
            os.utime(stale, (1, 1))
            (output / "maestro.log").write_text("Device server died during 'deviceInfo'\n")
        root = ET.Element("hierarchy")
        window = ET.SubElement(root, "node", panel)
        for node in attributes:
            ET.SubElement(window, "node", node)
        ET.ElementTree(root).write(workspace / "window.xml", encoding="utf-8")
        config = tomllib.loads((SCRIPTS.parent / ".config/mise/config.toml").read_text())
        android_task = config["tasks"]["maestro:test-android"]["run"]
        scripts = {
            "maestro": """#!/usr/bin/env bash
printf '%s\\n' "$ANDROID_EMULATOR_SERIAL" >> maestro-serials
""",
            "mise": """#!/usr/bin/env bash
set -eu
""" + f'sh -c {shlex.quote(android_task)}\n' + """
output=artifacts/maestro/android/unicode
mkdir -p "$output/android/"{screen-hierarchy,screenshots}
echo run >> calls
if [[ $(wc -l < calls) == 1 ]]; then
  if [[ $STALE_ARTIFACTS == False ]]; then
    cp hierarchy.json "$output/android/screen-hierarchy/step-failed.json"
  fi
  if [[ -f commands.json ]]; then
    cp commands.json "$output/android/commands.json"
  fi
  touch "$output/android/screenshots/step-failed.png"
  printf '%s\n' "$FIRST_LOG" >> "$output/maestro.log"
  exit 7
fi
echo retry > "$output/maestro.log"
exit "$RETRY_STATUS"
""",
            "adb": """#!/usr/bin/env bash
set -eu
printf '%s\n' "$*" >> adb-calls
if [[ $# == 6 && $3 == shell && $4 == uiautomator && $5 == dump ]]; then
  if [[ $LIVE_WINDOW == dump-failed ]]; then
    cp window.xml maestro-anr-window.xml
    exit 0
  fi
  touch "${6##*/}"
elif [[ $# == 5 && $3 == exec-out && $4 == cat ]]; then
  [[ -f ${5##*/} ]] || exit 2
  case "$LIVE_WINDOW" in
    gone) echo '<hierarchy><node package="com.example.example"/></hierarchy>' ;;
    invalid) echo '<hierarchy' ;;
    *) cat window.xml ;;
  esac
elif [[ $# == 6 && $3 == shell && $4 == rm && $5 == -f ]]; then
  rm -f "${6##*/}"
elif [[ $# == 7 && $3 == shell && $4 == input && $5 == tap ]]; then
  if [[ $TAP_STATUS == 0 && $LIVE_WINDOW == dismissible ]]; then
    echo '<hierarchy><node package="com.example.example"/></hierarchy>' > window.xml
  elif [[ $TAP_STATUS == 0 && $LIVE_WINDOW == empty-after-tap ]]; then
    echo '<hierarchy/>' > window.xml
  fi
  exit "$TAP_STATUS"
else
  exit 2
fi
""",
            "sleep": "#!/usr/bin/env bash\nexit 0\n",
        }
        for name, script in scripts.items():
            path = workspace / name
            path.write_text(script)
            path.chmod(0o755)
        result = subprocess.run(
            [SCRIPTS / "test_android_with_retry"],
            cwd=workspace,
            env={
                **os.environ,
                "PATH": f"{workspace}:{os.environ['PATH']}",
                "GITHUB_WORKSPACE": temp,
                "E2E_FLOW": "unicode",
                "ANDROID_VERSION": "17",
                "ANDROID_EMULATOR_SERIAL": "emulator-5556",
                "FIRST_LOG": "Device server died during 'deviceInfo'" if device_info else "first",
                "RETRY_STATUS": str(retry_status),
                "TAP_STATUS": str(tap_status),
                "LIVE_WINDOW": live_window,
                "STALE_ARTIFACTS": str(stale_artifacts),
            },
            capture_output=True,
            text=True,
            timeout=10,
        )
        yield workspace, output, result


class AndroidFlowRetryTest(unittest.TestCase):
    """Verify when the runner retries and which artifacts and status it keeps."""

    def test_failed_screenshot_assertion_takes_precedence_over_saved_anr(self):
        with exercise("System UI isn't responding", screenshot_failed=True) as (
            workspace, output, result
        ):
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertIn("Screenshot assertion failed", result.stdout)
            self.assertFalse((workspace / "adb-calls").exists())
            self.assertEqual((output / "maestro.log").read_text(), "first\n")

    def test_unexpected_saved_hierarchy_shapes_are_ignored(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "hierarchy.json"
            for document in (None, [], {"attributes": [], "children": 42},
                             {"attributes": {"resource-id": android_anr.PANEL_ID},
                              "children": [None, {"attributes": []}]}):
                with self.subTest(document=document):
                    path.write_text(json.dumps(document))
                    self.assertFalse(android_anr.has_saved_anr(path.parent, 0))

    def test_anr_archives_first_attempt_and_returns_retry_status(self):
        for title in (
            "Pixel Launcher isn't responding",
            "Pixel ランチャーは応答していません",
            "System UI isn't responding",
            "「システム UI」は応答していません",
        ):
            with self.subTest(title=title):
                with exercise(title, retry_status=9) as (workspace, output, result):
                    self.assertEqual(result.returncode, 9, result.stderr)
                    self.assertEqual((workspace / "calls").read_text().splitlines(), ["run", "run"])
                    self.assertIn("-s emulator-5556 shell input tap 30 40",
                                  (workspace / "adb-calls").read_text())
                    self.assertEqual(list(workspace.glob("maestro-anr-*.xml")), [])
                    self.assertEqual((output / "maestro.log").read_text(), "retry\n")
                    archive, = output.parent.glob("unicode-first-attempt.*/unicode")
                    self.assertEqual((archive / "maestro.log").read_text(), "first\n")
                    self.assertTrue((archive / "android/screenshots/step-failed.png").is_file())
                    self.assertTrue((archive / "android/screen-hierarchy/step-failed.json").is_file())
                    self.assertFalse((output / "android/screenshots/step-failed.png").exists())

    def test_other_failures_return_first_status(self):
        for title in ("", "Example app isn't responding"):
            with self.subTest(title=title):
                with exercise(title) as (workspace, _, result):
                    self.assertEqual(result.returncode, 7, result.stderr)
                    self.assertEqual((workspace / "calls").read_text(), "run\n")
                    self.assertFalse((workspace / "adb-calls").exists())

    def test_device_info_retry_preserves_first_log(self):
        with exercise(device_info=True) as (workspace, output, result):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((workspace / "calls").read_text().splitlines(), ["run", "run"])
            self.assertIn("deviceInfo", (output / "maestro-first-attempt.log").read_text())
            self.assertFalse((workspace / "adb-calls").exists())

    def test_previous_run_artifacts_do_not_trigger_retry(self):
        with exercise("Pixel Launcher isn't responding", stale_artifacts=True) as (
            workspace, output, result
        ):
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertEqual((workspace / "calls").read_text(), "run\n")
            self.assertEqual((output / "maestro.log").read_text(), "first\n")
            self.assertIn("deviceInfo", (output / "maestro-previous-run.log").read_text())
            self.assertFalse((workspace / "adb-calls").exists())

    def test_invalid_hierarchies_preserve_first_result(self):
        for invalid_json in (True, False):
            with self.subTest(invalid_json=invalid_json):
                with exercise(
                    "Pixel Launcher isn't responding", invalid_json=invalid_json, live_window="invalid"
                ) as (workspace, output, result):
                    self.assertEqual(result.returncode, 7, result.stderr)
                    self.assertEqual((workspace / "calls").read_text(), "run\n")
                    self.assertEqual((output / "maestro.log").read_text(), "first\n")


class AndroidAnrRecoveryTest(unittest.TestCase):
    """Verify ADB dialog dismissal and recovery confirmation."""

    def test_empty_hierarchy_after_tap_does_not_confirm_recovery(self):
        with exercise("System UI isn't responding", live_window="empty-after-tap") as (
            workspace, output, result
        ):
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertIn("Verification 3/3: ADB did not return a usable UI hierarchy", result.stdout)
            self.assertEqual((workspace / "calls").read_text(), "run\n")
            self.assertEqual((output / "maestro.log").read_text(), "first\n")

    def test_launcher_anr_retries_after_dialog_is_gone(self):
        for live_window in ("dismissible", "gone"):
            with self.subTest(live_window=live_window):
                with exercise("Pixel Launcher isn't responding", live_window=live_window) as (
                    workspace, _, result
                ):
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual((workspace / "calls").read_text().splitlines(), ["run", "run"])
                    calls = (workspace / "adb-calls").read_text()
                    self.assertEqual("shell input tap" in calls, live_window == "dismissible")
                    self.assertEqual(calls.count("exec-out"), 2 if live_window == "dismissible" else 1)

    def test_failed_dismissal_keeps_first_result(self):
        with exercise("Pixel Launcher isn't responding", tap_status=1) as (workspace, output, result):
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertEqual((workspace / "calls").read_text(), "run\n")
            self.assertEqual((output / "maestro.log").read_text(), "first\n")

    def test_dialog_remaining_after_tap_preserves_first_result(self):
        with exercise("Pixel Launcher isn't responding", live_window="stuck") as (
            workspace, output, result
        ):
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertEqual((workspace / "calls").read_text(), "run\n")
            self.assertEqual((output / "maestro.log").read_text(), "first\n")
            self.assertEqual((workspace / "adb-calls").read_text().count("exec-out"), 4)

    def test_failed_dump_does_not_read_stale_xml(self):
        with exercise("Pixel Launcher isn't responding", live_window="dump-failed") as (
            workspace, output, result
        ):
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertTrue((workspace / "maestro-anr-window.xml").exists())
            self.assertNotIn("shell input tap", (workspace / "adb-calls").read_text())
            self.assertEqual((output / "maestro.log").read_text(), "first\n")

    def test_recovery_confirmation_retries_after_timeout(self):
        dialog = {android_anr.CLOSE_ID: {"enabled": "true", "bounds": "[10,20][50,60]"}}
        with (
            patch.object(android_anr, "live_anr", side_effect=[
                dialog, subprocess.TimeoutExpired("adb", 12), None,
            ]) as live_anr,
            patch.object(android_anr.subprocess, "run"),
            patch.object(android_anr.time, "sleep"),
        ):
            android_anr.dismiss_anr()
        self.assertEqual(live_anr.call_count, 3)

    def test_adb_timeout_reports_dismissal_failure(self):
        with (
            patch.object(android_anr.sys, "argv", ["android_anr.py", "dismiss"]),
            patch.object(android_anr.sys, "stderr", new_callable=StringIO),
            patch.object(
                android_anr.subprocess, "run",
                side_effect=subprocess.TimeoutExpired("adb", 20),
            ),
        ):
            self.assertEqual(android_anr.main(), 1)


class AndroidConfigurationTest(unittest.TestCase):
    """Verify configuration shared by the Maestro task and ANR recovery."""

    def test_android_config_sets_serial(self):
        with exercise(
            "Pixel Launcher isn't responding", android_config="ANDROID_EMULATOR_SERIAL=emulator-5558"
        ) as (workspace, _, result):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("-s emulator-5558 shell input tap", (workspace / "adb-calls").read_text())
            self.assertEqual(set((workspace / "maestro-serials").read_text().splitlines()),
                             {"emulator-5558"})

    def test_android_config_rejects_shell_commands(self):
        with exercise(
            "Pixel Launcher isn't responding", android_config="touch unexpected-file\n"
        ) as (workspace, output, result):
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("Invalid Android setting", result.stderr)
            self.assertFalse((workspace / "unexpected-file").exists())
            self.assertFalse((workspace / "adb-calls").exists())
            self.assertFalse((output / "maestro.log").exists())
