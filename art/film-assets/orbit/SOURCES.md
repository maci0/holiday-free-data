# Sources

| File | Title | Author | Page | Licence |
|---|---|---|---|---|
| `Seshat.otf` | Seshat 0.100 | Sora Sagano, dot colon | https://dotcolon.net/fonts/seshat | "No Rights Reserved" on that page; listed as CC0 1.0 at https://www.fontsquirrel.com/license/seshat |
| `caribbean.jpg` | MODIS Terra corrected reflectance, true colour, 14 February 2016, 10 to 38 N, 84 to 64 W | NASA GIBS, part of ESDIS | https://www.earthdata.nasa.gov/gibs | CC0 1.0 for data from NASA-led missions unless marked otherwise: https://www.earthdata.nasa.gov/earth-observation-data/data-use-policy |
| `corona.png` | Coronal field lines | this project | `scripts/orbit_corona.py` | CC0 1.0, computed from random charges, no observations |

The satellite map is eight requests to `gibs.earthdata.nasa.gov/wms/epsg4326/best`, layer
`MODIS_Terra_CorrectedReflectance_TrueColor`, joined and resampled to 4096 x 5734. The
gap between satellite passes south of 15 N and east of 65 W is filled with the mirrored neighbouring picture. NASA asks for this
credit: "We acknowledge the use of imagery provided by services from NASA's Global Imagery Browse
Services (GIBS), part of NASA's Earth Science Data and Information System (ESDIS)."
The policy page refuses automated requests, so its CC0 statement was read from a search extract on
23 December 2026. The project owner confirmed on 26 December 2026 that NASA Earth data is free to use.

Licence text inside the files, checked 23 December 2026: the name and CFF tables of `Seshat.otf` say "No Rights
Reserved.". `caribbean.jpg` was made here from the service's pictures and carries no embedded notice.

Star positions, magnitudes and B-V colours in `scripts/shaders/orbital_sky.osl` are rounded facts for the
58 brightest entries; fainter stars are random draws from the observed magnitude counts.
