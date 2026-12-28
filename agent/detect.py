"""Frame description -> structured detections. Deterministic, so it works with no API key."""
import re

OBJECTS = {  # label -> regex
    "truck": r"truck|lorry|f-?150|pickup", "van": r"\bvan\b", "car": r"\bcar\b|sedan|suv|hatchback",
    "motorcycle": r"motorcycle|motorbike|scooter",
    "person": r"person|people|\bman\b|\bwoman\b|worker|intruder|someone|visitor",
    "animal": r"\bdog\b|\bcat\b|animal", "package": r"package|parcel",
    "fire": r"\bfire\b|flames", "smoke": r"\bsmoke\b",
}
VEHICLES = {"truck", "van", "car", "motorcycle"}
COLORS = "blue white black red silver grey gray green yellow".split()
MAKES = ["Ford F150", "Toyota", "Honda", "Tata", "Mahindra"]
ACTIONS = {"entering": r"enter|arriv", "exiting": r"exit|leav|depart", "climbing": r"climb|jump(ing)? over",
           "loitering": r"loiter|standing|waiting|looking around|walking around",
           "parked": r"parked|stopped"}

def detect(text):
    t = text.lower()
    # drop only the negated phrase, not the whole frame
    t = re.sub(r"\bno (activity|one|person|people|vehicles?)\b", "", t)
    action = next((a for a, p in ACTIONS.items() if re.search(p, t)), "observed")
    out = []
    for label, pattern in OBJECTS.items():
        m = re.search(pattern, t)
        if not m:
            continue
        d = {"label": label, "color": None, "make": None, "action": action}
        if label in VEHICLES:
            before = t[max(0, m.start() - 30):m.start() + len(m.group())]
            d["color"] = next((c for c in COLORS if re.search(rf"\b{c}\b", before)), None)
            d["make"] = next((k for k in MAKES if k.lower() in t), None)
        out.append(d)
    return out

def name(d):
    parts = [d["color"], d["make"], None if d["make"] else d["label"]]
    s = " ".join(p for p in parts if p)
    return s[0].upper() + s[1:]
