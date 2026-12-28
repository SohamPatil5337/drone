import pytest
from agent.detect import detect
from agent.engine import Agent, load
from agent.llm import offline

@pytest.fixture
def day():
    return Agent().run(load())

def frame(i, time, desc, loc="Main gate"):
    return {"frame_id": i, "time": time, "location": loc, "description": desc}

def rules(a):
    return [r["rule"] for r in a.q("SELECT rule FROM alerts")]

def test_truck_logged(day):
    assert "Blue Ford F150 parked at garage, 12:02." in day.logs()

def test_midnight_alert():
    a = Agent().run([frame(1, "00:01", "Person at the gate")])
    assert rules(a) == ["night_person"]

def test_daytime_person_is_quiet():
    assert rules(Agent().run([frame(1, "13:00", "Person at the gate")])) == []

def test_loitering_needs_duration():
    a = Agent().run([frame(1, "00:01", "Person standing"), frame(2, "00:02", "Person standing")])
    assert "loitering" not in rules(a)
    a.process(frame(3, "00:03", "Person standing"))
    assert rules(a).count("loitering") == 1

def test_repeat_entry(day):
    assert day.entries["Blue Ford F150"] == 2
    assert rules(day).count("repeat_entry") == 1

def test_emergencies(day):
    assert {"perimeter_breach", "fire"} <= set(rules(day))

def test_no_activity():
    assert detect("Empty lot, no activity") == []

def test_query_by_object_and_time(day):
    assert [f["frame_id"] for f in day.search("truck", "09:00", "10:00")] == [6, 7]

def test_followup(day):
    assert "Blue Ford F150" in offline(day, "What objects were in the video?")

def test_out_of_order_rejected():
    a = Agent().run([frame(1, "10:00", "x")])
    with pytest.raises(ValueError):
        a.process(frame(2, "09:00", "x"))

def test_negation_keeps_other_objects():
    assert [d["label"] for d in detect("Truck with no person inside")] == ["truck"]

def test_synonym():
    assert detect("A lorry at the gate")[0]["label"] == "truck"
