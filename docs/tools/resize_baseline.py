"""Run current source-local resize comparison using baseline-owned tools."""

import argparse
from pathlib import Path
import runpy
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args, _ = parser.parse_known_args()
    root = args.root.resolve()
    controller = Path(__file__).resolve().with_name('resize_parity.py')
    # The baseline interpreter, renderer, verification and coverage checker
    # all remain baseline-owned. Only the comparison controller is current so
    # a known historical guide reconstruction defect cannot block its replay.
    sys.path[:0] = [str(root / 'docs/tools'), str(root / 'scripts')]
    import docs_ci
    import source_epoch
    for module in (docs_ci, source_epoch):
        if not Path(module.__file__).resolve().is_relative_to(root / 'docs/tools'):
            raise ValueError('resize baseline module is outside the selected checkout')
    runpy.run_path(str(controller), run_name='__main__')


if __name__ == '__main__':
    main()
