"""Rebuild and verify the calibrated face study from its packed jaw source."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Calibrated packed jaw study .blend')
    parser.add_argument('--baseline', type=Path, required=True, help='Approved GLB with the three original body clips')
    parser.add_argument('--output', type=Path, default=root / 'builds' / datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--blender', type=Path, default=Path('C:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error(f'Choose a new output folder. The existing folder is {output}')
    base = args.source.resolve(strict=True)
    baseline = args.baseline.resolve(strict=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    blender = [str(args.blender), '--background', '--factory-startup', '--disable-autoexec']
    with TemporaryDirectory(prefix='.face-build-', dir=output.parent) as temporary:
        workspace = Path(temporary)
        review = workspace / 'review'
        scratch = workspace / 'scratch'
        subprocess.run([*blender, str(base), '--python-exit-code', '1', '--python', str(root / 'rebuild.py'),
                        '--', str(review), str(scratch), sys.executable], check=True)
        subprocess.run([*blender, str(review / 'Character-Face-Study.blend'), '--python-exit-code', '1',
                        '--python', str(root / 'validate.py'), '--', str(review)], check=True)
        subprocess.run([*blender, str(review / 'Character-Face-Study.blend'), '--python-exit-code', '1',
                        '--python', str(root.parent / 'measure_export.py'), '--',
                        str(review / 'Character-Face-Study.glb')], check=True)
        sys.path.insert(0, str(root.parent))
        from build import check_deformation, check_maps, check_motion_reference, read

        document, binary = read(review / 'Character-Face-Study.glb')
        report_path = review / 'Character-Face-Study.json'
        report = json.loads(report_path.read_text(encoding='utf-8'))
        motion = json.loads((review / 'motions.json').read_text(encoding='utf-8'))
        check_deformation(motion)
        report['body_motion'] = motion
        report['body_motion_reference'] = check_motion_reference(baseline, document, binary)
        report['textures'] = check_maps(scratch, document, binary, np.load(scratch / 'patches.npy').tolist())
        report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
        (review / 'motions.json').unlink()
        review.rename(output)
    print(f'Face study passed export checks and is ready for visual review at {output}')


if __name__ == '__main__':
    main()
