"""English overlay text and paths evidenced by the English executable."""
from main_toolbar import ENGLISH_HINTS
from news_media import headlines
from content import CAPTIONS as GERMAN, ENGLISH_BUILDINGS, SHORT_ENGLISH_BUILDINGS, STATUS_MESSAGES, TABLES, sabotage_rows

CLIPS = {
    "titel": "Morning on the Bay", "sunflow": "Sun Over the Reef",
    "abfries": "Light on the headland", "abcamper": "Tents in the dunes",
    "abbbonly": "Breakfast at the pier",
    "abprwund": "Word travels", "abhurry": "Before the tide turns",
    "abchalle": "The far shore",
}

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
    "README": ["Holiday Free Data", "",
               "Launch HOLIDAYE.EXE from this directory to play the English edition.",
               "Choose New island for free play, or Challenges for a timed objective.",
               "Browse the replacement assets at",
               "https://maci0.github.io/holiday-free-data/"],
    "AUKTION": ["Auction", "Leave", "Place bid", "Leading bid", "Bidder", "Going once", "Going twice",
                "Sold", "Opening bid", "wins the lot", "Auction house", "Start"],
    "AUSWAHL": ["Build time", "day", "days", "week", "weeks", "month", "months", "year", "years"],
    "FEHLER": [f"{i:2d} {english}" for i, (_, english) in enumerate(STATUS_MESSAGES, 1)],
    "MODATYP": ["Advertising","Harbor signs","Travel leaflet","Posters","Radio spot","Island post",
                "Pier festival","Travel fair","Bay magazine","Maintenance","No schedule","When idle",
                "Every season","Every six months","Every year","Immediately"],
    "MONATE": "January February March April May June July August September October November December".split(),
    "NAMEN": ["Vacant land", "My business", "Alder", "Banks", "Cove", "Dune", "Ember",
              "Finch", "Gale", "Haven", "Ives", "Jade", "Keel", "Lane", "Marsh", "North",
              "Orchard", "Pike", "Reed", "Shale", "Tide", "Vale", "Wren", ""],
    "SABOTEXT": ["Title", "Sabotage", "Back", "Cancel", "Job", "Proceed"],
    "START": ["", "New island", "Cast off", "Color", "Rivals", "Island type", "Atoll",
              "Island chain", "One island", "Terrain", "Flat", "Rugged", "Land area",
              "Small", "Large", "Rivers", "None", "Many", "Name", "", "Records",
              "Load", "", "Free play", "Harbor", "Player", "Rivals"],
    "SZENARIO": [
        "Pier trade", "Build a net worth of £50 million before 2017.",
        "Guest book", "Reach a total of 120,000 lodging guests across twelve accounting periods before 2017.",
        "Island crown", "Outlast every rival without going bankrupt before 2017.",
        "Reef view", "Attract 4,000 guests to premium lodgings before 2027.",
        "West wind", "Serve 4,000 surf-rental customers by the January 2007 review.",
        "Still lagoon", "Reach an island rating above 70 and 12,000 guests across twelve accounting periods before 2017.",
        "Island challenges",
        "The headland", "Leave exactly one land region with at least 42 tiles before 2016.",
        "Dune camp", "Host 5,000 campers at the January review by 2011.",
        "Pier café", "Stay solvent until 2021.",
        "Word travels", "Win landmarks at auction. Run nine at 80% capacity before 2026.",
        "Turning tide", "Stay solvent until 2001.",
        "The far shore", "Host over half the lodging guests on each island before 2026.",
    ],
    "UEBERMAP": ["Map", "Island overview"],
    "UMENU": ["Business directory","Name","Booked","Condition","Profit","Sort",
              "Rate","£","Show","Repair","Locate"],
    "WASNUN": ["Open map", "Create island", "Prepare game", "Survey coast"],
}
CAPTIONS["HAUSNAME"] = [*SHORT_ENGLISH_BUILDINGS, "***", *ENGLISH_BUILDINGS, "***"]
ECONOMY = TABLES["MODATYP"].copy()
ECONOMY[1] = "A"
CAPTIONS["NACHRICH"] = headlines(True, ENGLISH_BUILDINGS)

CHALLENGES = CAPTIONS["SZENARIO"][0:12:2]
CAPTIONS["HIGHSCO2"] = CAPTIONS["SZENARIO"][13::2]
CAPTIONS["HIGHSCOR"] = ["Harbor records", "Close", "Clear table", "Island challenges", *CHALLENGES,
                       "Free play", "Rank", "Business", "Date", "Score", "Net worth"]
