# Reuse for the 3D side: HDD dimensions, models, bpy, images and conversion

## TL;DR

- **Dimensions.** Take the drive envelope and hole table from SFF-8301 (147.00 × 101.60 mm, heights 17.80/26.10/42.00 mm, holes A4–A13) and the 6-32 UNC-2B thread from WD [2][3][4][5][9]. The 95 mm platter and 25 mm hole have no strong source, and nothing public sizes the clamp, magnets, arm or PCB: measure the demo drive once and commit the numbers.
- **Models.** Only Poly Haven is CC0 with redistribution allowed [21][22]; it covers a flathead screwdriver and a clock with hands [23][24]. Sketchfab has CC BY models of an HDD, Torx keys, a spudger, 120 mm fans and a mouse [25]–[29], with no real dimensions. Build the HDD, movement and Torx bits parametrically.
- **bpy.** No add-on needed: Blender's exporter writes custom properties to glTF `extras` [36][37], applies Draco [38], writes USDZ [39], and Cycles renders on CPU [40][41]. Published bpy scripts must be GPL-compatible [32].
- **Image.** No maintained CPU-only image fits. Copy the NYT recipe (official tarball plus X/GL libraries) [50][51] onto UBI 9, which has glibc 2.34 and the X and Mesa packages [43]–[46].
- **Post-processing.** glTF Transform (MIT) for Meshopt or Draco [57][58], with `join`/`flatten` off or `keepNamed` set, or part nodes merge [59][60]; glTF-Validator first [61]. USDZ stays in Blender; guc is the Linux fallback but drops animation [62][63].
- **Disassembly data.** Nothing open and permissive: MyFixit is iFixit-derived CC BY-NC-SA [68][69], and the Fusion 360-based sets are non-commercial [70][72]. Hand-write three StepGraph fixtures.

## Findings

### 1. HDD dimensions

SFF-8301 defines 3.5-inch drive dimensions [1]. Table 4-1 of a public Rev 1.6 copy (2010) gives length 147.00 mm max and width 101.60 mm [2]; heights 17.80, 26.10 or 42.00 mm max [3]; A4 95.25, A5 3.18, A6 44.45, A7 41.28 mm [4]; A8 28.50, A9 101.60, A10 6.35 mm [5]; and A13 76.20 mm, added in 2010 [6]. Drives have four to six bottom holes and two per side [7]; the A7 pair is mandatory [8]. The figure that maps A-numbers to features is an image, so feature names below are inference (A5 = (A3 − A4)/2 supports A4 as the lateral bottom-hole pitch). WD's 2018 white paper gives the thread, 6-32 UNC-2B [9], and notes that high-capacity drives use alternate bottom holes [10]. For the demo model a retailer lists 26.1 × 147 × 101.6 mm and 0.69 kg [11]; no WD datasheet could be fetched.

The size name refers to the platter diameter [12]. A substrate patent gives about 97 mm as the maximum 3.5-inch substrate diameter [13] and 1.27 mm as the usual aluminium thickness [14]. The 95 mm diameter and 25 mm hole in `docs/demo-project.md` appear only on an unsourced hobby page (unverified). No published sizes were found for the clamp, voice-coil magnets, head arm or PCB.

HDDs use Torx T8 [15]; T6 is 1.75 mm and T8 2.40 mm point to point [16]. A typical quartz movement has a 56 × 56 × 16 mm body and 36/51/55 mm hands [17], an M8 spindle [18], and takes dials up to about 6 mm [19]. For the fan backup, 120 mm is the most common size [20].

### 2. Ready-made models

Poly Haven assets are CC0 [21] and may be redistributed [22]. Its API lists a flathead "Screwdriver" [23] and a "Wall Clock" with hour, minute and second hands [24], offered as blend, FBX, glTF and USD (unverified: files API). It has no Torx driver, spudger, fan, mouse or HDD.

Sketchfab has downloadable CC BY models: "WD Green 1TB Hard Disk HDD" [25], a Torx and spline key set [26], a spudger [27], "120mm Computer Fans" [28] and a low-poly mouse [29]. CC BY permits a public repo with credit (inference). Downloads need a login (`06-3d-pipeline.md`), meshes may be fused (unverified), and the HDD model reproduces a branded product, which clashes with the no-trademark video rule (inference). No model of HDD internals with real dimensions was found.

Noctua's free STEP fan models (April 2026) are meant for integration and renders [30], with accurate outside dimensions and mounting points but altered blades [31]. No license text was found, so read dimensions from them but do not ship them (inference).

