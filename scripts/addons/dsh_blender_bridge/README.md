# DSH Blender Control Bridge

This add-on exposes a **loopback-only** HTTP API for BigFish/DSH. It is intentionally separate from the BigFish Skill package: the add-on performs operations inside Blender, while the Skill describes the workflow and the MCP server exposes callable tools to DSH.

## Install

1. Install this folder as the add-on package `dsh_blender_bridge` (ZIP the folder, then use Blender Preferences → Add-ons/Extensions → Install from Disk).
2. Enable **DSH Blender Control Bridge**.
3. Open its Preferences and set a random token with at least 24 characters.
4. Click **Start DSH Bridge**.
5. Keep Blender running while DSH is controlling it.

The bridge listens only on `127.0.0.1`, default port `8765`. It does not expose a LAN or public endpoint.

## API

- `GET http://127.0.0.1:8765/health`
- `GET http://127.0.0.1:8765/tools`
- `POST http://127.0.0.1:8765/execute` with `Authorization: Bearer <token>` and JSON `{"action":"create_cube","params":{"size":2}}`

Supported actions: `inspect_scene`, `create_cube`, `create_uv_sphere`, `create_cylinder`, `set_active_material_color`, `set_active_transform`, `rename_active`, and `save_blend`.

All Blender API operations are queued and executed on Blender's main thread. The HTTP worker does not call `bpy` directly. Arbitrary Python execution, shell execution, remote binding, and unauthenticated mutations are not exposed.

## Security and limitations

- Use a unique local token and keep it private.
- Do not bind this service to `0.0.0.0` or forward the port.
- The first release is a safe foundation, not a complete autonomous character-modeling engine. Complex mesh editing, sculpting, rigging, animation, and rendering workflows will be added after this connection layer passes real Blender tests.
- The add-on must be enabled and the bridge started in Blender before DSH tools can operate.


## Development version 0.2

The bridge now also supports:
- Additional primitives: plane, cone, torus and Suzanne.
- Custom mesh construction from explicit vertex and face arrays, with 50,000-vertex/face limits.
- Object selection by exact name.
- Non-destructive bevel, subdivision, solidify, mirror, array, decimate and weighted-normal modifiers.
- Applying a named modifier, smooth shading, and Principled BSDF material setup.
- Transform keyframes, frame-range configuration and still rendering.

The bridge remains loopback-only and authenticated. Modifier application changes mesh data; render and save operations write to disk. Advanced sculpting, automatic retopology, UV generation, character rigging and complex animation are not yet included.


Additional 0.2.1 development actions:
- Smart UV Project unwrap for the active mesh.
- Basic armature generation from explicit bone definitions, with optional parent relationships and an attempt at Blender automatic weights.
- Named pose-bone transform keyframes.

The basic rig builder is not a guaranteed production auto-rigger. Automatic weights may fail on difficult topology; inspect the armature, weights and deformations manually before delivery.


## Run the Blender smoke test

From the repository root, with Blender installed and available on PATH:

```powershell
blender --background --python tests/blender_bridge_smoke_test.py
```

The test creates a temporary cube, assigns a PBR material, generates a UV layer, adds a bevel modifier, inserts a transform keyframe, inspects the scene, and saves a temporary `.blend` file. A successful run prints `DSH Blender bridge smoke test: PASS`. This test still needs to be run against the user's actual Blender build.


## Advanced workflows 0.3.0

See [ADVANCED_WORKFLOWS.md](ADVANCED_WORKFLOWS.md) for the new allowlisted operations:

- Sculpt preparation: voxel remesh, smoothing, merge-by-distance, degenerate cleanup, normal recalculation and Multiresolution levels.
- Character pipeline: skin-weight diagnostics, normalization/influence limiting, starter idle/wave/walk actions and frame preview.
- Materials: procedural Noise/Voronoi/Wave PBR nodes, UV island packing, and Cycles PNG baking for Diffuse, Normal, AO or Emit.

These are Blender-executed deterministic workflows. They do not claim neural semantic sculpting of faces/hair/clothing, automatic production retopology, missing-weight inference, motion-capture quality animation, or AI image texture generation. Run both smoke tests in the target Blender version before treating the release as verified.

```powershell
blender --background --python tests/blender_bridge_smoke_test.py
blender --background --python tests/advanced_workflows_smoke_test.py
```
