"""Stateful agent: processes frames in time order, remembers entities, logs, indexes, alerts."""
import json, sqlite3
from .detect import detect, name, VEHICLES

LOITER_MIN = 2    # minutes in the same spot
GAP_MIN = 10      # unseen longer than this = a new sighting

def minutes(hhmm):
    h, m = map(int, hhmm.split(":"))
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(f"bad time {hhmm!r}")
    return h * 60 + m

def is_night(hhmm):
    m = minutes(hhmm)
    return m >= 22 * 60 or m < 5 * 60

class Agent:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE frames(frame_id INTEGER PRIMARY KEY, time TEXT, location TEXT, altitude_m REAL, description TEXT);
        CREATE TABLE events(frame_id INT, time TEXT, location TEXT, label TEXT, name TEXT, action TEXT);
        CREATE TABLE alerts(frame_id INT, time TEXT, severity TEXT, rule TEXT, message TEXT, recommendation TEXT);
        CREATE INDEX ix_label ON events(label); CREATE INDEX ix_time ON frames(time);
        """)
        self.seen = {}        # (name, location) -> first/last minute
        self.entries = {}     # vehicle name -> entry count
        self.alerted = set()  # de-duplication
        self.last_minute = -1

    def _alert(self, f, severity, rule, message, rec, key):
        if (rule, key) in self.alerted:
            return
        self.alerted.add((rule, key))
        self.db.execute("INSERT INTO alerts VALUES(?,?,?,?,?,?)",
                        (f["frame_id"], f["time"], severity, rule, f"{message}, {f['time']}.", rec))

    def process(self, f):
        """One frame at a time, as a live feed would deliver it. Assumes a single day, in order."""
        now = minutes(f["time"])
        if now < self.last_minute:
            raise ValueError("frames must arrive in time order")
        self.last_minute = now
        loc, where = f["location"], f["location"].lower()
        self.db.execute("INSERT INTO frames VALUES(?,?,?,?,?)",
                        (f["frame_id"], f["time"], loc, f.get("altitude_m"), f["description"]))
        for d in detect(f["description"]):
            n, label = name(d), d["label"]
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                            (f["frame_id"], f["time"], loc, label, n, d["action"]))
            key = (n, loc)
            s = self.seen.get(key)
            if not s or now - s["last"] > GAP_MIN:
                s = self.seen[key] = {"first": now, "last": now}
            s["last"] = now
            visit = (n, loc, s["first"])

            if label in ("fire", "smoke"):
                self._alert(f, "critical", "fire", f"{label.title()} detected at {where}",
                            "Call emergency services and check the area.", loc)
            if d["action"] == "climbing" and label == "person":
                self._alert(f, "critical", "perimeter_breach", f"Person climbing at {where}",
                            "Dispatch security and keep the drone on the person.", visit)
            if label == "person" and is_night(f["time"]):
                self._alert(f, "high", "night_person", f"Person at {where} at night",
                            "Verify identity; turn on lights.", visit)
                if now - s["first"] >= LOITER_MIN:
                    self._alert(f, "high", "loitering", f"Person loitering at {where} for {now - s['first']} min",
                                "Issue a speaker warning and notify the owner.", visit)
            if label in VEHICLES:
                if is_night(f["time"]):
                    self._alert(f, "medium", "night_vehicle", f"{n} at {where} at night",
                                "Capture the number plate and watch for occupants.", visit)
                if d["action"] == "entering":
                    self.entries[n] = self.entries.get(n, 0) + 1
                    if self.entries[n] >= 2:
                        self._alert(f, "low", "repeat_entry", f"{n} entered {self.entries[n]} times today",
                                    "Confirm this vehicle is expected.", (n, self.entries[n]))
        self.db.commit()

    def run(self, frames):
        for f in frames:
            self.process(f)
        return self

    def q(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args)]

    def search(self, label=None, start="00:00", end="23:59", text=None):
        sql = "SELECT DISTINCT f.* FROM frames f LEFT JOIN events e USING(frame_id) WHERE f.time BETWEEN ? AND ?"
        args = [start, end]
        if label == "vehicle":
            sql += " AND e.label IN ('truck','van','car','motorcycle')"
        elif label:
            sql += " AND e.label=?"; args.append(label)
        if text:
            sql += " AND f.description LIKE ?"; args.append(f"%{text}%")
        return self.q(sql + " ORDER BY f.time", args)

    def logs(self):
        return [f"{r['name']} {r['action']} at {r['location'].lower()}, {r['time']}."
                for r in self.q("SELECT * FROM events ORDER BY time")]

    def context(self):
        return json.dumps({"frames": self.q("SELECT * FROM frames"), "alerts": self.q("SELECT * FROM alerts"),
                           "vehicle_entries": self.entries})

def load(path="data/scenario.json"):
    with open(path) as fh:
        frames = json.load(fh)
    for f in frames:
        f["time"] = "%02d:%02d" % divmod(minutes(f["time"]), 60)
    return frames
