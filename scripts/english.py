"""English overlay text and paths evidenced by the English executable."""
from main_toolbar import ENGLISH_HINTS
from content import ACTIONS, CAPTIONS as GERMAN, TABLES

CLIPS = {
    "titel": "Morning on the Bay", "sunflow": "Sun Over the Reef",
    "abfries": "Light on the headland", "abcamper": "Tents in the dunes",
    "abbbonly": "Breakfast at the pier",
    "abprwund": "Word travels", "abhurry": "Before the tide turns",
    "abchalle": "The far shore",
}

CAPTIONS = {
    "AUKTION": ["Auction", "Back", "Place bid", "Leading bid", "Bidder", "Next round", "For sale",
                "Plot", "Sold", "No bid", "Confirm purchase", "Bidding closed"],
    "AUSWAHL": ["Build time", "Day", "Days", "Week", "Weeks", "Month", "Months", "Year", "Years"],
    "FEHLER": [
        f"{i:2d} {label}" for i,label in enumerate((
            "Choose a building site.", "This tile is occupied.", "The site is too small.",
            "The slope is too steep.", "The bay is too shallow.", "The site needs a road.",
            "Funds are too low.", "Move closer to shore.", "The site needs a utility connection.",
            "Ask the planning office.", "This business is closed.", "The site is outside the island.",
            "Choose a water tile.", "Choose a land tile.", "Limit reached.", "This site is reserved.",
            "The connection is blocked.", "The ground is uneven.", "Another operator owns this site.",
            "There is nothing to remove.", "The job is queued.", "A job is already underway.",
            "This area is closed.", "Choose a different direction.", "This site is already serviced.",
            "This strip is protected.", "Complete the selection.", "Move away from the edge.",
            "Permission is pending.", "Choose another site.", "Action cancelled."
        ),1)
    ],
    "MODATYP": ["Advertising","Harbor signs","Travel leaflet","Posters","Radio spot","Island post",
                "Pier festival","Travel fair","Bay magazine","Maintenance","No schedule","When idle",
                "Every season","Every six months","Every year","Immediately"],
    "MONATE": "January February March April May June July August September October November December".split(),
    "NACHRICH": ["Island Dispatch"] + [
        f"{headline} {i+1:02d}.*" for i in range(90)
        for headline in ("Situation update", "Report from the bay", "News from the pier")
    ],
    "NAMEN": ["Vacant land", "My business", "Alder", "Banks", "Cove", "Dune", "Ember",
              "Finch", "Gale", "Haven", "Ives", "Jade", "Keel", "Lane", "Marsh", "North",
              "Orchard", "Pike", "Reed", "Shale", "Tide", "Vale", "Wren", ""],
    "SABOTEXT": ["Title", "Sabotage", "Back", "Cancel", "Job", "Proceed"],
    "START": ["", "New island", "Cast off", "Color", "Rivals", "Count", "Free play",
              "Competition", "Challenges", "Terrain", "Profile", "High", "Flat",
              "Hilly", "Steep", "None", "One", "More", "Name", "", "Records",
              "Load", "", "Free play", "Harbor", "Player", "Rivals"],
    "SZENARIO": [
        "Pier trade", "Build a net worth of £50 million before 2017.",
        "Guest book", "Reach a total of 120,000 lodging guests across twelve accounting periods before 2017.",
        "Island crown", "Outlast every rival without going bankrupt before 2017.",
        "Reef view", "Attract 4,000 guests to premium lodgings before 2027.",
        "West wind", "Build a surf rental business with capacity for 4,000 before 2007.",
        "Still lagoon", "Reach an island rating above 70 and 12,000 guests across twelve accounting periods before 2017.",
        "Island challenges",
        "Headland light", "Leave exactly one land region with at least 42 tiles before 2016.",
        "Dune camp", "Attract 5,000 guests to campsites before 2011.",
        "Pier café", "Stay solvent until 2021.",
        "Word travels", "Operate nine qualifying businesses at 80% capacity or higher before 2026.",
        "Turning tide", "Stay solvent until 2001.",
        "The far shore", "Link a remote settlement to the port.",
    ],
    "UEBERMAP": ["Island overview", "Rotate"],
    "UMENU": ["Business directory","Name","Occupancy","Condition","Return","Sort",
              "Previous page","Next page","Show","All businesses","Close"],
    "WASNUN": ["Open map", "Create island", "Prepare game", "Survey coast"],
}
names = ("Beach House","Pier Kiosk","Garden Inn","Dune Cafe","Tour Office","Reef Pool",
         "Boat House","Sun Court","Market Hall","Bay Terrace","Water Works","Glasshouse",
         "North Pier","Lighthouse","Island Yard","Canal House")
