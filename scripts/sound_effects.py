"""Lengths of the game effects."""

SAMPLE_RATE = 48_000
# Seconds of each 48 kHz master in art/ and of both game exports.
EFFECT_SECONDS = {
    # Interface and money
    "butthi8b": .082, "buttmi8b": .092, "buttlo8b": .088, "clicla8b": .155, "auf8b": .474, "zu8b": .474,
    "aukha8b": .45, "newskurz": 1.5, "payedit2": 1., "klonga8b": .4, "strasb8b": .434,
    # Building sites and disasters
    "hammer": 1.367, "saege": 1.667, "kreisse": 1.5, "pressl": 1.623, "kranku": 1.604, "abris18b": 2.8,
    "crashku1": 1.9, "exploku1": 2., "exploku2": 3., "elektriz": 1.8, "klaerku": 1.66,
    # Venues
    "disco": 2.72, "putt": .16, "hole-in": 1.087,
    # Traffic
    "chikli8b": 1.1, "bike38b": 1.2, "brems8b": 1.5, "hupe": .7, "hupe3": .8, "nebel48b": 3., "fliegst2": 2.98,
    "hublop8b": 2.,
    # Shore and wildlife
    "brandung": 3., "duck8b": .28, "elefant": 1.9, "loewe8b": 2.1, "moew2": 3., "waal": 3.18,
}
# dB applied to the two field recordings on export. The other masters are already at game level.
WILDLIFE_GAIN = {"duck8b": -4, "moew2": -2}
