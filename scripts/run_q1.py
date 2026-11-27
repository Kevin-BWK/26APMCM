"""Run Q1 from one repository entry point. Raw inputs remain read-only."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, help='Ten current .xlsb files; default data/raw or APMCM_DATA_DIR')
    parser.add_argument('--output', type=Path, default=Path('results/reproduced'))
    parser.add_argument('--checks-only', action='store_true', help='Boundary/formula checks; no raw data required')
    parser.add_argument('--repeat', action='store_true', help='Run the full numerical chain twice and compare')
    args = parser.parse_args()
    if args.checks_only and args.repeat:
        parser.error('--repeat requires a full run')
    dest = args.output if args.output.is_absolute() else ROOT / args.output
    dest = dest.resolve()
    if dest.exists() and any(dest.iterdir()):
        parser.error(f'Output directory is not empty: {dest}; choose a new run directory')
    dest.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    if args.data:
        data = args.data if args.data.is_absolute() else ROOT / args.data
        env['APMCM_DATA_DIR'] = str(data.resolve())
    def run(script, *options):
        command = [sys.executable, str(ROOT / 'code' / script), *map(str, options)]
        print('+', script, *options, flush=True)
        subprocess.run(command, cwd=ROOT, env=env, check=True)
    run('q1_step1_boundary.py', '--output', dest / 'checks/rules')
    run('q1_step1b_boundary_batch.py', '--output', dest / 'checks/batch')
    run('q1_step2_checks.py', '--skip-demo', '--output', dest / 'checks/surface')
    run('q1_blocking_regression.py')
    if args.checks_only:
        print('Q1 checks completed. No reconstruction experiments were run.')
        return
    run('q1_step0_freeze.py', '--output', dest / 'input_audit')
    before = dest / 'hash_before.json'
    after = dest / 'hash_after.json'
    run('q1_step6_hash_inputs.py', 'before', before)
    for name in (['first', 'repeat'] if args.repeat else ['first']):
        target = dest / name
        run('q1_step3_dev.py', '--output', target / 'dev')
        run('q1_step4_confirmation.py', '--frozen', target / 'dev', '--output', target / 'conf')
        run('q1_step5_deliver.py', '--frozen', target / 'dev', '--output', target / 'deliver')
        run('q1_step5_check_figures.py', target / 'deliver')
    run('q1_step6_hash_inputs.py', 'after', after)
    if args.repeat:
        run('q1_step6_compare.py', '--original', dest / 'first', '--repeat', dest / 'repeat',
            '--hash-before', before, '--hash-after', after, '--output', dest / 'comparison.json')
    print('Q1 output:', dest)


if __name__ == '__main__':
    main()
