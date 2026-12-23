"""Animals for the films. Units are metres, radians and seconds.

Every animal faces local +X with +Z up and hangs from `.root`, an empty you may move, turn and scale. Build
animals in setup and call their pose methods from pose(q). Poses rewrite vertices and depend only on their
arguments, so frames may render in any order and the motion blur of cinema_render works. Hide one with
`show(animal.root, False)`.

    from cinema_fauna import gull, Rat, Cow, crab, butterfly, piranha, shark, show

    bird = gull()                                   # 0.62 m long, 1.35 m span; songbird() is 0.13 m long
    rise = bird.fly(2.8*seconds, effort=1)          # phase counts wingbeats; glide=1 holds the wings out
    bird.root.location.z = height + rise
    bird.perch(look=(yaw, pitch), call=.8)          # standing; put root.z at bird.plan.stand above the ground

    rat = Rat("brown", seed=1)                      # coats: brown, grey, sable, russet; 0.24 m plus tail
    rat.run(path, travel, gallop=1, ground=height, clock=seconds)
    rat.stand(rear=1, sniff=1, look=(yaw, pitch), clock=seconds)

    cow = Cow()                                     # 1.45 m at the withers, collar and bell
    cow.pose(neck=(yaw, pitch), head=(yaw, pitch), jaw=0, grind=0, blink=0, ears=(right, left),
             tail=(swing, whip), breath=0, bell=0, lift={"left fore": .8})
    cow.lips(), cow.brow()                          # world points after a pose, for a feeding or stroking hand
    cow.walk(path, travel)                          # accepts the pose arguments too

    red = crab()                                    # 0.14 m across
    red.stand(seconds, raised=(right, left), open_=(right, left)); red.scuttle(path, travel, seconds=seconds)
    blue = butterfly()                              # 0.10 m span; the root is the point its feet stand on
    blue.pose(flap); blue.fly(seconds); blue.rest(seconds)

    fish = piranha(seed)                            # 0.24 m; reef_fish("tang") and reef_fish("butterfly") too
    fish.swim(tail_beats, power=1, turn=0, flap=0, gape=0, breath=0)
    hunter = shark()                                # 2.4 m; back 0.17 m and dorsal tip 0.43 m above the root
    hunter.swim(tail_beats, power=1, turn=0)

`path(distance)` returns (Vector position, heading) for a distance in metres and must accept values a little
below 0 and beyond the end. `ground(x, y)` returns a height, so rats and crabs climb steps. Feet stay fixed in
the world while they bear weight, whatever the speed. Positive yaw turns left and positive pitch lowers the nose.

Cost for each animal at the default hair counts: gull 45,000 strands, rat 42,000, cow 136,000, fish 12,000 vertices.
Pass `hairs=` to Rat or Cow to thin the coat of a distant one.
"""

from fauna_birds import Bird, gull, songbird
from fauna_core import show
from fauna_fish import Fish, Shark, piranha, reef_fish, shark
from fauna_mammals import Cow, Rat
from fauna_small import Butterfly, Crab, butterfly, crab

__all__ = ["Bird", "Butterfly", "Cow", "Crab", "Fish", "Rat", "Shark", "butterfly", "crab", "gull", "piranha", "reef_fish",
           "shark", "show", "songbird"]
