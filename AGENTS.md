# Agent handoff

Read [the editor design](docs/creator-design.md) and [the asset workflow](docs/asset-workflow.md) before choosing a task. The project is an original character creator, with an offline asset build and a runtime for assembling and previewing characters.

## Current priority

1. Build the first reusable neutral base from an owned or approved sculpt. Finish edge flow around the eyes, lips, shoulders, elbows, hips, knees and hands. Preserve the 52-joint body contract and ship a repeatable facial animation test.
2. Author a few high-impact identity morphs on that base. Verify neutral, both ranges, and the combined extremes under the same blink, gaze, speech, and walk clips. Keep identity targets and performance targets separately named.
3. Build one playable editor slice. Load one base, three face sliders, two hair options, eye and skin colors, and one makeup option. Support orbit and close-up, undo/reset, and recipe save/load. Use original art and UI.

Use the verified study as a technical benchmark. Its orbital and jaw work is calibrated to one mesh, and the current partial quad conversion still falls below the full editable target. Keep changes on a copy until reimport and playback have passed.

## Working in this repo

- `pipeline/build.py` packs and validates a Blender character. The facial scripts build and check the calibrated face study. The topology scripts conservatively pair triangles and compare the output against the unpaired version.
- Assets belong in `local-assets/` or another explicitly supplied path. Keep asset results, temporary files, vendor packs, credentials, and personal paths out of commits.
- Preserve stable IDs in the recipe and catalog. Keep the recipe, controls, rendering, and asset authoring separate. Coordinate changes to target names, bind pose, or base topology with the asset and runtime consumers.
- Record the input and output versions, relevant measurements, and any failed visual gate. Review front and three-quarter views, articulation, hands, planted feet, and any specific region affected by the work. A numeric pass earns a review build. Production approval also requires visual review.
- Run the documented command for the affected stage from the repo, using explicit paths. Validate any changed schema examples and links. If a needed asset is unavailable, identify the missing file and report which checks ran.
