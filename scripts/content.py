"""German strings and rules: the original game's rows from data/, plus our bulletins, tracks and layouts."""
import json
from pathlib import Path

from animation_art import animation_tables
from building_art import footprint_rows, palm_positions
from construction_menu import build_menu_table
from finance_menu import finance_table, statement_table
from info_box import info_box_table
from news_media import NEWS_MEDIA, headlines
from overview_menu import overview_table
from terrain_art import terrain_tables

DATA = Path(__file__).resolve().parents[1] / "data"
RULES: dict[str, list[str]] = json.loads((DATA / "rules.json").read_text())
CAPTIONS: dict[str, list[str]] = json.loads((DATA / "text-german.json").read_text())
ORIGINAL_ENGLISH: dict[str, list[str]] = json.loads((DATA / "text-english.json").read_text())

BUILDINGS = CAPTIONS["HAUSNAME"][128:255]
ENGLISH_BUILDINGS = ORIGINAL_ENGLISH["HAUSNAME"][128:255]

CAPTIONS["NACHRICH"] = headlines(False, BUILDINGS)
# The seven track names belong to our scores.
CAPTIONS["OPTIONEN"] += ["Morgenfähre", "Letzte Fähre", "Glaswasser", "Strandsamba", "Am Kap", "Markttanz", "Auslaufen"]

TABLES: dict[str, list[str]] = {name: rows for name, rows in RULES.items() if "/" not in name}
TABLES.update(NEWS_MEDIA)
TABLES["HAUSNR"] = footprint_rows()
TABLES.update(terrain_tables())
TABLES["SOUNDDAT"] = ["brandung", "moew2", "hupe"]
TABLES.update(animation_tables())
TABLES["BAUMENU"] = build_menu_table(RULES["BAUMENU"])
TABLES["UEBERMAP"] = overview_table()
TABLES["INFOBOX"] = info_box_table()
TABLES["GELDMENU"] = finance_table()
TABLES["BILANZ"] = statement_table()
TABLES["PALMEPOS"] = ["".join(f"{value:5d}" for value in row) for row in palm_positions()] + [""]
