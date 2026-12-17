#!/usr/bin/env python3
"""Time one CI phase, preserving its exit code and collecting bounded snapd diagnostics."""
import argparse
import datetime as dt
import json
from pathlib import Path
import re
import subprocess
import time


def timestamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def capture(path, args):
    with path.open('a') as out:
        out.write('\n' + timestamp() + ' ' + ' '.join(args) + '\n'); out.flush()
        try:
            result = subprocess.run(args, stdout=out, stderr=subprocess.STDOUT, timeout=20)
            out.write('diagnostic exit: ' + str(result.returncode) + '\n')
        except (OSError, subprocess.TimeoutExpired) as e:
            out.write('diagnostic unavailable: ' + type(e).__name__ + '\n')


def diagnostics(root, phase):
    path = root / (phase + '-snapd.log')
    capture(path, ['sudo', '-n', 'snap', 'changes'])
    # Recent task timings distinguish download/mount/setup stalls. Read-only;
    # no command or failed build is retried by this wrapper.
    try:
        result = subprocess.run(['sudo', '-n', 'snap', 'changes'], capture_output=True, text=True, timeout=20)
        ids = [line.split()[0] for line in result.stdout.splitlines() if re.match(r'^\d+\s', line)]
        for change in ids[-3:]:
            capture(path, ['sudo', '-n', 'snap', 'tasks', change])
    except (OSError, subprocess.TimeoutExpired):
        pass


def run(phase, command, root, interval=60):
    if not re.fullmatch(r'[a-z0-9-]+', phase) or not command:
        raise ValueError('Phase name and command required')
    root.mkdir(parents=True, exist_ok=True)
    started = timestamp(); begin = time.monotonic()
    print(f'CI phase {phase} started {started}', flush=True)
    process = subprocess.Popen(command)
    try:
        while True:
            try:
                code = process.wait(timeout=interval)
                break
            except subprocess.TimeoutExpired:
                print(f'CI phase {phase} still running after {time.monotonic()-begin:.0f}s', flush=True)
                diagnostics(root, phase)
    except BaseException:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill(); process.wait()
        raise
    result = dict(phase=phase, started=started, completed=timestamp(),
                  elapsed_seconds=round(time.monotonic()-begin, 3), exit_code=code)
    with (root/'phases.jsonl').open('a') as out:
        out.write(json.dumps(result)+'\n')
    print('CI phase result: '+json.dumps(result), flush=True)
    diagnostics(root, phase)
    return code if code >= 0 else 128-code


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase'); p.add_argument('command', nargs=argparse.REMAINDER)
    a = p.parse_args()
    return run(a.phase, a.command, Path('artifacts/ci-diagnostics'))


if __name__ == '__main__':
    raise SystemExit(main())
