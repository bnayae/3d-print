# Third-party notices

Runtime dependencies of the `print3d` toolkit. All are used unmodified and
installed from PyPI; none is copyleft-licensed.

| Package  | Purpose                              | Licence                     |
|----------|--------------------------------------|-----------------------------|
| mcp      | Model Context Protocol server SDK    | MIT                         |
| httpx    | HTTP client for the printer API      | BSD-3-Clause                |
| numpy    | Numeric arrays for mesh processing   | BSD-3-Clause                |
| pillow   | Image handling (thumbnails)          | MIT-CMU (HPND)              |
| trimesh  | Mesh loading and analysis            | MIT                         |
| networkx | Scene graphs when trimesh reads 3MF  | BSD-3-Clause                |
| lxml     | XML parsing when trimesh reads 3MF   | BSD-3-Clause                |

Transitive dependencies are checked by `toolkit/scripts/check_licenses.py`,
which fails on GPL/AGPL and lists LGPL and unknown licences.

Loaded by the 3D viewer page at view time (not shipped in this repo):

| Package | Purpose | Licence |
|---------|---------|---------|
| three.js r128 (three@0.128.0) | 3D rendering and orbit controls in `viewer_page.html`, from jsDelivr with Subresource Integrity | MIT |