Unchecked: a Printables 3.5-inch HDD reference model is CC BY-SA (unverified: API only); GrabCAD's terms returned 403; BlenderKit's license page redirected elsewhere; Thingiverse was skipped; no Kenney or Quaternius pack matched (unverified).

### 3. bpy code

`export_scene.gltf(export_extras=True)` writes custom properties as glTF `extras` [36] on the matching object [37], so `part_id` and `access_path` can travel on each node beside `manifest.json` (inference). Object names becoming node names is unverified. The same call applies Draco [38], and `wm.usd_export` has a USDZ texture-downsampling option [39]. Thumbnail: `blender -b scene.blend -E CYCLES -f 1 -- --cycles-device CPU`; CPU is a valid device [40], Cycles flags follow `--` [41], and the render flag goes last [42]. Bolt Factory builds bolts with bit-type options [34] but is GPL-3.0-or-later [35]; a screw is a cylinder with a six-lobe recess, so write our own. Exported files are ours [33].

### 4. Container images

Blender needs glibc 2.28 or newer [43]; UBI 9 ships 2.34 [44]. UBI 9 AppStream carries libXxf86vm [45] and Mesa 25.2 DRI and EGL [46]; libXi, libXrender, libxkbcommon and libSM are in the same listing (unverified by quote), so EPEL is unnecessary (inference). OpenShift wants written paths owned by the root group and group-writable [47]; CRI-O adds the UID to `/etc/passwd` itself [48]. `HOME`, `BLENDER_USER_RESOURCES` and `TMPDIR` handling is in `06-3d-pipeline.md`.

NYT's rd-blender-docker last generated a CPU Dockerfile in October 2022, on Ubuntu 18.04 [49] (unmaintained); its tarball step [50] and library list [51] are worth copying. BlenderKit's image is current but sits on a VNC/XFCE desktop base [52][53] (805 MB per tag, unverified). HaiyiMei's targets CUDA GPUs and Blender 3.6 [54]. framefactory's bundles Node.js on Ubuntu 22.04 [55] (3.2 GB, unverified). A June 2026 forum post confirms the tarball runs in a slim image with a few X/GL libraries [56].

### 5. GLB post-processing and USDZ

glTF Transform (MIT [58]) compresses with Draco or Meshopt in one command [57]. Its `join` merges named meshes unless `keepNamed` is set (default false) [59], and `flatten` rewrites the hierarchy [60]; call `dedup`, `prune` and `meshopt` through the API instead of `optimize` (inference). glTF-Validator writes a JSON report [61]; run it before compression. For USDZ, Blender's exporter is already in the image [39]. guc (Apache-2.0) converts all but animation and skinning [62] and writes USDZ [63], but needs USD 24.08+ with MaterialX [64], and one user saw no textures on iOS [76]. `usd-core` ships only the core libraries [65], under the TOST license (unverified: PyPI JSON field). Apple's usdzconvert is retired [66]; gltf2usd is a proof of concept [67].

### 6. Disassembly-order data

MyFixit has 31,601 iFixit manuals, with step annotations only for Mac laptops [68], under CC BY-NC-SA 3.0 [69]. Fusion 360 Gallery allows non-commercial research only [70]; Assemble Them All has thousands of assemblies with motions [71] but inherits that license [72]. IKEA-Manual pairs 102 objects with assembly plans [73]; no license appears on its page. Yildiz et al. published an HDD disassembly taxonomy and dataset [74] (location not found); an April 2026 paper promises a synthetic HDD set [75]. Nothing suitable stores electronics part order under a permissive license.

## Reuse table

