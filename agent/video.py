"""Sample a video every N seconds and caption each frame with a vision model."""
import cv2
from .llm import caption

def frames_from_video(path, location, start="12:00", every_s=5, limit=12):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    h, m = map(int, start.split(":"))
    step = max(1, int(fps * every_s))
    for i, pos in enumerate(range(0, total, step)):
        if i >= limit:
            break
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ok, img = cap.read()
        if not ok:
            break
        t = min(h * 60 + m + int(pos / fps // 60), 1439)
        yield {"frame_id": i + 1, "time": "%02d:%02d" % divmod(t, 60), "location": location,
               "altitude_m": None, "description": caption(cv2.imencode(".jpg", img)[1].tobytes())}
    cap.release()
