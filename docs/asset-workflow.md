# Asset workflow

## Setup

Use Blender 5.1 and Python 3.11 or newer on Windows. Install the standalone validation dependencies in the repo. The scripts use Blender's bundled Python inside Blender and the repo environment for atlas packing and GLB verification. TRELLIS Studio can preview the result and can run upstream generation or body rigging. It is a separate install.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use `--blender` when Blender is outside the default Windows installation path. The executable scripts below accept files from any local drive. The `.cmd` wrappers use the repo environment when available.

## Working loop

1. **Author deformation topology first.** Use the high-resolution sculpt as a donor. Create editable loops for lids, lips, jaw, and major joints. Add eyeballs, lids, mouth interior, teeth and tongue inside the triangle budget. Settle neutral resemblance, full closure, and motion before spending time on the final maps.
2. **Rig and share the atlas.** Weight the body, verify the finger chains, and preserve the skeleton for retargeting. Add 24 editable performance controls and keep future creator identity morphs distinct. The packing step can reuse unused UV space for opaque flat material swatches. Designed maps and complex inserts need authored UVs and a proper bake.
3. **Build once and review.** Export a packed editable Blender master and animated GLB. Compare body action channels with an approved baseline, sample ground contact and hand deformation, verify the atlas, and inspect the face in motion. Keep the approved revision while testing changes on a separate copy.

## Entry points

These examples assume you placed the matching local inputs in `local-assets/`. Every command can point to the source in its original location. The face and pairing studies have asset-specific assumptions. Useful local inputs from the original workstation are `Character-Mouth-Rebuild.blend`, `Hi3D-1024-character-Grounded.glb`, and the calibrated `Character-Jaw-Base.blend`.

```powershell
$py = '.\.venv\Scripts\python.exe'

# Packed Blender character, GLB and validation report
& $py pipeline/build.py local-assets/Character-Mouth-Rebuild.blend `
  --baseline local-assets/Hi3D-1024-character-Grounded.glb --output local-assets/mouth-review

# Calibrated eye and lid study with a 6-second Face Articulation clip
& $py pipeline/facial/build_face.py local-assets/Character-Jaw-Base.blend `
  --baseline local-assets/Hi3D-1024-character-Grounded.glb --output local-assets/face-review

# Optional conservative pairing experiment on the same face study
& $py pipeline/facial/topology/build.py local-assets/face-review/Character-Face-Study.blend `
  --baseline local-assets/face-review/Character-Face-Study.glb --output local-assets/paired-review
```

The face and pairing stages publish into a new output directory after validation. The packing stage checks source and output hashes before replacing a prior build. Import the resulting GLB into a local glTF viewer or TRELLIS Studio. In the face study select **Face Articulation** and inspect the blink near 0.9 s, gaze near 1.4 s, wink near 2.9 s, and lip poses around 3.9–5.4 s.

## Gates and evidence

| Check | Production target | Latest verified study |
| --- | --- | --- |
| Runtime mesh | One skinned mesh, 20,760–26,994 triangles | One mesh, 26,878 triangles |
| Editable geometry | 10,380–13,497 quads with deformation-ready edge flow | Paired copy has 8,045 quads and 10,788 triangular faces. Its runtime triangulation is unchanged. |
| Body rig | 52 weighted joints including fingers | 52 weighted joints, 30 finger joints |
| Face | 24 controls with usable articulation | 24 active shape keys, including separate gaze and blink controls, with 576 eyelid quads |
| Material and maps | One material with embedded 2K base color, normal and metallic-roughness maps | All three maps packed into one material |
| Motion | Preserve approved timing and poses, check contact and hand deformation | Three body clips and two facial clips survived pairing without channel drift. Checked 195 body frames and 145 samples of the face action. |

The paired-mesh study preserves the original positions, UVs, joint weights, position morphs, and texture pixels. Blender re-encoded normals with less than 0.463° of maximum angular change. Pairing helped editability and preserved motion. It left irregular edge flow, inherited seams, and mixed topology. Further improvement calls for targeted retopology instead of looser pairing. Jaw corners and brow transitions still need hand finishing, and the speech shapes still need evaluation against dialogue.

Keep private references and licensed or evaluation asset outputs outside Git. Asset licenses and upstream tool terms are separate from this project’s workflow code. Record provenance for any asset you intend to distribute.