| Need | Asset or project | URL | License | Format | Real dims | How we use it | Risk |
|---|---|---|---|---|---|---|---|
| HDD outline, holes | SFF-8301; WD white paper | [1] PDF; https://support.wdc.com/images/kb/2579-771970-A03.pdf | spec | PDF | yes | parametric numbers | figure not in text |
| Platter | patent; calipers | https://patents.google.com/patent/US10593359 | n/a | text | partly | Ø ≤ 97, 1.27 thick | 95/25 mm unverified |
| HDD model | Sketchfab WD Green | https://sketchfab.com/3d-models/e9244f56e0724dd097570e29bae4b7c6 | CC BY | GLB (unverified) | no | reference only | trademark, fused |
| Screwdriver | Poly Haven Screwdriver | https://polyhaven.com/a/screwdriver | CC0 | glTF, blend, USD | yes (API) | handle and shaft, T8 tip added | flathead |
| Torx key | Sketchfab Torx set | https://sketchfab.com/3d-models/70544943d2ca40239fa4d3f35281f9ff | CC BY | GLB (unverified) | no | T8 L-key | credit |
| Spudger | Sketchfab "Spuder" | https://sketchfab.com/3d-models/21dff65c27e345f88da699fe75ab4267 | CC BY | GLB (unverified) | no | tool icon | quality unknown |
| Clock movement | nothing CC0 found; Rapid spec | https://rapidonline.com/trumotion-quartz-clock-movement-85-1430 | n/a | text | yes | parametric box, M8 spindle | kits vary |
| Clock hands | Poly Haven Wall Clock | https://polyhaven.com/a/wall_clock | CC0 | glTF, blend, USD | yes (API) | hands rescaled to 36/51/55 mm | may not separate |
| 120 mm fan | Sketchfab fans; Noctua STEP | https://sketchfab.com/3d-models/6c17bfc4a2a5438eb9996fb3c73e1a91 | CC BY; none stated | GLB; STEP | Noctua yes | mesh; Noctua for dims | Noctua not shippable |
| Mouse | Sketchfab low-poly mouse | https://sketchfab.com/3d-models/95eb7d0363bb4db79bd50168280ea1c7 | CC BY | GLB (unverified) | no | backup demo, rescaled | no parts |
| Bolts | Bolt Factory | https://extensions.blender.org/add-ons/boltfactory/ | GPL-3.0+ | add-on | yes | reference only | GPL |
| Export, thumbnail | Blender exporters, Cycles CPU | https://docs.blender.org/api/current/bpy.ops.export_scene.html | GPL (tool) | GLB, USDZ, PNG | n/a | worker | API drift |
| Image | NYT recipe on UBI 9 | https://github.com/nytimes/rd-blender-docker | Apache-2.0 | Dockerfile | n/a | UBI 9 + tarball | untested libs |
| Compression | glTF Transform | https://gltf-transform.dev | MIT | npm CLI/API | n/a | meshopt, names kept | join/flatten |
| Validation | glTF-Validator | https://github.com/KhronosGroup/glTF-Validator | Apache-2.0 | npm, CLI | n/a | CI gate | no Draco check |
| GLB→USDZ | guc | https://github.com/pablode/guc | Apache-2.0 | C++ CLI | n/a | fallback | no animation |
| Order data | MyFixit, Fusion 360, ATA, IKEA-Manual | https://github.com/rub-ksv/MyFixit-Dataset | NC or none | JSON, CAD | n/a | nothing suitable | license |

## Implications for e-waste

**Adopt.** Poly Haven Screwdriver and Wall Clock under `assets/` with a provenance file; Blender's own exporters with `extras` for part metadata; Cycles on CPU; the NYT tarball recipe on UBI 9 with group-0 permissions; glTF-Validator in CI.

**Adapt.** Replace the screwdriver's flat tip with a parametric T8 bit. Use the Sketchfab fan and mouse only for the backup demos, rescaled to measured sizes and credited in `ASSETS.md`. Call glTF Transform functions with `keepNamed`, not `optimize`.

**Avoid.** Vendoring Bolt Factory; MyFixit, Fusion 360 or Assemble Them All data; Noctua files in the repo; the branded Sketchfab HDD; guc unless Blender's USDZ fails on a real iPhone.

Parametric HDD table for the bpy worker (A-number feature names are inference; check on the drive):

| Part | Parameter | Default | Source |
|---|---|---|---|
| `base` | length × width | 147.0 × 101.6 mm | [2][11] |
| `base` + `lid` | height | 26.1 mm max | [3][11] |
| bottom holes | lateral pitch, edge inset | 95.25, 3.18 mm | [4] |
| bottom holes | lengthwise pitch | A7 41.28 (required); A6 44.45 or A13 76.20 | [4][6][8] |
| side holes | pitch, height, offset | 101.60, 6.35, 28.50 mm | [5] |
| all holes | thread | 6-32 UNC-2B | [9] |
| `platter_1` | Ø, hole, thickness | 95, 25 (unverified; Ø ≤ 97), 1.27 mm | [13][14] |
| `platter_clamp`, `vcm_magnets`, `head_arm`, `pcb`, `lid` | outline, thickness | measure | none found |
| screws | Torx | T8 2.40 mm, T6 1.75 mm | [15][16] |
| `clock_movement` | body, spindle, hands, dial | 56 × 56 × 16, M8, 36/51/55, ≤ 6 mm | [17][18][19] |

## Risks and open questions

