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

## License

This project is **source-available**, not open source.

Licensed under the [PolyForm Noncommercial License 1.0.0](./LICENSE).

### You may
- Read, study, and modify the code
- Use it for personal projects, learning, and hobby use
- Use it for non-commercial research and education

### You may NOT (without a commercial license)
- Use it in or for a business, company, startup, or any for-profit activity
- Use it in a product or service that is sold, subscribed to, or monetized
- Use it internally at a company, even if you don't sell it
- Offer it as a hosted service (SaaS) or resell/redistribute it commercially

This applies to companies, organizations, contractors, and universities
when the use is commercial or part of a paid or sponsored commercial project.

### Commercial licensing
Need to use this commercially? Contact me for a commercial license via my
GitHub profile: https://github.com/Aryalleh

Unlicensed commercial use is a copyright violation, and I reserve the right
to enforce my rights.

Copyright (c) 2026 Aryalleh. All rights reserved except as granted above.
