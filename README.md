# Character Creator

Character Creator is a local Blender-to-GLB pipeline and the foundation for an original game-style character editor. The goal is to start with a high-quality rigged base, sculpt it with sliders, and customize hair, eye color, makeup, and skin tone without rebuilding the character for every choice.

The project draws on the depth of Cyberpunk 2077, the face sculpting of Bloodborne, and the preset-to-detail flow of Baldur’s Gate 3. The characters, interface, assets, and presentation will have their own design.

## Start here

- [Agent handoff](AGENTS.md) gives the current state, priorities, and verification workflow.
- [Asset pipeline](docs/asset-workflow.md) covers Blender setup, commands, and the evidence from the current studies.
- [Character editor design](docs/creator-design.md) covers interaction, asset boundaries, and the first playable milestone.
- [Recipe schema](docs/character-recipe.schema.json) and [example](docs/character-recipe.example.json) define how a character can be saved independently of the renderer.

## Current build

The pipeline exports a one-mesh, one-material character with three embedded 2K maps, 52 weighted joints, and 24 facial controls. The face study demonstrates independent gaze, full blinks, and jaw articulation. The paired-mesh study has 8,045 editable quads and preserves the facial and body animation data. The project still needs production retopology, reusable creator bases, and the player-facing editor.

This repository contains workflow code, documentation, and measured results. Character files, textures, captured reference artwork, model weights, and local build output stay in local storage. Bring assets you have rights to use and publish.
