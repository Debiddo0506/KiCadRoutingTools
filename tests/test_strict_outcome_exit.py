"""Tests for route.py --strict-outcome exit codes (#2064)."""
from __future__ import annotations

import filecmp
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_utils  # noqa: E402

BOARD = os.path.join(run_utils.ROOT_DIR, 'kicad_files', 'lvds_converter_dualclk_gnd.kicad_pcb')
COPY_BOARD = run_utils.tool('copy_board.py')
ROUTE = run_utils.tool('route.py')
PYTHON = sys.executable


def _copy_board(src: str, dst: str) -> None:
    run_utils.check([PYTHON, COPY_BOARD, src, dst], accept=True)


def test_strict_outcome_exit_codes():
    tmp = tempfile.mkdtemp(prefix='krt_2064_')
    try:
        in_board = os.path.join(tmp, 'in.kicad_pcb')
        s1 = os.path.join(tmp, 's1.kicad_pcb')
        s2_off = os.path.join(tmp, 's2_off.kicad_pcb')
        s2_on = os.path.join(tmp, 's2_on.kicad_pcb')
        s3_off = os.path.join(tmp, 's3_off.kicad_pcb')
        s3_on = os.path.join(tmp, 's3_on.kicad_pcb')
        s3_json = os.path.join(tmp, 's3.json')

        _copy_board(BOARD, in_board)

        # Control: full two-layer route succeeds -> exit 0 even with --strict-outcome.
        run_utils.check(
            [PYTHON, ROUTE, in_board, s1, '--nets', '*', '!/GND', '--strict-outcome'],
            accept=True,
        )

        # B.Cu-only route leaves nets broken ("Ships broken"):
        # without --strict-outcome -> exit 0; with --strict-outcome -> exit 4.
        run_utils.check(
            [PYTHON, ROUTE, in_board, s2_off, '--nets', '*', '!/GND', '--layers', 'B.Cu'],
            accept=True,
        )
        run_utils.check(
            [PYTHON, ROUTE, in_board, s2_on, '--nets', '*', '!/GND', '--layers', 'B.Cu',
             '--strict-outcome'],
            refuse='--strict-outcome:',
            code=4,
        )

        # Improvement gate revert on re-route B.Cu-only:
        # without --strict-outcome -> exit 0; with --strict-outcome -> exit 5 and output == input.
        run_utils.check(
            [PYTHON, ROUTE, s1, s3_off, '--nets', '*', '!/GND', '--force-reroute',
             '--layers', 'B.Cu'],
            accept=True,
        )
        run_utils.check(
            [PYTHON, ROUTE, s1, s3_on, '--nets', '*', '!/GND', '--force-reroute',
             '--layers', 'B.Cu', '--strict-outcome', '--json-out', s3_json],
            refuse='reverted the output to the input board',
            code=5,
        )
        assert filecmp.cmp(s1, s3_on, shallow=False), "reverted output must equal input board"
        with open(s3_json, encoding='utf-8') as fh:
            summary = json.load(fh)
        assert (summary.get('improvement_gate') or {}).get('verdict') == 'reject'

        # Precedence with --strict-sizes: broken/revert outranks 3.
        s2_both = os.path.join(tmp, 's2_both.kicad_pcb')
        run_utils.check(
            [PYTHON, ROUTE, in_board, s2_both, '--nets', '*', '!/GND', '--layers', 'B.Cu',
             '--strict-sizes', '--strict-outcome'],
            refuse='--strict-outcome:',
            code=4,
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    test_strict_outcome_exit_codes()
    print("OK")
