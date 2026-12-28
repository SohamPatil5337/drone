import os, tempfile
import pandas as pd
import streamlit as st
from agent import llm
from agent.engine import Agent, load

st.set_page_config(page_title="Drone Security Analyst", page_icon="🛡️", layout="wide")
try:
    for k in ("GEMINI_API_KEY", "GEMINI_MODEL"):
        if k in st.secrets:
            os.environ[k] = st.secrets[k]
except Exception:
    pass
llm.MODEL = os.getenv("GEMINI_MODEL", llm.MODEL)

st.title("🛡️ Drone Security Analyst")
source = st.sidebar.radio("Input", ["Simulated day", "Upload video"])

if source == "Upload video":
    if not llm.available():
        st.info("Video analysis needs a GEMINI_API_KEY."); st.stop()
    up = st.sidebar.file_uploader("Clip", type=["mp4", "mov", "avi"])
    loc = st.sidebar.text_input("Camera location", "Main gate")
    start = st.sidebar.time_input("Recording start").strftime("%H:%M")
    if up and st.sidebar.button("Analyse"):
        from agent.video import frames_from_video
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp, st.spinner("Captioning frames..."):
            tmp.write(up.getvalue()); tmp.flush()
            try:
                st.session_state.video = list(frames_from_video(tmp.name, loc, start))
            except Exception as e:
                st.error(f"Model call failed: {e}"); st.stop()
    if not st.session_state.get("video"):
        st.stop()
    frames = st.session_state.video
else:
    frames = load()
    frames = frames[:st.sidebar.slider("Replay the feed up to frame", 1, len(frames), len(frames))]

agent = Agent().run(frames)
alerts = agent.q("SELECT * FROM alerts ORDER BY time")

c = st.columns(4)
c[0].metric("Frames", len(frames))
c[1].metric("Detections", len(agent.logs()))
c[2].metric("Alerts", len(alerts))
c[3].metric("Critical", sum(a["severity"] == "critical" for a in alerts))

@st.cache_data(show_spinner=False)
def cached_summary(_agent, key):
    return llm.summary(_agent)
st.info(cached_summary(agent, agent.context()))

t1, t2, t3, t4 = st.tabs(["Alerts", "Logs", "Frame index", "Ask"])
with t1:
    icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵"}
    for a in alerts:
        st.markdown(f"{icon[a['severity']]} **{a['message']}**  \n{a['recommendation']} _(frame {a['frame_id']}, rule `{a['rule']}`)_")
    if not alerts:
        st.write("No alerts.")
with t2:
    st.code("\n".join(agent.logs()) or "Nothing detected.", language=None)
with t3:
    a, b, d = st.columns(3)
    label = a.selectbox("Object", ["all", "vehicle", "truck", "van", "car", "person", "animal", "package", "smoke", "fire"])
    lo, hi = b.slider("Hours", 0, 24, (0, 24))
    text = d.text_input("Description contains")
    rows = agent.search(None if label == "all" else label, f"{lo:02d}:00",
                        "23:59" if hi == 24 else f"{hi:02d}:00", text)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
with t4:
    question = st.text_input("Ask about the day", placeholder="What objects were in the video?")
    if question:
        st.text(llm.answer(agent, question))