buildings = [f"{name} {area}" for area in
             ("South","East","North","West","Port","Reef","Hill","Dunes") for name in names][:127]
buildings[:17] = ["Dune campsite", "Bay cabin", "Reef bungalow", "Ice cream kiosk", "Grill stall", "Pavilion café", "Tennis court", "Outdoor pool", "Grill pavilion", "Sports pavilion", "Marina hut", "Building plot", "Dune palm", "Harbor bungalow", "Harbor bungalow", "Garden cabin", "Garden cabin"]
CAPTIONS["HAUSNAME"] = [name[:20] for name in buildings] + ["***"] + [
    name for name in buildings] + ["***"]
ECONOMY = TABLES["MODATYP"].copy()
ECONOMY[1] = "A"
del names, buildings

CHALLENGES = CAPTIONS["SZENARIO"][0:12:2]
CAPTIONS["HIGHSCO2"] = CAPTIONS["SZENARIO"][13::2]
CAPTIONS["HIGHSCOR"] = ["Harbor records", "Close", "Remove entry", "Island challenges", *CHALLENGES,
                       "Rank", "Business", "Result", "Date", "New game", "Back"]
CAPTIONS["BAUMENU"] = [
    "Construction categories", "Holiday homes", "Hotels", "Dining", "Shops", "Sports",
    "Leisure", "Landscaping", "Paths", "Rentals", "Airfields", "Harbors",
    "Utilities", "Construction controls", "Price", "Build time", "Upkeep", "/ month",
    "Capacity", "Places", "Room rate", "Revenue", "Close", "Build",
]
CAPTIONS["SONSTIGE"] = ["Currency factor", "1"] + [
    line for i,label in enumerate((
        "Island works", "Leave the game?", "Return to port", "Exit", "Keep playing",
        "£", "Wind", "Load", "Save", "Condition", "Businesses", "Island map", "Options", "Save",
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
                 "Read reports aloud", "Speech level", "Game speed", "News", "Business",
                 "Competition", "Weather", "Events", "Map view", "Ownership", "Damage",
                 "Clear overlay", "Automation", "Show monthly statement", "Prompt for auctions",
                 "Context hints", "Animations", "Link difficulty", "Done", "Records", "Credits"],
})


actions = (
    ("Close pool","The lifeguard has reported a problem."),
    ("Spoil reputation","A false notice is up at the pier."),
    ("Block harbor","A delivery is blocking the entrance."),
    ("Inspect stockroom","An inspection is under way in the storeroom."),
    ("Halt construction","The planning office has put the work on hold."),
    ("Raise warning flag","The lookout has called swimmers back to shore."),
    ("Close beach","A cleaning crew is working along the shore."),
    ("Block access","The path to the landing is closed."),
    ("Suspend business","Staff are investigating an outage."),
)
CAPTIONS["SABOTAGE"] = ["Target", "Cost"] + [
    line for i,((title, description),(_,image,_)) in enumerate(zip(actions,ACTIONS,strict=True))
    for line in (title,image,description,"The job costs money.",str(900+250*i),
                 "".join(f"{v:5d}" for v in (i+1,i+2,-1,-1,-1,-1)))
]
CAPTIONS["INFOBOX"] = ["Business details"] + [
    line for label in (
        "", "", "", "Owner", "Value", "Upkeep", "Occupancy", "Usage", "Room rate",
        "Price", "Condition", "", "Elevation", "District", "Rating", "Revenue", "Land area",
    ) for line in (label, "")
] + [
    "", "Water", "Shallows", "Sand", "Grass", "Rock", "Meadow", "Scrub", "Woodland", "Uplands", "Coast",
    "", "", "", "", "Rate", "", "", "", "", "", "",
    "", "", "", "Buy", "-", "+", "Speed up", "Auction", "", "Close", "Mark", "Menu",
    "", "", "Hotel", "Cafe", "Pool", "Pier", "Garden", "Inn", "Tour", "Park", "Boat", "Kiosk",
]
assert len(CAPTIONS["INFOBOX"]) == len(GERMAN["INFOBOX"])
endings = ("Free play","Tutorial",*CHALLENGES,*CAPTIONS["HIGHSCO2"])
CAPTIONS["SCHLUSS"] = [
    "Season close", "Final statement", "You met the objective.", "The objective remains open.",
    "Score suspended.",
] + [f"{name}: objective met." for name in endings] + [
    f"{name}: season closed." for name in endings
] + ["Return","Cash","Visitors","Score","Report","Review","Next season","Close",
     "Back","Change island","End"]
