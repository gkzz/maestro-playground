"""Format screenshot assertion results produced by Maestro."""
import json


def result(root, platform, locale):
    stem = f'{platform}-unicode-field-{locale}'
    states = list(root.rglob(f'{stem}-baseline-state.txt'))
    state = states[0].read_text().strip() if len(states) == 1 else None
    if state not in ('present', 'absent'):
        raise ValueError('Baseline availability unknown')

    files = list(root.rglob('commands.json'))
    if len(files) != 1:
        raise ValueError('Maestro commands.json missing or ambiguous')
    commands = json.loads(files[0].read_text())
    assertions = [entry for entry in commands
                  if entry['command'].get('assertScreenshotCommand') is not None]

    if state == 'absent':
        # Maestro records a false runFlow condition on the parent command.
        skipped = any(
            entry['metadata']['status'] == 'SKIPPED'
            and any(child.get('assertScreenshotCommand') is not None
                    for child in flow['commands'])
            for entry in commands
            if (flow := entry['command'].get('runFlowCommand')) is not None
        )
        if skipped and not assertions:
            return ['Not compared: no baseline for this OS/locale.']
        raise ValueError('Missing evidence that the screenshot assertion was skipped')

    if len(assertions) != 1:
        raise ValueError('Maestro assertion result missing or ambiguous')
    entry = assertions[0]
    status = {'COMPLETED': 'PASS', 'FAILED': 'FAIL'}.get(entry['metadata']['status'])
    if status is None:
        raise ValueError('Maestro assertion did not complete')
    command = entry['command']['assertScreenshotCommand']
    threshold = float(command['thresholdPercentage'])
    if not 0 <= threshold <= 100:
        raise ValueError('Invalid assertion threshold')
    return [
        '| Assertion | Result | Threshold |',
        '| --- | --- | --- |',
        f'| unicode-field | {status} | {threshold:g}% |',
    ]


def section(root, platform, version, locale, artifact_url):
    label = {'android': 'Android', 'ios': 'iOS'}[platform]
    lines = [f'### {label} {version} / {locale}', '']
    error = None
    try:
        if artifact_url is None:
            raise ValueError('Maestro E2E artifact unavailable')
        lines.extend(result(root, platform, locale))
    except (ValueError, OSError, TypeError, AttributeError, KeyError) as exc:
        error = str(exc)
        lines.append(f'Assertion result unavailable: {error}. See the E2E job logs.')
    if artifact_url:
        lines += ['', f'[{root.name}.zip]({artifact_url}) · Retention: 1 day']
    return '\n'.join(lines), error
