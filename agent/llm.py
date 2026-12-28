"""Optional Gemini layer (free tier): captions, follow-up answers, summary. Offline fallbacks if no key."""
import os, re
from .detect import VEHICLES, OBJECTS, detect

MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")

def available():
    return bool(os.getenv("GEMINI_API_KEY"))

def generate(parts):
    import time
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    for attempt in range(4):
        try:
            return client.models.generate_content(model=MODEL, contents=parts).text.strip()
        except Exception as e:
            if attempt == 3 or not any(c in str(e) for c in ("429", "503")):
                raise
            time.sleep(5 * 2 ** attempt)

def caption(jpeg):
    from google.genai import types
    return generate([types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"),
        "Describe this security camera frame in one factual sentence: people, vehicles (with colour), "
        "animals, fire or smoke, and what they are doing (entering, exiting, parked, standing, climbing). "
        "If nothing is happening say 'No activity'. Do not guess."])

def summary(agent):
    if available():
        try:
            return generate(f"Summarise this day of property surveillance in one sentence, most urgent first:\n{agent.context()}")
        except Exception:
            pass
    alerts = agent.q("SELECT * FROM alerts")
    critical = sorted({a["rule"].replace("_", " ") for a in alerts if a["severity"] == "critical"})
    n = len(agent.q("SELECT 1 FROM frames"))
    return f"{n} frames analysed with {len(alerts)} alerts" + (f", critical: {', '.join(critical)}." if critical else ".")

def answer(agent, question):
    if available():
        try:
            return generate("Answer only from this surveillance data; say if it is not there.\n"
                            f"{agent.context()}\nQuestion: {question}")
        except Exception as e:
            note = f"(Model unavailable: {type(e).__name__}. Rule-based answer.)\n"
            return note + offline(agent, question)
    return offline(agent, question)

def offline(agent, question):
    t = question.lower()
    if "alert" in t:
        return "\n".join(a["message"] for a in agent.q("SELECT * FROM alerts")) or "No alerts."
    if "object" in t:
        return ", ".join(r["name"] for r in agent.q("SELECT DISTINCT name FROM events ORDER BY name")) or "No objects."
    wanted = set()
    if "vehicle" in t:
        wanted = VEHICLES
    else:
        wanted = {label for label, p in OBJECTS.items() if re.search(p, t) or label in t}
    if wanted:
        rows = [r for r in agent.q("SELECT * FROM events ORDER BY time") if r["label"] in wanted]
        return "\n".join(f"{r['time']} {r['name']} {r['action']} at {r['location']}" for r in rows) or "Nothing matching."
    return "Offline mode answers questions about alerts, objects, people or vehicles. Add GEMINI_API_KEY for free-form questions."
