# Creator design

## Player experience

Give players a good starting face and enough detail to make it their own. Start with a few recognizable presets and keep the preview live through the entire flow. Organize edits into **Base**, **Face**, **Hair**, **Color**, and **Makeup**, with access to subgroup reset and undo. The camera should orbit, pan, zoom, and snap between face and full-body framing. Use neutral lighting for judging skin and makeup and an optional gameplay lighting preset for checking readability. Let players preview a blink, speech beat, and idle without leaving the editor.

For the first browser slice, use TypeScript, Three.js and accessible DOM controls. Keep the asset pipeline renderer-independent so the same recipe and GLBs can be used in an eventual game integration. Choose original tab structure, visual language, text, and assets. The game references inform breadth, progressive disclosure, and posing options.

## Asset and state boundaries

| Piece | Authoring contract | Runtime behavior |
| --- | --- | --- |
| Base body | Owned or approved neutral sculpt, stable vertex order for morphs, 52-joint body rig | Select a base and its compatible option catalog |
| Face and body sliders | Signed ranges are authored as separate negative and positive targets when needed | Normalize the slider, clamp to the catalog range, and map each side to its named target |
| Performance | Separate facial targets and skinned animation | Blend with identity morphs and test their combined extremes |
| Hair and brows | Swappable meshes with stable attachment IDs and tested scalp coverage | Swap locally loaded models with compatibility filters and retain the last valid selection during a load |
| Eye color | Iris mask or parameterized iris material, keeping sclera and cornea neutral | Apply a color value to the iris only |
| Skin tone | Skin mask with lighting-neutral color and consistent treatment of lips, ears, and neck | Adjust tint or select an approved tone without changing normals or metalness |
| Makeup | Region masks for lips, cheeks, eyelids, and liner with defined layer order | Choose catalog IDs, colors, and opacity with stable blending |

Build identity and performance shapes on a common neutral topology. Correct combined extreme shapes when lids stop closing, teeth clip through lips, or apparel intersects. Author hair to a scalp fit and head attachment shared by compatible bases. Large silhouette changes can require another base or an explicitly supported outfit refit. Track each base revision in the recipe so a topology change can be migrated deliberately.

The finished base GLB targets one material and the shared 2K atlas. The editor may use masks or layers on that base and separate materials for accessories. Validate export and draw-call budgets once the target game and viewing distance are known.

## Data and implementation order

1. Create a versioned catalog of stable base, slider, and option IDs. Catalog records own defaults, ranges, compatible base revisions, GLB paths, target bindings, and any attachment IDs. Keep labels and asset paths out of saved recipes.
2. Store a JSON [recipe](character-recipe.schema.json) outside the renderer. Presets are recipes, and the viewport consumes the resulting state. Validate asset IDs against the selected catalog and migrate older recipe versions explicitly.
3. Deliver the narrow playable slice in [AGENTS.md](../AGENTS.md). Add additional hair, makeup layers, and body bases after the first one works through save, reload, and gameplay-style preview.

The [example recipe](character-recipe.example.json) uses illustrative catalog IDs. Apply omitted slider values from the catalog, interpret makeup order from the array, and enforce compatible IDs and one entry per makeup option during catalog validation. The schema validates the saved data shape.

## Acceptance for the first slice

- The same recipe reloads to the same appearance. Undo/reset and missing or incompatible asset handling work.
- Sliders are keyboard-operable. Orbit and zoom preserve the edited region, and controls stay usable on a narrow viewport.
- The character holds its silhouette in neutral and combined extremes. Eyes track, lids close, lips seal, hair remains attached, and displayed skin and makeup remain legible under both preview lighting setups.
- Preview animation and user edits compose without animation overwriting identity values. Test presets and combined extreme settings before widening the catalog.
