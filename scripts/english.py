"""English overlay text and paths evidenced by the English executable."""
from main_toolbar import ENGLISH_HINTS
from news_media import AUCTION_LANDMARKS, headlines
from airfield_art import AIRFIELD_TIERS
from building_art import HARBOR_KINDS, SURF_RENTAL, TERRACE_HOTEL
from content import ACTIONS, CAPTIONS as GERMAN, STATUS_MESSAGES, TABLES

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
    "AUSWAHL": ["Build time", "Day", "Days", "Week", "Weeks", "Month", "Months", "Year", "Years"],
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
        "The far shore", "On every island, host over half its lodging capacity before 2026.",
    ],
    "UEBERMAP": ["Map", "Island overview"],
    "UMENU": ["Business directory","Name","Booked","Condition","Profit","Sort",
              "Rate","£","Show","Repair","Locate"],
    "WASNUN": ["Open map", "Create island", "Prepare game", "Survey coast"],
}
names = ("Beach House","Pier Kiosk","Garden Inn","Dune Cafe","Tour Office","Reef Pool",
         "Boat House","Sun Court","Market Hall","Bay Terrace","Water Works","Glasshouse",
         "North Pier","Lighthouse","Island Yard","Canal House")
buildings = [f"{name} {area}" for area in
             ("South","East","North","West","Port","Reef","Hill","Dunes") for name in names][:127]
buildings[:17] = ["Dune campsite", "Bay cabin", "Reef bungalow", "Ice cream kiosk", "Grill stall", "Pavilion café", "Tennis court", "Outdoor pool", "Grill pavilion", "Sports pavilion", "Marina hut", 'River bridge', "Dune palm", "Harbor bungalow", "Harbor bungalow", "Garden cabin", "Garden cabin"]
buildings[52] = "Sea bridge"
buildings[TERRACE_HOTEL] = "Terrace hotel"
buildings[SURF_RENTAL] = "Surf rental"
buildings[58], buildings[64], buildings[65] = ('Beach court', 'Resort pool', 'Sports complex')
buildings[19], buildings[20], buildings[25], buildings[61], buildings[71] = ('Dune café', 'Fish bar', 'Bay terrace', 'Glasshouse bistro', 'Delicatessen')
buildings[21], buildings[22], buildings[57], buildings[59], buildings[63] = ('Souvenir stall', 'Bakery', 'Beachwear shop', 'Produce stand', 'Market hall')
buildings[23], buildings[24], buildings[34], buildings[72], buildings[73], buildings[74], buildings[75] = ('Garden gazebo', 'Beach playground', 'Beach bandstand', 'Botanical garden', 'Seaside carousel', 'Amphitheatre', 'Maritime museum')
buildings[76], buildings[77], buildings[78], buildings[79], buildings[80], buildings[87] = ('Flowerbed', 'Fountain court', 'Palm grove', 'Flower park', 'Pond garden', 'Lookout deck')
for (_, _, kinds), label in zip(AIRFIELD_TIERS, ('Island runway', 'Coastal airfield', 'Hangar airfield', 'Regional airport', 'Island airport hub', 'Overseas airport'), strict=True):
    for kind in kinds:
        buildings[kind] = label
for kind in HARBOR_KINDS:
    buildings[kind] = "Ferry pier"
for kind, (_, _, english_name) in AUCTION_LANDMARKS.items():
    buildings[kind] = english_name
CAPTIONS["HAUSNAME"] = [name[:20] for name in buildings] + ["***"] + [
    name for name in buildings] + ["***"]
ECONOMY = TABLES["MODATYP"].copy()
ECONOMY[1] = "A"
CAPTIONS["NACHRICH"] = headlines(True, buildings)
del names, buildings

CHALLENGES = CAPTIONS["SZENARIO"][0:12:2]
CAPTIONS["HIGHSCO2"] = CAPTIONS["SZENARIO"][13::2]
CAPTIONS["HIGHSCOR"] = ["Harbor records", "Close", "Remove entry", "Island challenges", *CHALLENGES,
                       "Free play", "Rank", "Business", "Date", "Score", "Net worth"]
CAPTIONS["BAUMENU"] = [
    "Construction categories", "Holiday homes", "Hotels", "Dining", "Shops", "Sports",
    "Leisure", "Landscaping", "Paths", "Rentals", "Airfields", "Harbors",
    "Utilities", "Construction controls", "Price", "Time", "Upkeep", "/ month",
    "Capacity", "Places", "Rate", "Revenue", "Close", "Build",
]
CAPTIONS["SONSTIGE"] = ["Currency factor", "1"] + [
    line for i,label in enumerate((
        "Island works", "Leave the game?", "Return to port", "OK", "Cancel",
        "£", "Saved games", "Load", "Save", "New game", "Exit", "Island map", "Options", "Close",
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
    "HAUPTSCH": [line for i,text in enumerate(("Island works", "Close the harbor?", "Exit",
                                                "Keep playing", "New game", "Load", "Save"))
                 for line in (f"Field {i+1} =", text)],
    "OPTIONEN": ["Settings", "Enable music", "Music level", "Enable effects", "Effects level",
                 "Read reports", "Speech level", "Game speed", "News", "Business",
                 "Competition", "Weather", "Events", "Map view", "Ownership", "Damage",
                 "Clear overlay", "Automation", "Monthly report", "Auction prompts",
                 "Context hints", "Animations", "Link difficulty", "Done", "Records", "Credits",
                 "Morning Ferry", "Last Boat", "Glasswater", "Strand Samba", "Headland", "Market Steps", "Cast Off"],
})


actions = (
    ("Close pool","The lifeguard has reported a problem."),
    ("Spread rumors","A false notice is up at the pier."),
    ("Block harbor","A delivery is blocking the entrance."),
    ("Stock check","An inspection is under way in the storeroom."),
    ("Stop building","The planning office has put the work on hold."),
    ("Warning flag","The lookout has called swimmers back to shore."),
    ("Close beach","A cleaning crew is working along the shore."),
    ("Block access","The path to the landing is closed."),
    ("Cause outage","Staff are investigating an outage."),
)
CAPTIONS["SABOTAGE"] = ["Target", "Cost"] + [
    line for i,((title, description),(_,image,_)) in enumerate(zip(actions,ACTIONS,strict=True))
    for line in (title,image,description,"The job costs money.",str(900+250*i),
                 "".join(f"{v:5d}" for v in (i+1,i+2,-1,-1,-1,-1)))
]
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
