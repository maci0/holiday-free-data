"""English overlay text and paths evidenced by the English executable."""
from construction_menu import build_menu_table
from content import ENGLISH_BUILDINGS, ORIGINAL_ENGLISH, RULES, TABLES
from finance_menu import finance_table
from info_box import info_box_table
from news_media import headlines

# The English CD has these spellings alongside the corrected bulletin paths.
SPEECH_ALIASES = {
    "SPRACHE1/beugeb9.wav": "SPRACHE1/NEUGEB9.WAV",
    "SPRACHE1/strum.wav": "SPRACHE1/sturm.wav",
    "SPRACHE1/strumvor.wav": "SPRACHE1/sturmvor.wav",
    "SPRACHE2/rudoof.wav": "SPRACHE2/RUFDOOF.WAV",
    "SPRACHE2/strum.wav": "SPRACHE2/STURM.WAV",
    "SPRACHE2/strumvor.wav": "SPRACHE2/STURMVOR.WAV",
    "SPRACHE3/rudoof.wav": "SPRACHE3/RUFDOOF.WAV",
    "SPRACHE3/strum.wav": "SPRACHE3/STURM.WAV",
    "SPRACHE3/strumvor.wav": "SPRACHE3/STURMVOR.WAV",
}

CAPTIONS = {
    **ORIGINAL_ENGLISH,
    "README": ["Holiday Free Data", "",
               "Launch HOLIDAYE.EXE from this directory to play the English edition.",
               "Choose New island for free play, or Challenges for a timed objective.",
               "Browse the replacement assets at",
               "https://maci0.github.io/holiday-free-data/"],
    "NACHRICH": headlines(True, ENGLISH_BUILDINGS),
}
# The seven track names belong to our scores.
CAPTIONS["OPTIONEN"] += ["Morning Ferry", "Last Boat", "Glasswater", "Strand Samba", "Headland", "Market Steps", "Cast Off"]
ECONOMY = TABLES["MODATYP"].copy()
ECONOMY[1] = "E"
# The pound sign stands before the amount, so the English windows have their own columns.
LAYOUTS = {"BAUMENU": build_menu_table(RULES["BAUMENU"], True), "GELDMENU": finance_table(True),
           "INFOBOX": info_box_table(True)}
