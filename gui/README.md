# gui

Streamlit GUI for starting a debate.

Run it from the repository root of an agents_debate source checkout. The `gui/` directory is not included in the wheel or sdist, so an installed package alone cannot launch this GUI.

An active debate is visible only in the Streamlit browser session that started it. A new session cannot attach by guessing or reusing the debate URL; refreshing into a new session may therefore lose the live view. Completed debates remain available through Results and the saved archive.

| Path | What it is |
| --- | --- |
| [app.py](app.py) | File |
