import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from e2e.screenshot_report.cli import main
from e2e.screenshot_report.report import section


class ScreenshotReportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.downloads = Path(temp.name)
        self.root = self.downloads / 'maestro-android-unicode-17-ja'
        self.root.mkdir()
        self.state = self.root / 'android-unicode-field-ja-baseline-state.txt'
        self.state.write_text('present\n')
        self.commands = self.root / 'commands.json'
        self.assertion = {'assertScreenshotCommand': {'thresholdPercentage': '99.5'}}
        self.wrapper = {'runFlowCommand': {'commands': [self.assertion]}}

    def write_commands(self, *commands):
        self.commands.write_text(json.dumps([
            {'command': command, 'metadata': {'status': status}}
            for command, status in commands
        ]))

    def render(self):
        return section(self.root, 'android', '17', 'ja', 'https://example.com/artifacts/123')

    def test_completed_and_failed_assertions_use_maestro_status_and_threshold(self):
        for status, displayed in [('COMPLETED', 'PASS'), ('FAILED', 'FAIL')]:
            with self.subTest(status=status):
                self.write_commands((self.wrapper, status), (self.assertion, status))
                markdown, error = self.render()
                self.assertIsNone(error)
                self.assertIn(f'| unicode-field | {displayed} | 99.5% |', markdown)
                self.assertIn('[maestro-android-unicode-17-ja.zip](https://example.com/artifacts/123)', markdown)

    def test_missing_baseline_with_skipped_assertion(self):
        self.state.write_text('absent\n')
        self.write_commands((self.wrapper, 'SKIPPED'))
        markdown, error = self.render()
        self.assertIsNone(error)
        self.assertIn('Not compared: no baseline', markdown)

    def test_missing_baseline_without_skip_result(self):
        self.state.write_text('absent\n')
        self.write_commands(({'launchAppCommand': {}}, 'FAILED'))
        markdown, error = self.render()
        self.assertIn('was skipped', error)
        self.assertNotIn('Not compared', markdown)

    def test_reports_missing_commands_and_incomplete_assertions(self):
        markdown, error = self.render()
        self.assertIn('commands.json missing', error)
        self.assertIn('artifact', markdown)

        for status in ('PENDING', 'SKIPPED'):
            with self.subTest(status=status):
                self.write_commands((self.assertion, status))
                markdown, error = self.render()
                self.assertIn('did not complete', error)
                self.assertNotIn('| PASS |', markdown)

    def test_writes_summary_before_failing_on_unavailable_configuration(self):
        self.write_commands((self.assertion, 'FAILED'))
        manifest = self.downloads / 'expected.tsv'
        manifest.write_text(f'android\t17\tja\t{self.root.name}\t123\n'
                            'ios\t27\ten\tmaestro-ios-unicode-27-en\t\n')
        summary = self.downloads / 'summary.md'
        with patch.dict(os.environ, GITHUB_REPOSITORY='org/repo', GITHUB_RUN_ID='456',
                        GITHUB_STEP_SUMMARY=str(summary)), patch(
                            'sys.argv', ['cli', '--downloads', str(self.downloads)]):
            with self.assertRaisesRegex(SystemExit, 'iOS|ios'):
                main()
        markdown = summary.read_text()
        self.assertIn('| unicode-field | FAIL | 99.5% |', markdown)
        self.assertIn('https://github.com/org/repo/actions/runs/456/artifacts/123', markdown)
        self.assertIn('Maestro E2E artifact unavailable', markdown)
