from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET


SCRIPTS = Path(__file__).resolve().parent


class AndroidRetryTest(unittest.TestCase):
    @contextmanager
    def exercise(self, title="", *, device_info=False, retry_status=0, tap_status=0):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp)
            (workspace / "e2e").symlink_to(SCRIPTS)
            output = workspace / "artifacts/maestro/android/unicode"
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
            root = ET.Element("hierarchy")
            window = ET.SubElement(root, "node", panel)
            for node in attributes:
                ET.SubElement(window, "node", node)
            ET.ElementTree(root).write(workspace / "window.xml", encoding="utf-8")
            scripts = {
                "mise": """#!/usr/bin/env bash
set -eu
output=artifacts/maestro/android/unicode
mkdir -p "$output/android/"{screen-hierarchy,screenshots}
echo run >> calls
if [[ $(wc -l < calls) == 1 ]]; then
  cp hierarchy.json "$output/android/screen-hierarchy/step-failed.json"
  touch "$output/android/screenshots/step-failed.png"
  printf '%s\n' "$FIRST_LOG" > "$output/maestro.log"
  exit 7
fi
echo retry > "$output/maestro.log"
exit "$RETRY_STATUS"
""",
                "adb": """#!/usr/bin/env bash
printf '%s\n' "$*" >> adb-calls
if [[ $3 == exec-out ]]; then cat window.xml; else exit "$TAP_STATUS"; fi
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
                    "ANDROID_EMULATOR_SERIAL": "emulator-5556",
                    "FIRST_LOG": "Device server died during 'deviceInfo'" if device_info else "first",
                    "RETRY_STATUS": str(retry_status),
                    "TAP_STATUS": str(tap_status),
                },
                capture_output=True,
                text=True,
                timeout=10,
            )
            yield workspace, output, result

    def test_launcher_anr_archives_first_attempt_and_returns_retry_status(self):
        for title in ("Pixel Launcher isn't responding", "Pixel ランチャーは応答していません"):
            with self.subTest(title=title):
                with self.exercise(title, retry_status=9) as (workspace, output, result):
                    self.assertEqual(result.returncode, 9, result.stderr)
                    self.assertEqual((workspace / "calls").read_text().splitlines(), ["run", "run"])
                    self.assertIn("-s emulator-5556 shell input tap 30 40",
                                  (workspace / "adb-calls").read_text())
                    self.assertEqual((output / "maestro.log").read_text(), "retry\n")
                    archive, = output.parent.glob("unicode-first-attempt.*/unicode")
                    self.assertEqual((archive / "maestro.log").read_text(), "first\n")
                    self.assertTrue((archive / "android/screenshots/step-failed.png").is_file())
                    self.assertTrue((archive / "android/screen-hierarchy/step-failed.json").is_file())
                    self.assertFalse((output / "android/screenshots/step-failed.png").exists())

    def test_other_failures_return_first_status(self):
        for title in ("", "Example app isn't responding"):
            with self.subTest(title=title):
                with self.exercise(title) as (workspace, _, result):
                    self.assertEqual(result.returncode, 7, result.stderr)
                    self.assertEqual((workspace / "calls").read_text(), "run\n")
                    self.assertFalse((workspace / "adb-calls").exists())

    def test_failed_dismissal_keeps_first_result(self):
        with self.exercise("Pixel Launcher isn't responding", tap_status=1) as (workspace, output, result):
            self.assertEqual(result.returncode, 7, result.stderr)
            self.assertEqual((workspace / "calls").read_text(), "run\n")
            self.assertEqual((output / "maestro.log").read_text(), "first\n")

    def test_device_info_retry_preserves_first_log(self):
        with self.exercise(device_info=True) as (workspace, output, result):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((workspace / "calls").read_text().splitlines(), ["run", "run"])
            self.assertIn("deviceInfo", (output / "maestro-first-attempt.log").read_text())
            self.assertFalse((workspace / "adb-calls").exists())
