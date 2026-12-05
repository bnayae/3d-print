# Upstreams

Every open-source project we take code or ideas from, with the version we are on. The policy is in `CLAUDE.md` ("Owning the code"). The scheduled review compares each pinned SHA with upstream HEAD.

Status: **candidate** (evaluated, nothing taken yet) · **adopted** (we use it) · **rejected** (looked, decided no; kept so we don't re-evaluate).

Last full check: 2026-11-25

## Permissive: code may be used

| Project | License | Pinned (tag @ sha) | Use | Status | What it gives us / watch for |
| --- | --- | --- | --- | --- | --- |
| [mrdoob/three.js](https://github.com/mrdoob/three.js) | MIT | r128 (npm three@0.128.0) @ 3a5058266c4c | dependency (CDN, SRI-pinned) | adopted (viewer) | 3D viewer page (`toolkit/src/print3d/viewer_page.html`): `three.min.js` + `examples/js/controls/OrbitControls.js` from jsDelivr with sha384 integrity. Not vendored. Watch for: the non-module `examples/js` builds were removed in r160, so upgrading means moving to ES modules. |
| [charmbracelet/vhs](https://github.com/charmbracelet/vhs) | MIT | version: pin when first rendered | dev tool | candidate | Scripts the demo GIF in `docs/media/demo.tape`. Dev tool only, never a dependency of the plugin. |
| [morluto/rea](https://github.com/morluto/rea) | MIT | rea-agents-6.10.1 @ ca7fdb32454c | idea / dev tool | candidate | Reverse-engineering MCP. A dev-time tool for studying Orca-Flashforge's AD5X send flow and package format. Not shipped in the plugin. |
| [flashforge-python-api](https://pypi.org/project/flashforge-python-api/) (GhostTypes/ff-5mp-api-py) | MIT | 1.6.0 (PyPI) | dependency or ported | candidate | AD5X HTTP and TCP client, IFS `materialMappings` (base64 JSON), parsing 3MF before upload. The GitHub repo returned 404 on 2026-11-25, so track PyPI. Watch for: AD5X firmware 3.x changes, upload header changes. |
| [elalish/manifold](https://github.com/elalish/manifold) | Apache-2.0 | v3.5.5 @ 0bafcc9e2411 | dependency | adopted (keychain) | Robust mesh booleans. Already used by the trident keychain design. Watch for: Python binding changes. |
| [mikedh/trimesh](https://github.com/mikedh/trimesh) | MIT | 5.2.2 @ 28802bd988de | dependency | candidate | Load, repair and measure STL/3MF, check bed fit, orient, cross-sections. |
| [SolidCraft](https://solidcraft.io) (Tangency Labs) | MIT and Apache-2.0 (as shipped in the app, `Contents/Resources/Licenses`) | 0.55.0 @ 021f71592a29 (checked 2026-12-05) | external program | adopted (design tool) | The default design tool, driven through its own MCP server (`solidcraft-cli mcp`, launched by `print3d.solidcraft`). No code taken; its agent guides are read at run time with `skill_reference`. Watch for: a printer connection or slicer of its own; changes to `body.print_face`, `file.export_stl` or `material.*`; MCP file-path rules (`--allow-path`); guide changes. |
| [gumyr/build123d](https://github.com/gumyr/build123d) | Apache-2.0 | v0.13.0 @ 0a3c9748ad6f | dependency | candidate | Parametric CAD for the design helper. |
| [pzfreo/build123d-mcp](https://github.com/pzfreo/build123d-mcp) | Apache-2.0 | v0.3.91 @ a86c963e6191 | idea or ported | candidate | Step-by-step "build, measure, then export" loop for CAD. |
| [earthtojake/text-to-cad](https://github.com/earthtojake/text-to-cad) | MIT | v0.11.17 @ a35df3f4ab8a | idea or ported | candidate | Skill layout for CAD design, STEP/STL/3MF export, a slicing skill. |
| [GridSpace/grid-apps](https://github.com/GridSpace/grid-apps) (Kiri:Moto) | MIT | 4.7.3 @ d138275bbe9d | candidate native slicer | candidate | The only full **permissive** FDM slicer found (JavaScript, runs in a browser or Node). Could remove the OrcaSlicer dependency. Watch for: multi-extruder and purge tower support, print quality versus Orca. |
| [xyz-tools/gcode-preview](https://github.com/xyz-tools/gcode-preview) | MIT | v2.18.0 @ 5eaa6d025d4c | dependency | candidate | three.js G-code preview (layers, colours per tool) for the viewer. |
| [modelcontextprotocol/ext-apps](https://github.com/modelcontextprotocol/ext-apps) | Apache-2.0 / MIT (moving to Apache) | v2.1.0 @ ea3e9d0e624a | dependency | candidate | MCP Apps SDK, and the threejs-server example for an in-chat 3D viewer. |
| [mfish82/3D_Print_Optimizer](https://github.com/mfish82/3D_Print_Optimizer) | MIT | (no tags) @ 98be5c94ca8c | idea or ported | candidate | A skill that patches a 3MF's settings toward a goal (strength, speed, detail, finish). Mandatory audit of every setting category. Reads the **print log with failure history** before proposing settings. Asks to confirm the filament it detected. |
| [parhamdb/3d-print-skill](https://github.com/parhamdb/3d-print-skill) | MIT | (no tags) @ 5db249597e6f | idea or ported | candidate | A Claude plugin for parametric design and printing with CadQuery. |
| [jajmangold/constraint-kit](https://github.com/jajmangold/constraint-kit) | MIT | (no tags) @ 2ed27db4d8fa | idea | candidate | FDM anisotropy model with the weak axis along Z, and a `best_orientation` ranking by safety factor. |
| [kinnala/scikit-fem](https://github.com/kinnala/scikit-fem) | BSD-3-Clause | 12.0.2 @ 65cc476ff258 | dependency | candidate | Lightweight pure-Python FEA for the strength check. |
| [sfepy/sfepy](https://github.com/sfepy/sfepy) | BSD-3-Clause | (HEAD) @ 2dfd45e7f821 | dependency (fallback) | candidate | Heavier FEA alternative to scikit-fem. |
| [AyFait/SimsLayer](https://github.com/AyFait/SimsLayer) | MIT | (no tags) @ 38a5bdaa1526 | idea | candidate | FEA of 3D-printed parts, layer-aware. |
| [SourceBox-LLC/PrintMCP](https://github.com/SourceBox-LLC/PrintMCP) | Apache-2.0 | v0.3.0 @ fee17fb2615e | idea | candidate | Search, download, slice and print in one pipeline (Thingiverse + Cura + OctoPrint). |

## Copyleft: ideas and behaviour only, no code

| Project | License | Checked at | What we learn from it |
| --- | --- | --- | --- |
| [OrcaSlicer/OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) | AGPL-3.0 | 2026-11-25 | The slicer we call as an external CLI today. The 3MF project and package format. PR #12991 (AD5X IFS LAN send). |
| [FlashForge/Orca-Flashforge](https://github.com/FlashForge/Orca-Flashforge) | AGPL-3.0 | 2026-11-25 | FlashForge's **own** fork. The closest thing to an official reference for the AD5X send flow and `slice_info` layout. |
| [DMontgomery40/mcp-3D-printer-server](https://github.com/DMontgomery40/mcp-3D-printer-server) | GPL-2.0 | 2026-11-25 | Multi-printer tool surface, STL edit tools. |
| [codeofaxel/Kiln](https://github.com/codeofaxel/Kiln) | AGPL-3.0 | 2026-11-25 | Design version control (branch/merge/undo), multi-site model search. |
| CuraEngine, PrusaSlicer, Slic3r | AGPL-3.0 | 2026-11-25 | Other slicers. None of them is usable as code. |

## No license or non-commercial: ideas only

| Project | License | Checked at | Note |
| --- | --- | --- | --- |
| [Parallel-7/flashforge-api-docs](https://github.com/Parallel-7/flashforge-api-docs) | none | 2026-11-25 | The best AD5X protocol documentation (HTTP 8898, TCP 8899, IFS). Facts about a protocol aren't copyrightable, so read it, then write our own client. |
| [Parallel-7/FlashForgeWebUI](https://github.com/Parallel-7/FlashForgeWebUI) | none | 2026-11-25 | IFS slot UI ideas. |
| [noahchalifour/makerworld-mcp](https://github.com/noahchalifour/makerworld-mcp) | none | 2026-11-25 | Which MakerWorld endpoints exist. Downloads need a login. |
| [iancanderson/openscad-agent](https://github.com/iancanderson/openscad-agent) | none | 2026-11-25 | Write, preview, iterate, export loop. |
| [alex-mextner/3d-cli](https://github.com/alex-mextner/3d-cli) | none | 2026-11-25 (@ 6e2de8c92a59) | The most complete FDM-lifecycle design we found. Its strength plan has three levels: closed-form beams and snap-hook strain, then linear FEA, then an anisotropy knockdown (PLA Z ≈ 0.45). Every result carries a method label and its assumptions. Printability gates. A reference-photo match loop. **Ideas only.** |
| [flowful-ai/cad-skill](https://github.com/flowful-ai/cad-skill) | PolyForm Noncommercial | 2026-11-25 | Checking against the bed volume with JSON errors fed back to Claude. |
