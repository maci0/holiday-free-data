# People assets

Everything here is derived from CC0 data and stays CC0. `scripts/cinema_people_bake.py` makes these files from the
unpacked sources below. The bake reads data files only and contains no source from those projects.

| File | Made from | Author | Page | Licence |
|---|---|---|---|---|
| `base.npz` topology, UVs, skeleton, skin weights | hm08 base mesh and default rig, MPFB 2.0.18 `src/mpfb/data` | MakeHuman team | https://github.com/makehumancommunity/mpfb2 | CC0 1.0 (`LICENSE.md` section C covers the bundled assets) |
| `base.npz` face shapes | Face units 01, Visemes 02 | Mika Suominen | https://static.makehumancommunity.org/assets/assetpacks/faceunits01.html, https://static.makehumancommunity.org/assets/assetpacks/visemes02.html | CC0 (marked per target in the pack file) |
| `base.npz` teeth and tongue | `teeth_base`, `tongue01` from MakeHuman system assets | MakeHuman team | https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html | CC0 |
| `cast.npz` rest positions | MPFB 2.0.18 body and face targets | MakeHuman team | https://github.com/makehumancommunity/mpfb2 | CC0 1.0 |
| `cast.npz` palm volume | `mindfront_hand_thenar_eminence`, `mindfront_hand_hypothenar` | Mindfront | https://static.makehumancommunity.org/assets/assetpacks/hands01.html | CC0 |
| `masks.jpg` | MPFB 2.0.18 region masks for lips, nails and ears | MakeHuman team | https://github.com/makehumancommunity/mpfb2 | CC0 1.0 |
| `skin_*`, `relief_*` for young, middleage and old | MakeHuman system assets skins | MakeHuman team | https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html | CC0 |
| `*_onlytheghosts_middle_aged_eurasian_female` | Skins 01 | OnlyTheGhosts | https://static.makehumancommunity.org/assets/assetpacks/skins01.html | CC0 |
| `*_onlytheghosts_old_eurasian_male`, `*_toigo_light_skin_male_freckles` | Skins 02 | OnlyTheGhosts, MargaretToigo | https://static.makehumancommunity.org/assets/assetpacks/skins02.html | CC0 |
| `props.blend` barrel | Barrel 03 | Serhii Khromov | https://polyhaven.com/a/barrel_03 | CC0 |
| `props.blend` cement bag | Cement Bag | PierreB3D | https://polyhaven.com/a/cement_bag | CC0 |
| `props.blend` toolbox | Metal Toolbox | Mateusz Sadek | https://polyhaven.com/a/metal_toolbox | CC0 |
| `props.blend` trowel | Trowel 01 | Satyaki Mandal | https://polyhaven.com/a/trowel_01 | CC0 |
| `props.blend` ladder | Wooden Ladder 02 | JN_3DPRINTINGNERD | https://polyhaven.com/a/wooden_ladder_02 | CC0 |

`props.blend` holds the 1K glTF downloads with their textures packed as WebP. Areas that clothes always cover are painted over with the surrounding skin. `relief_*` is the fine detail of the matching skin image, used as a height map. The people are invented mixes of the
source shapes and depict nobody.

## Licence check of the files themselves, 2026-12-23

- MakeHuman system assets: each `.mhmat` and `.mhclo` used here says "released as CC0".
- MPFB 2.0.18: `base.obj` and the default weights say CC0. The targets, rig and masks carry no text of their own and are
  covered by `LICENSE.md` section C.
- Face units 01 and Visemes 02: the pack file marks every target CC0. The publisher lists both packs as CC0 on
  https://static.makehumancommunity.org/assets/assetpacks/index.html.
- Skins 01, Skins 02 and Hands 01: the files used carry no licence text. The authors' entries on the pack pages say CC0.
- Rejected: `callharvey3d_midtoned_female` from Skins 01. Its page says CC0, its `.mhmat` says AGPLv3. It was committed in
  9a0fa5d1 and removed again; `young_caucasian_female2` from the system assets replaces it.
- Poly Haven props: no licence text in the files. Poly Haven releases all its assets as CC0, see https://polyhaven.com/license.
