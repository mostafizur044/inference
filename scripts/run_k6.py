#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_ENV_FILE = ROOT_DIR / '.env'
DEFAULT_K6_SCRIPT = ROOT_DIR / 'scripts' / 'k6-load-test.js'


def _load_env_file(env_file: Path) -> dict[str, str]:
    loaded = dotenv_values(env_file)
    return {
        key: str(value)
        for key, value in loaded.items()
        if key and value is not None
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description='Cross-platform runner for the k6 load test script.',
    )
    parser.add_argument(
        '--env-file',
        type=Path,
        default=DEFAULT_ENV_FILE,
        help='Path to the dotenv file used to populate k6 environment variables.',
    )
    parser.add_argument(
        '--script',
        type=Path,
        default=DEFAULT_K6_SCRIPT,
        help='Path to the k6 JavaScript test script.',
    )
    parser.add_argument(
        '--profile',
        choices=['light', 'moderate', 'heavy'],
        help='Sets TEST_PROFILE for this run.',
    )
    parser.add_argument(
        '--base-url',
        help='Sets BASE_URL for this run.',
    )
    parser.add_argument(
        '--k6-binary',
        help='Optional explicit path/name for the k6 executable.',
    )
    parser.add_argument(
        'k6_args',
        nargs=argparse.REMAINDER,
        help='Additional arguments passed directly to k6 (prefix with --).',
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()

    script_path = args.script.resolve() if not args.script.is_absolute() else args.script
    if not script_path.exists():
        print(f'k6 script not found: {script_path}', file=sys.stderr)
        return 1

    env_file = args.env_file.resolve() if not args.env_file.is_absolute() else args.env_file
    env = dict(os.environ)
    if env_file.exists():
        env.update(_load_env_file(env_file))

    if args.profile:
        env['TEST_PROFILE'] = args.profile
    if args.base_url:
        env['BASE_URL'] = args.base_url

    k6_binary = args.k6_binary or shutil.which('k6')
    if not k6_binary:
        print(
            'Unable to find k6 in PATH. Install k6 or pass --k6-binary.',
            file=sys.stderr,
        )
        return 1

    extra_args = args.k6_args
    if extra_args and extra_args[0] == '--':
        extra_args = extra_args[1:]

    command = [k6_binary, 'run', str(script_path), *extra_args]
    print('Running:', ' '.join(command))

    completed = subprocess.run(command, cwd=str(ROOT_DIR), env=env, check=False)
    return completed.returncode


if __name__ == '__main__':
    raise SystemExit(main())