- The A-number feature mapping is inferred; confirm on the demo drive.
- Platter, clamp and magnet sizes are unmeasured.
- Sketchfab formats, part separation and scale are unknown until downloaded.
- Blender requires GPL-compatible scripts [32]; check that the chosen license (MIT or Apache-2.0) suits Blender's GPL version (unverified).
- UBI listings change; pin package versions.
- guc texture loss on iOS [76] is one report; Blender's USDZ also needs a real-iPhone test.

## Sources

1. SFF-8301 Rev 1.6, abstract. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
2. SFF-8301, Table 4-1. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
3. SFF-8301, Table 4-1. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
4. SFF-8301, Table 4-1. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
5. SFF-8301, Table 4-1. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
6. SFF-8301, change history. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
7. SFF-8301, section 4.1. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
8. SFF-8301, section 4.1. https://git.applefritter.com/Macintosh-HW/Reference_Design_Library/raw/branch/main/3.5%20Hard%20Drive%2050-pin%20SCSI%20PCB/docs/references/SFF-8301-Specification-for-Form-Factor-of-3.5-Disk-Drives-v1.6-March-16-2010.pdf
9. WD, 3.5-inch mounting screw locations and depths (2018). https://support.wdc.com/images/kb/2579-771970-A03.pdf
10. WD white paper, section 4.1.1. https://support.wdc.com/images/kb/2579-771970-A03.pdf
11. WD5000AAKX specifications (DiscTech). https://www.disctech.com/Western-Digital-WD5000AAKX-SATA-Hard-Drive
12. List of disk drive form factors (Wikipedia). https://en.wikipedia.org/wiki/List_of_disk_drive_form_factors
13. US10593359B2 (Google Patents). https://patents.google.com/patent/US10593359
14. US10593359B2, background. https://patents.google.com/patent/US10593359
15. Torx (Wikipedia). https://en.wikipedia.org/wiki/Torx
16. Torx, sizes table. https://en.wikipedia.org/wiki/Torx
17. Trumotion quartz clock movement (Rapid). https://rapidonline.com/trumotion-quartz-clock-movement-85-1430
18. Trumotion movement, features. https://rapidonline.com/trumotion-quartz-clock-movement-85-1430
19. Trumotion movement, features. https://rapidonline.com/trumotion-quartz-clock-movement-85-1430
20. Computer fan (Wikipedia). https://en.wikipedia.org/wiki/Computer_fan
21. Poly Haven license. https://polyhaven.com/license
22. Poly Haven license. https://polyhaven.com/license
23. Poly Haven API, Screwdriver. https://api.polyhaven.com/info/screwdriver
24. Poly Haven API, Wall Clock. https://api.polyhaven.com/info/wall_clock
25. Sketchfab API, WD Green 1TB Hard Disk HDD. https://api.sketchfab.com/v3/models/e9244f56e0724dd097570e29bae4b7c6
26. Sketchfab API, Torx and Spline wrenches set. https://api.sketchfab.com/v3/models/70544943d2ca40239fa4d3f35281f9ff
27. Sketchfab API, Spuder. https://api.sketchfab.com/v3/models/21dff65c27e345f88da699fe75ab4267
28. Sketchfab API, 120mm Computer Fans. https://api.sketchfab.com/v3/models/6c17bfc4a2a5438eb9996fb3c73e1a91
29. Sketchfab API, Computer Mouse (low-poly). https://api.sketchfab.com/v3/models/95eb7d0363bb4db79bd50168280ea1c7
30. Noctua CAD models (The FPS Review, April 2026). https://www.thefpsreview.com/2026/04/29/noctua-releases-free-3d-cad-models-for-its-entire-fan-lineup/
31. The FPS Review, same article. https://www.thefpsreview.com/2026/04/29/noctua-releases-free-3d-cad-models-for-its-entire-fan-lineup/
32. Blender license. https://www.blender.org/about/license/
33. Blender license, "Your Artwork". https://www.blender.org/about/license/
34. Bolt Factory (Blender Extensions). https://extensions.blender.org/add-ons/boltfactory/
35. Bolt Factory, listing details. https://extensions.blender.org/add-ons/boltfactory/
36. bpy.ops.export_scene (Blender Python API). https://docs.blender.org/api/current/bpy.ops.export_scene.html
37. glTF 2.0 (Blender 5.2 Manual). https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html
38. bpy.ops.export_scene, Draco options. https://docs.blender.org/api/current/bpy.ops.export_scene.html
39. bpy.ops.wm, usd_export. https://docs.blender.org/api/current/bpy.ops.wm.html
40. Command Line Arguments (Blender Manual). https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
41. Command Line Arguments, Cycles options. https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
42. Rendering from the Command Line (Blender Manual). https://docs.blender.org/manual/en/latest/advanced/command_line/render.html
43. Requirements (blender.org). https://www.blender.org/download/requirements/
44. UBI 9 BaseOS packages, g. https://cdn-ubi.redhat.com/content/public/ubi/dist/ubi9/9/x86_64/baseos/os/Packages/g/
45. UBI 9 AppStream packages, l. https://cdn-ubi.redhat.com/content/public/ubi/dist/ubi9/9/x86_64/appstream/os/Packages/l/
46. UBI 9 AppStream packages, m. https://cdn-ubi.redhat.com/content/public/ubi/dist/ubi9/9/x86_64/appstream/os/Packages/m/
47. OpenShift image guidelines. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/images-create-guide-openshift.adoc
48. OpenShift image guidelines, /etc/passwd. https://raw.githubusercontent.com/openshift/openshift-docs/main/modules/images-create-guide-openshift.adoc
49. rd-blender-docker 3.3.1 CPU Dockerfile. https://raw.githubusercontent.com/nytimes/rd-blender-docker/master/dist/3.3.1-cpu-ubuntu18.04/Dockerfile
50. Same Dockerfile, install step. https://raw.githubusercontent.com/nytimes/rd-blender-docker/master/dist/3.3.1-cpu-ubuntu18.04/Dockerfile
51. Same Dockerfile, dependencies. https://raw.githubusercontent.com/nytimes/rd-blender-docker/master/dist/3.3.1-cpu-ubuntu18.04/Dockerfile
52. blenderkit/headless-blender (Docker Hub). https://hub.docker.com/r/blenderkit/headless-blender
53. blenderkit/headless-blender, base image. https://hub.docker.com/r/blenderkit/headless-blender
54. HaiyiMei/blender-docker-headless README. https://raw.githubusercontent.com/HaiyiMei/blender-docker-headless/main/README.md
55. framefactory/blender (Docker Hub). https://hub.docker.com/r/framefactory/blender
56. Run Blender in a Docker container (Blender Artists, June 2026). https://blenderartists.org/t/run-blender-in-a-docker-container/1643868
57. glTF Transform README. https://raw.githubusercontent.com/donmccurdy/glTF-Transform/main/README.md
58. glTF Transform README, license. https://raw.githubusercontent.com/donmccurdy/glTF-Transform/main/README.md
59. JoinOptions (glTF Transform). https://gltf-transform.dev/modules/functions/interfaces/JoinOptions
60. flatten (glTF Transform). https://gltf-transform.dev/modules/functions/functions/flatten
61. glTF-Validator README. https://raw.githubusercontent.com/KhronosGroup/glTF-Validator/main/README.md
62. guc README. https://raw.githubusercontent.com/pablode/guc/main/README.md
63. guc README, usage. https://raw.githubusercontent.com/pablode/guc/main/README.md
64. guc README, build. https://raw.githubusercontent.com/pablode/guc/main/README.md
65. usd-core (PyPI JSON). https://pypi.org/pypi/usd-core/json
66. usdzconvert discontinued? (AOUSD forum, July 2024). https://forum.aousd.org/t/obj-gltf-to-usdz-usdzconvert-discontinued/1648
67. kcoley/gltf2usd README. https://raw.githubusercontent.com/kcoley/gltf2usd/master/README.md
68. MyFixit-Dataset README. https://raw.githubusercontent.com/rub-ksv/MyFixit-Dataset/master/README.md
69. MyFixit-Dataset LICENSE. https://raw.githubusercontent.com/rub-ksv/MyFixit-Dataset/master/LICENSE
70. Fusion 360 Gallery Dataset license. https://raw.githubusercontent.com/AutodeskAILab/Fusion360GalleryDataset/master/LICENSE.md
71. Assemble Them All README. https://raw.githubusercontent.com/yunshengtian/Assemble-Them-All/main/README.md
72. Assemble Them All README, dataset note. https://raw.githubusercontent.com/yunshengtian/Assemble-Them-All/main/README.md
73. IKEA-Manual project page. https://cs.stanford.edu/~rcwang/projects/ikea_manual
74. Yildiz et al., hard drive disassembly (ROBOVIS 2020). https://www.scitepress.org/Papers/2020/100160
75. HDD disassembly vision pipeline (arXiv, 2026). https://arxiv.org/abs/2604.17231
76. AOUSD forum, guc reply. https://forum.aousd.org/t/obj-gltf-to-usdz-usdzconvert-discontinued/1648