CAPTIONS["BAUMENU"] = [
    "Construction categories", "Holiday homes", "Hotels", "Dining", "Shops", "Sports",
    "Leisure", "Landscaping", "Paths", "Rentals", "Airfields", "Harbors",
    "Utilities", "Construction controls", "Price", "Time", "Upkeep", "/ month",
    "Capacity", "places", "Rate", "Revenue", "Close", "Build",
]
CAPTIONS["SONSTIGE"] = ["Currency factor", "1"] + [
    line for i,label in enumerate((
        "Holiday Island", "Quit Holiday Island?", "End this session?", "OK", "Cancel",
        "£", "File menu", "Load", "Save", "New game", "Quit", "Island map", "Options", "Close",
        "Finances", "New game", "Build", "Rotate", "Finances", "News", "Help", "Business list",
        "Disaster cover", "Monthly premium", "Delete"
    )) for line in (f"Label {i+1}", label)
] + ["Hints"] + [
    f"{action} {item}" for action in ("Show", "Check", "Select", "Open", "Close")
    for item in ("map", "cash book", "harbor", "report", "planning office", "menu", "list")
]

CAPTIONS["SONSTIGE"][-35:-12] = ENGLISH_HINTS
CAPTIONS["SONSTIGE"][-4:] = ["Cash position", "Net worth", "Lodging guests", "Island rating"]

CAPTIONS.update({
    "GELDMENU": [
        "Finances", "Advertising", "Monthly ad costs", "Automatic maintenance", "Insurance",
        "Borrow", "Repay", "Previous period", "Current period", "Revenue",
        "Holiday homes", "Hotels", "Dining", "Other businesses", "Expenses",
        "Holiday homes", "Hotels", "Dining", "Other businesses", "Construction",
        "Advertising", "Interest", "Other", "Period total", "Balance",
        "Loan", "Close",
    ],
    "HAUPTSCH": [line for i,text in enumerate(("Holiday Island", "Quit Holiday Island?", "Quit",
                                                "Keep playing", "New game", "Load", "Save"))
                 for line in (f"Field {i+1} =", text)],
    "OPTIONEN": ["Options", "Music", "Volume:", "Sound", "Volume:",
                 "Speech", "Volume:", "Game speed:", "News", "Auctions",
                 "New properties", "Sabotage", "Congratulations", "Map view", "Owner", "Occupancy",
                 "Clear overlay", "Other", "Annual balance", "Auction prompts",
                 "Button help", "Animations", "Disasters", "OK", "Scores", "Credits",
                 "Morning Ferry", "Last Boat", "Glasswater", "Strand Samba", "Headland", "Market Steps", "Cast Off"],
})


CAPTIONS["SABOTAGE"] = ["Target", "Cost"] + sabotage_rows([
    ("Piranhas", "Piranhas chase swimmers ashore near the Bay cabin or Reef bungalow.", "Cabin or bungalow"),
    ("Evacuate", "Police cordon off the grounds. Guests must leave the building.", "Building"),
    ("Foul odor", "An awful smell drives the guests away.", "Building"),
    ("Shark alert", "A fin breaks the surface. The lifeguard raises the red flag.", "Open water"),
    ("Rats", "Guests check out when rats turn up in the storeroom.", "Building"),
    ("Close runway", "Flights stop while a crew cleans the runway.", "Airfield or airport"),
    ("Stop work", "The planning office halts construction, delaying the opening.", "Construction site"),
    ("Spread rumors", "A rumor spreads through the resort, hurting the local business.", "Building"),
    ("Roadblock", "A roadblock forces guests to turn back.", "Road or bridge"),
])
CAPTIONS["INFOBOX"] = ["Business details"] + [
    line for label in (
        "", "", "", "Owner", "Value", "Upkeep", "Occupancy", "Usage", "Room rate",
        "Price", "Condition", "", "Elevation", "District", "Rating", "Beds", "Land area",
    ) for line in (label, "")
] + [
    "", "Water", "Shallows", "Sand", "Grass", "Rock", "Meadow", "Scrub", "Woodland", "Uplands", "Coast",
    "", "", "", "", "Rate", "", "", "", "", "", "",
    "", "", "", "Repair", "", "", "Speed up", "Auction", "", "Close", "Mark", "Menu",
    "", "", "Hotel", "Cafe", "Pool", "Pier", "Garden", "Inn", "Tour", "Park", "Boat", "Kiosk",
]
assert len(CAPTIONS["INFOBOX"]) == len(GERMAN["INFOBOX"])
endings = ("Free play","Tutorial",*CHALLENGES,*CAPTIONS["HIGHSCO2"])
CAPTIONS["SCHLUSS"] = [
    "Season close", "Final statement", "You met the objective.", "The objective remains open.",
    "Score suspended.",
] + [f"{name}: objective met." for name in endings] + [
    f"{name}: season closed." for name in endings
] + ["Net worth:", "£", "Guests:", "in 12 months", "Score:", "",
     "Score saved.", "Continue", "Records", "Quit", "Main menu"]
