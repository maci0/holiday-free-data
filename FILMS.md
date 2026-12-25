# Film scenes

The 43 game takes are built from code, scanned CC0 materials and simulated clothing, and rendered with Blender’s Cycles. This page covers the scenes, their tools and what the test frames showed. The [roadmap](ROADMAP.md#film-scenes-waiting-for-their-final-render) lists the steps left before the films replace the earlier renders in [art/cinema](art/cinema/).

## How a take is built

[cinema_shots.py](scripts/cinema_shots.py) holds the cut list, durations and frame rates. [cinema_render.py](scripts/cinema_render.py) maps each take to a set module, `scripts/cinema_<set>.py`. The module’s `setup(take)` builds the scene and returns `pose(q)`, which places everything for the moment `q` from 0 to 1.

- **Order:** a pose depends only on `q`, so frames can render in any order and on several machines.
- **Motion blur:** the renderer poses each frame at both ends of the open shutter. A cut inside a take belongs halfway between two frames.
- **Picture:** `grade()` in [cinema_look.py](scripts/cinema_look.py) sets exposure and white balance for every take.
- **Memory:** the renderer turns off the subdivision limit surface for triangle meshes and meshes of 5,000 faces or more. Three figures used 0.43 GB less without it.

| Shared kit | Modules |
| --- | --- |
| Sky, sun, camera, surfaces | [cinema_look](scripts/cinema_look.py), [cinema_clouds](scripts/cinema_clouds.py), [cinema_distance](scripts/cinema_distance.py) |
| People and acting | [cinema_people](scripts/cinema_people.py), [cinema_people_bake](scripts/cinema_people_bake.py), [cinema_staging](scripts/cinema_staging.py) |
| Clothes and hair | [cinema_wardrobe](scripts/cinema_wardrobe.py), [wardrobe_cloth](scripts/wardrobe_cloth.py), [wardrobe_hair](scripts/wardrobe_hair.py), [wardrobe_props](scripts/wardrobe_props.py) |
| Animals | [cinema_fauna](scripts/cinema_fauna.py), [fauna_core](scripts/fauna_core.py), [fauna_birds](scripts/fauna_birds.py), [fauna_fish](scripts/fauna_fish.py), [fauna_mammals](scripts/fauna_mammals.py), [fauna_small](scripts/fauna_small.py) |
| Sea, plants, island | [cinema_shore](scripts/cinema_shore.py), [cinema_flora](scripts/cinema_flora.py), [cinema_island](scripts/cinema_island.py), [bake_island](scripts/bake_island.py) |
| Buildings and rooms | [cinema_buildings](scripts/cinema_buildings.py), [cinema_masonry](scripts/cinema_masonry.py), [cinema_interiors](scripts/cinema_interiors.py), [cinema_shapes](scripts/cinema_shapes.py) |
| Vehicles and props | [cinema_craft](scripts/cinema_craft.py), [cinema_boats](scripts/cinema_boats.py), [cinema_cars](scripts/cinema_cars.py), [cinema_gear](scripts/cinema_gear.py), [cinema_prints](scripts/cinema_prints.py), [wildlife_props](scripts/wildlife_props.py) |
| Space and titles | [cinema_orbit](scripts/cinema_orbit.py), [orbit_corona](scripts/orbit_corona.py) |

Materials and scans are in [art/film-assets](art/film-assets/), with the source and licence of each file in the `SOURCES.md` of its folder.

## Render

Run these from the repository root. The first command renders two test frames at 432 pixels. The second renders a whole take and replaces its master, still and thumbnail.

```sh
blender -b --factory-startup --python-exit-code 1 --python scripts/cinema_render.py -- abfries .scratch/abfries --frames 0100,0328 --width 432 --samples 32
python3 scripts/render_cinema.py abfries
```

Each take renders with at most 128 samples unless its set asks for fewer, such as 24 for `stink`. `--samples` overrides both. The still renders at twice the width, so expect about four times the work of a frame, and more memory.

Most scenes can use a GPU through `--device OPTIX` or another Cycles backend. The new scenes have only been rendered on CPUs. CPU and GPU noise patterns can differ, so keep a take on one kind.

`solar`, `eclipse`, `corona`, `starlight` and `solar_title` use Open Shading Language. Render them on the CPU with the official Blender 5.3 build. The CachyOS package of 5.3.1 cannot read the shader’s inputs and stops with “did not compile, or lacks the inputs”.

## Check

The kit checks render little or nothing and stop with a nonzero status on failure. Each file’s header describes its options.

```sh
for kit in shore wardrobe look people flora craft; do
  blender -b --factory-startup --python-exit-code 1 --python "scripts/check_cinema_$kit.py" || break
done
blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_cuts.py -- lookout
blender -b --factory-startup --python-exit-code 1 --python scripts/check_cinema_jumps.py -- abgeld
uv run --no-project --with numpy python scripts/check_cinema_tone.py .scratch/abfries/0100.png --light day
```

[check_cinema_cuts.py](scripts/check_cinema_cuts.py) finds frames exposed across a cut, one take per run. [check_cinema_jumps.py](scripts/check_cinema_jumps.py) poses every frame of a take and lists heads, hands and feet that jump between two frames. [check_cinema_tone.py](scripts/check_cinema_tone.py) flags frames outside the brightness range for day, dim or night scenes. A flag needs a look at the picture: bright sand, white cloud or a lighter sea can miss a limit and still be right.

On 24 December 2026 all six kit checks passed on the combined sources, and on 25 December the people and wardrobe checks passed again after changes to the gaze. The jump check passes for all 33 takes with people.

## Takes

Times are the median of five full-size frames, posing included, on a virtual machine with 4 CPU cores. Peak memory is the highest of the five. The still renders at twice the width: one of `ableute` took 15 minutes and 6.7 GB.

| Take | Scene | Set | Frames | Time per frame | Peak memory |
| --- | --- | --- | ---: | ---: | ---: |
| `horizon` | Open sea, a plane far off | [journey](scripts/cinema_journey.py) | 144 at 25 fps | 153 s | 3.3 GB |
| `pilot` | The pilot in his open cockpit | [journey](scripts/cinema_journey.py) | 132 at 25 fps | 306 s | 3.5 GB |
| `approach` | The plane leaves a cloud | [journey](scripts/cinema_journey.py) | 138 at 25 fps | 365 s | 3.4 GB |
| `lookout` | The island through binoculars | [journey](scripts/cinema_journey.py) | 188 at 25 fps | 174 s | 3.8 GB |
| `bank` | A turn over the hotels and lagoon | [journey](scripts/cinema_journey.py) | 113 at 25 fps | 349 s | 4.0 GB |
| `beach` | Landing on the beach | [journey](scripts/cinema_journey.py) | 113 at 25 fps | 410 s | 4.3 GB |
| `arrival_title` | The pilot under the island sign | [journey](scripts/cinema_journey.py) | 200 at 25 fps | 305 s | 4.0 GB |
| `sunset` | The sun on the horizon | [dusk](scripts/cinema_dusk.py) | 75 at 15 fps | 149 s | 3.1 GB |
| `seabird` | A gull at sunset | [wildlife](scripts/cinema_wildlife.py) | 90 at 15 fps | 175 s | 3.3 GB |
| `headland` | A lighthouse after sunset | [lighthouse](scripts/cinema_lighthouse.py) | 98 at 15 fps | 256 s | 4.4 GB |
| `afterglow` | The lit island sign at dusk | [dusk](scripts/cinema_dusk.py) | 83 at 15 fps | 71 s | 2.8 GB |
| `solar` | The sun through a telescope | [eclipse](scripts/cinema_eclipse.py) | 135 at 15 fps | 46 s | 0.7 GB |
| `eclipse` | The moon covers the sun | [eclipse](scripts/cinema_eclipse.py) | 87 at 15 fps | 22 s | 0.7 GB |
| `corona` | Totality | [eclipse](scripts/cinema_eclipse.py) | 87 at 15 fps | 6 s | 0.7 GB |
| `starlight` | Sunset from orbit | [eclipse](scripts/cinema_eclipse.py) | 128 at 15 fps | 24 s | 0.8 GB |
| `solar_title` | The title above the Earth | [eclipse](scripts/cinema_eclipse.py) | 83 at 15 fps | 44 s | 1.7 GB |
| `haitauch` | A dive and a shark | [wildlife](scripts/cinema_wildlife.py) | 200 at 25 fps | 455 s | 4.0 GB |
| `miss` | The pageant winner | [pageant](scripts/cinema_pageant.py) | 150 at 25 fps | 264 s | 3.9 GB |
| `oel` | The soap gag on the palm road | [street](scripts/cinema_street.py) | 450 at 25 fps | 404 s | 3.8 GB |
| `piranhas` | Piranhas in the pool | [wildlife](scripts/cinema_wildlife.py) | 250 at 25 fps | 261 s | 4.1 GB |
| `pleite` | A man with a suitcase | [broke](scripts/cinema_broke.py) | 161 at 25 fps | 229 s | 3.8 GB |
| `ratten` | Rats at the hotel | [wildlife](scripts/cinema_wildlife.py) | 300 at 25 fps | 180 s | 4.1 GB |
| `saufbier` | Two builders and their beer | [jobsite](scripts/cinema_jobsite.py) | 250 at 25 fps | 207 s | 3.9 GB |
| `spreng` | The case left at door 18 | [intrigue](scripts/cinema_intrigue.py) | 350 at 25 fps | 118 s | 2.9 GB |
| `stink` | The smell behind the door | [stench](scripts/cinema_stench.py) | 250 at 25 fps | 150 s | 3.3 GB |
| `surfwm` | The windsurfing heat | [regatta](scripts/cinema_regatta.py) | 200 at 25 fps | 150 s | 3.7 GB |
| `tennis` | A rally on clay | [court](scripts/cinema_court.py) | 300 at 25 fps | 189 s | 3.8 GB |
| `tuschel` | A whispered tip in the alley | [intrigue](scripts/cinema_intrigue.py) | 450 at 25 fps | 310 s | 3.7 GB |
| `abbbonly` | Arrival at the guesthouse | [street](scripts/cinema_street.py) | 300 at 25 fps | 290 s | 3.5 GB |
| `abcamper` | The campsite island | [camp](scripts/cinema_camp.py) | 350 at 25 fps | 311 s | 4.5 GB |
| `abchalle` | The captain's council | [summit](scripts/cinema_summit.py) | 350 at 25 fps | 351 s | 4.5 GB |
| `abende` | The pilot's farewell | [journey](scripts/cinema_journey.py) | 425 at 25 fps | 384 s | 4.0 GB |
| `abfries` | The farmer and his cow | [idyll](scripts/cinema_idyll.py) | 350 at 25 fps | 240 s | 3.8 GB |
| `abgeld` | A pool of gold coins | [fortune](scripts/cinema_fortune.py) | 400 at 25 fps | 343 s | 3.9 GB |
| `abhurry` | The studio and the score chart | [summit](scripts/cinema_summit.py) | 250 at 25 fps | 135 s | 2.6 GB |
| `abking` | The crown on the crag | [summit](scripts/cinema_summit.py) | 350 at 25 fps | 314 s | 4.4 GB |
| `ableute` | Showing off on the beach | [strongman](scripts/cinema_strongman.py) | 400 at 25 fps | 249 s | 4.6 GB |
| `abluxus` | The boulevard drive | [street](scripts/cinema_street.py) | 400 at 25 fps | 414 s | 4.2 GB |
| `aboeko` | A nap under the palm | [idyll](scripts/cinema_idyll.py) | 316 at 25 fps | 385 s | 3.7 GB |
| `abpleite` | Empty pockets | [broke](scripts/cinema_broke.py) | 350 at 25 fps | 135 s | 3.9 GB |
| `abprwund` | The stone heads | [summit](scripts/cinema_summit.py) | 575 at 25 fps | 230 s | 4.5 GB |
| `abrente` | A reader on the porch | [idyll](scripts/cinema_idyll.py) | 450 at 25 fps | 257 s | 3.5 GB |
| `absurfer` | Three windsurfers | [regatta](scripts/cinema_regatta.py) | 250 at 25 fps | 134 s | 3.5 GB |

The 43 takes hold 10,721 frames, about 765 hours of work for one such machine. Suit shoulders are slightly round, and shirt sleeves are smoother than the rest of the shirt.
