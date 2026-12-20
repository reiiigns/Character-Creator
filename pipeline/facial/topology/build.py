"""Rebuild the paired-mesh study without touching current source or review files."""
import argparse
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,sys
root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('source',type=Path,help='Validated Character Face Study Blender file')
parser.add_argument('--baseline',type=Path,required=True,help='The matching unpaired Face Study GLB')
parser.add_argument('--output',type=Path,default=root/'builds'/datetime.now().strftime('%Y%m%d-%H%M%S'))
parser.add_argument('--blender',type=Path,default=Path('C:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
args=parser.parse_args()
src=args.source.resolve(strict=True)
baseline=args.baseline.resolve(strict=True)
dest=args.output.resolve()
if dest.exists():parser.error(f'Choose a new output folder. The existing folder is {dest}')
dest.parent.mkdir(parents=True,exist_ok=True)
def run(*cmd):subprocess.run(list(map(str,cmd)),check=True)
def blend(file,script,*args):
    run(blender,'--background','--factory-startup','--disable-autoexec','-t',8,file,'--python-exit-code',1,'--python',root/script,'--',*args)
blender=args.blender
with TemporaryDirectory(prefix='building-',dir=dest.parent) as temp:
    work=Path(temp)
    candidate=work/'candidate'
    blend(src,'collect.py',work)
    run(sys.executable,root/'select_pairs.py',work)
    blend(src,'convert.py',work)
    blend(src,'visual.py',candidate,'original')
    blend(candidate/'Character-Partial-Quads.blend','visual.py',candidate,'paired')
    run(sys.executable,root/'compare.py',candidate,baseline)
    candidate.rename(dest)
print('Verified paired mesh study in',dest)
