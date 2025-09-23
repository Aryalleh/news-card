# News Card App — Rewritten (Keep `g.py` Untouched)

This is a clean rewrite of the app:
- **No changes to `g.py`** (imported dynamically).
- Minimal **session-scoped overlay**: upload Image 1 (background) + optional Image 2 (overlay).
- If you omit Image 2, the **last overlay saved for your session** will be reused and shown in the UI.
- Linear-light compositor in `s.py` (`overlay_linear_composite`).
- Slim Bootstrap RTL UI, with live **Preview** and **Generate**.

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## How it works

1. Upload **تصویر ۱** (required) and optionally **تصویر ۲**.
2. The overlay is stored under `uploads/sessions/<session_token>/...`.
3. If Image 2 is absent next time, the app reuses the last saved overlay for your session.
4. `s.py` composites Image 2 over Image 1 in linear space (gamma-correct), saves a temp composite.
5. That composite is then passed to `g.create_news_card_iran_layout(...)` (unchanged).

## Notes
- `g.py` declares RTL libraries as optional; we include `arabic-reshaper` and `python-bidi` in `requirements.txt` so text shaping works as intended.
- Outputs are saved in `generated/`. The app serves `/generated/<file>` and `/uploads/<file>` for preview and overlay display.
