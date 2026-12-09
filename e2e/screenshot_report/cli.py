"""Write the Flutter screenshot comparison to GitHub Actions Job Summary."""
import argparse
import os
import tomllib
from pathlib import Path

from .report import section


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--downloads', type=Path, required=True)
    args = parser.parse_args()

    with Path('.config/mise/config.toml').open('rb') as config:
        version = tomllib.load(config)['tools']['maestro'].removeprefix('cli-')
    repository = os.environ['GITHUB_REPOSITORY']
    run_url = f'https://github.com/{repository}/actions/runs/{os.environ["GITHUB_RUN_ID"]}'
    sections = ['## Flutter screenshot comparison', f'Maestro {version}']
    errors = []
    for row in (args.downloads / 'expected.tsv').read_text().splitlines():
        platform, version, locale, name, artifact_id = row.split('\t')
        url = f'{run_url}/artifacts/{artifact_id}' if artifact_id.isdigit() else None
        markdown, error = section(args.downloads / name, platform, version, locale, url)
        sections.append(markdown)
        if error:
            errors.append(f'{platform} {version} / {locale}: {error}')

    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
        summary.write('\n\n'.join(sections) + '\n')
    if errors:
        raise SystemExit('\n'.join(errors))


if __name__ == '__main__':
    main()
