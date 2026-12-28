# Drone Security Analyst

    pip install -r requirements.txt pytest
    python -m pytest -q
    streamlit run app.py

Optional: set GEMINI_API_KEY (free key from Google AI Studio) for video captions, summary and free-form Q&A.
GEMINI_MODEL overrides the default `gemini-flash-latest`.

## Deploy (Streamlit Community Cloud)
1. Push this folder to a GitHub repo.
2. share.streamlit.io -> Create app -> pick the repo, main file `app.py`.
3. Add GEMINI_API_KEY under the app's Secrets. Make the app public.
4. Open the link in a private window to check it.

## Known limits (verify and report these)
- Keyword detector: unfamiliar wording is missed, and negation is only partly handled.
- Vehicles are identified by colour/make/type, not number plate, so two identical ones merge.
- Frames cover a single day; midnight rollover is not handled.
- Video mode timestamps are minute-level and assume a fixed camera location.
