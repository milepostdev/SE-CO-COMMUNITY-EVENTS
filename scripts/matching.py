"""Decide whether two listings are the same event, even when they are worded differently."""
import difflib
import re

SYNONYMS = {"fest": "festival", "xmas": "christmas", "bbq": "barbecue", "commencement": "graduation", "grad": "graduation",
            "fourth": "4th", "independence": "4th", "vet": "veteran", "sr": "senior", "jr": "junior", "firework": "fireworks"}
# Words that say little about which event it is.
FILLER = set("a an and the of at in on for to with by from annual yearly event presents presented live performance ceremony "
             "high school hs colorado co county town city downtown".split())
# If only one of two names has one of these, they are probably two parts of a bigger event.
PARTS = set("parade rodeo dance race run walk 5k 10k fireworks breakfast lunch dinner supper sale auction bingo cards "
            "carnival derby tournament meeting market raffle tour workshop class movie game".split())
MEETS = {"wrestling", "track", "golf", "cross country"}
SCHOOL_NAMES = ["La Junta", "Rocky Ford", "Swink", "Manzanola", "Fowler", "Cheraw", "Las Animas", "McClave", "Lamar", "Holly",
                "Granada", "Wiley", "Springfield", "Walsh", "Eads", "Cheyenne Wells", "Kit Carson", "Crowley County", "Plainview"]


def same_name(text):
    """Loose form of a name, so Lion's Club and Lions Club count as one name."""
    words = re.sub(r"['\u2019]", "", text.lower())
    return " ".join(w.rstrip("s") for w in re.findall(r"[a-z0-9]+", words))


def team_key(name):
    low = name.lower()
    if re.search(r"campo|vilas|pritchett|south baca", low):
        return "south baca"
    college = re.search(r"college|\blcc\b|\bocc\b|\boc\b", low)
    if college:
        for place in ("lamar", "otero"):
            if place in low or (place == "lamar" and "lcc" in low) or (place == "otero" and re.search(r"\boc", low)):
                return place + " college"
    else:
        for school in SCHOOL_NAMES:  # drops mascots, rankings and High School
            if re.search(rf"\b{school.lower()}\b", low):
                return school.lower()
    low = re.sub(r"[(\[].*$|#\d+|\b(high school|hs|school)\b", " ", low)
    return same_name(low)


def teams_in(title):
    """'Eads @ Swink', 'Swink vs. Eads' -> the same pair, whichever way round."""
    text = re.sub(r"^[\w' ]*\b(basketball|volleyball|football|softball|baseball|soccer|wrestling|tennis|golf)\b\s*[:,-]?\s*", "", title, flags=re.I)
    m = re.split(r"\s+(?:@|at|vs?\.?|versus)\s+", text, flags=re.I)
    if len(m) != 2:
        return None
    pair = frozenset(team_key(x) for x in m)
    return pair if len(pair) == 2 and all(pair) else None


def words(e):
    skip = FILLER | set(same_name(e["town"]).split()) | set(e["town"].lower().split())
    text = re.sub(r"['\u2019]", "", e["title"].lower()).replace("&", " and ")
    text = re.sub(r"\bjuly (4th|4|fourth)\b|\b(4th|fourth) of july\b|\bindependence day\b", " 4th ", text)
    text = re.sub(r"\b\d+(st|nd|rd|th) annual\b|\b20\d\d\b", " ", text)
    out = set()
    for w in re.findall(r"[a-z0-9]+", text):
        w = SYNONYMS.get(w, w)
        if w not in PARTS and len(w) > 3 and not w.endswith("ss"):
            w = w.rstrip("s")
        w = SYNONYMS.get(w, w)
        if w not in skip:
            out.add(w)
    return out


def alike(a, b):
    return a == b or min(len(a), len(b)) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def same_words(a, b):
    """True when two names mean the same thing. Close calls are settled by the start time."""
    if same_name(a["title"]) == same_name(b["title"]):
        return True
    x, y = words(a), words(b)
    if not x or not y:
        return False
    only_x = {w for w in x if not any(alike(w, v) for v in y)}
    only_y = {w for w in y if not any(alike(w, v) for v in x)}
    if not only_x and not only_y:
        return True
    shared = min(len(x) - len(only_x), len(y) - len(only_y))
    if not shared:
        return False
    same_time = bool(a.get("time")) and a.get("time") == b.get("time")
    if not only_x or not only_y:  # one name is the other with words added
        return same_time or shared >= 2 and not (only_x | only_y) & PARTS
    return shared / (shared + len(only_x) + len(only_y)) >= 0.75 and not (only_x | only_y) & PARTS


def same_days(a, b):
    return a["date"] <= (b.get("end") or b["date"]) and b["date"] <= (a.get("end") or a["date"])


def same_listing(a, b):
    """The same event apart from its date."""
    sport_a, sport_b = ((e.get("sport") or "").lower() for e in (a, b))
    if sport_a and sport_b and sport_a != sport_b:
        return False
    pair_a, pair_b = teams_in(a["title"]), teams_in(b["title"])
    if (sport_a or sport_b) and pair_a and pair_b:
        return pair_a == pair_b
    if a["town"] != b["town"]:
        return False
    if sport_a in MEETS and sport_a == sport_b:
        return True
    return same_words(a, b)


def same_event(a, b):
    return same_days(a, b) and same_listing(a, b)


def groups(teams):
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", (teams or "").lower())} - {"and"}


def is_removed(e, removed):
    """The removed entry that covers this event, or None. Removing the boys game does not block the girls game."""
    for r in removed:
        if groups(r.get("teams")) and groups(e.get("teams")) and not groups(r["teams"]) & groups(e["teams"]):
            continue
        if same_listing(r, e) if r.get("every") else same_event(r, e):
            return r
    return None
