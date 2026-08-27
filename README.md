# Concern — a grounded, gated skincare agent

**Track: AI Growth & Agentic Commerce — Razorpay AI Buildathon 2026**

## The pitch

You could ask any general chatbot whether salicylic acid is good for oily
skin. It couldn't tell you it's in stock, that it's ₹399, or check out for
you. This can. This is a shopping agent that turns a plain-language skin
concern into a grounded product match — reasoned from real ingredients in
a real (test-mode) catalog, explained, and only purchased after the user
explicitly confirms. Every recommendation, every question, every decision
is logged.

## Why this isn't just a chatbot wrapper

- **Grounded, not generic.** Recommendations only ever come from products
  that were actually retrieved from the catalog via semantic search. The
  LLM explains matches — it never invents a product or a benefit that
  isn't in that product's own data.
- **Acts, not just answers.** A confirmed recommendation creates a real
  Razorpay test-mode Payment Link — an actual bounded money action, not
  advice.
- **Gated by design.** No purchase happens without an explicit user
  confirmation. That gate is enforced in code, not just prompted for.
- **Auditable.** Every recommendation shown, clarifying question asked,
  decline, and confirmed purchase is logged with a timestamp.
- **Fails gracefully.** If a user's stated concerns conflict (e.g.
  "sensitive skin" + "want something strong for wrinkles"), the agent
  asks a clarifying question instead of guessing.

## Architecture

```
User query
   │
   ▼
Conflict check (LLM-based, falls back to keyword rules)
   │  conflict? ──yes──> return clarifying question, STOP
   │  no
   ▼
Embed query (sentence-transformers) → search FAISS index
   │
   ▼
Filter: in-stock, in-budget
   │  no candidates? ──> return "no match", STOP
   │  candidates found
   ▼
LLM explains each match (constrained to retrieved product facts only)
   │
   ▼
Show recommendations to user  ──[logged: recommendation_shown]
   │
   ▼
User confirms? ──no──> STOP  ──[logged: purchase_declined]
   │ yes
   ▼
Create Razorpay TEST-MODE Payment Link  ──[logged: purchase_confirmed, payment_link_result]
```

## Project structure

```
skincare-agent/
├── data/
│   └── catalog.csv              # 150 products, ingredient-science-grounded
├── src/
│   ├── generate_catalog.py      # regenerates/expands the catalog
│   ├── embedder.py              # embedding backend (sentence-transformers)
│   ├── build_index.py           # builds the FAISS index from catalog.csv
│   ├── agent.py                 # core logic: recommend(), confirm_purchase(),
│   │                             # conflict detection, audit logging
│   ├── llm_reasoning.py         # Gemini API call, constrained to retrieved facts
│   ├── razorpay_client.py       # test-mode Payment Link creation
│   └── main.py                  # FastAPI app
├── frontend/
│   └── index.html               # single-page chat-style demo UI
├── tests/
│   └── test_agent.py            # 7 tests covering the gate, audit log, failures
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

1. **Python 3.10+** recommended.

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and fill in your keys:
   ```bash
   cp .env.example .env
   ```
   - `GEMINI_API_KEY` — from https://aistudio.google.com/app/apikey
   - `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` — from
     https://dashboard.razorpay.com/app/keys (make sure you're in **Test Mode**)

   Then load them before running (or use `python-dotenv` / your shell's
   `export`):
   ```bash
   export $(cat .env | xargs)   # macOS/Linux
   ```

4. **Regenerate the catalog** (optional — one is already included):
   ```bash
   python src/generate_catalog.py
   ```

5. **Build the FAISS index:**
   ```bash
   python src/build_index.py
   ```
   By default this uses a TF-IDF fallback (`USE_REAL_MODEL = False` in
   `src/embedder.py`) so it works with zero setup. **Switch it to `True`**
   once `sentence-transformers` can download its model on your machine —
   it's a one-line change and nothing else needs to be touched.

6. **Run the server:**
   ```bash
   uvicorn main:app --app-dir src --reload
   ```
   Open **http://127.0.0.1:8000** in your browser.

7. **Run the tests:**
   ```bash
   pytest tests/test_agent.py -v
   ```

## Sample queries to try

- `"my skin gets oily by afternoon and I get bumpy texture near my jaw"`
  → normal match, grounded explanation
- `"I have sensitive irritated skin but want something strong for my wrinkles"`
  → triggers the clarifying-question path
- `"I want the most luxurious anti-aging serum"` with a ₹1 budget cap
  → triggers the no-match path
- Any query, followed by clicking **Confirm purchase** → creates a real
  Razorpay test-mode Payment Link
- Click **View audit trail** at the bottom of the page to see every
  logged event

## Known limitations

- The product catalog is synthetic (generated from established
  ingredient-benefit science), not scraped from a live retailer — this
  was a deliberate choice for reliability given the timeline, not a
  workaround.
- Conflict detection uses simple keyword rules as a fallback when the
  LLM call is unavailable — good enough for the demo's scope, not
  exhaustive dermatological logic.
- The embedding backend defaults to TF-IDF for zero-setup reliability;
  swap to real sentence-transformers (`USE_REAL_MODEL = True` in
  `embedder.py`) for meaningfully better semantic matching.
- All Razorpay activity is test-mode only — no real payments are ever
  processed.
