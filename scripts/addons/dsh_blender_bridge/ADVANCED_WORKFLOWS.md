# DSH Blender Advanced Modeling Workflows (0.3.0)

This release adds three workflow groups to the existing loopback-only bridge. The bridge remains allowlisted and executes Blender API operations on Blender's main thread.

## 1. Sculpt refinement and topology utilities

- \`sculpt_refine_mesh\`: voxel remesh, optional smooth relaxation, smooth shading.
- \`clean_mesh_topology\`: merge-by-distance, dissolve degenerate geometry and recalculate normals.
- \`add_multires_sculpt_levels\`: add Multiresolution levels for subsequent sculpting.

These are real Blender mesh operations, not automatic semantic sculpting. BigFish must still author the design and any detailed sculpt strokes. Facial anatomy, individual hair strands, garment folds and production retopology need dedicated AI geometry tools or artist-authored geometry; the current bridge does not invent those details automatically.

## 2. Character rigging, weight diagnostics and starter animation

- \`inspect_skin_weights\`: report unweighted vertices, vertices above an influence limit and non-normalized weights.
- \`repair_skin_weights\`: normalize existing weights and limit influences (default four). It does not invent missing weights.
- \`generate_starter_action\`: generate deterministic idle, wave or walk starter motion on an existing armature.
- \`preview_character_action\`: set the current frame to inspect the active action.

The existing \`create_basic_rig\` still creates a user/AI-defined skeleton and attempts Blender automatic weights. Inspect the result. Starter actions require meaningful bone names (for example arm/hand, leg/thigh/foot) and are not motion-capture-quality animation.

## 3. Procedural materials, UV packing and texture baking

- \`create_procedural_pbr_material\`: build a procedural Noise, Voronoi or Wave node material with a color ramp and bump.
- \`pack_uv_islands\`: create a Smart UV layout if absent, then pack islands.
- \`bake_pbr_texture\`: bake Diffuse, Normal, AO or Emit to a PNG at an explicit path, using Cycles.

This is procedural material generation, not neural image-to-texture generation. Texture baking requires a suitable material, UVs and a working Cycles bake setup. The operation writes a file to disk.

## Use from DSH

After updating the add-on and restarting Blender, the bridge \`GET /tools\` endpoint advertises the new allowlisted actions. The MCP wrapper must expose matching \`blender_*\` tools. The user must install/update the add-on and register the matching MCP server before BigFish can call them.

## Safety and verification

- The bridge remains bound to 127.0.0.1 and requires its configured bearer token.
- No arbitrary Python or shell execution is exposed.
- Use explicit output paths for baking and rendering.
- Run the repository smoke tests in the target Blender version. This source update has not yet been executed inside the user's Blender installation.
