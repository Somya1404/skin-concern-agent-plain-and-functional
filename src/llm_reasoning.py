"""
LLM reasoning layer (Gemini, via the current google-genai SDK).

IMPORTANT DESIGN RULE: this layer only REPHRASES facts that retrieval
already found. It never decides which products match (FAISS does that
in agent.py) and it's explicitly instructed not to add claims that
aren't in the retrieved product data. This keeps the agent's money
actions explainable and grounded, not hallucinated.

Requires an environment variable GEMINI_API_KEY. If it's missing or
the API call fails for any reason, falls back to the deterministic
template explanation so the agent never breaks a demo because of a
network hiccup.
"""

import os

_client = None
_available = False
_MODEL_NAME = "gemini-2.5-flash"

try:
    from google import genai
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        _client = genai.Client(api_key=api_key)
        _available = True
except ImportError:
    pass


def explain_match(user_query: str, product: dict) -> str:
    """Returns a natural-language explanation of why `product` matches
    `user_query`, grounded strictly in product's own fields. Falls back
    to a template if the LLM call isn't available or fails."""

    template_fallback = (
        f"Matched on: {product['targets_concerns']}. "
        f"Contains {product['key_actives']}, which directly address what you described. "
        f"({product['ingredient_notes']})"
    )

    if not _available:
        return template_fallback

    prompt = (
        "You explain why a skincare product matches a user's stated skin concern. "
        "STRICT RULES: "
        "1) Only use facts given to you about the product (name, ingredients, "
        "targets_concerns, ingredient_notes). Never invent a benefit, ingredient, "
        "or claim that isn't listed. "
        "2) Never give medical or diagnostic advice - frame this as ingredient "
        "matching, not treatment. "
        "3) Keep it to 2-3 sentences, warm but concise, like a knowledgeable "
        "shop assistant, not a lab report.\n\n"
        f"User's stated concern: \"{user_query}\"\n\n"
        f"Product: {product['name']} by {product['brand']}\n"
        f"Key active ingredients: {product['key_actives']}\n"
        f"This product targets: {product['targets_concerns']}\n"
        f"Ingredient notes: {product['ingredient_notes']}\n\n"
        f"Explain in 2-3 sentences why this product fits their concern, "
        f"using ONLY the facts above."
    )

    try:
        response = _client.models.generate_content(model=_MODEL_NAME, contents=prompt)
        text = (response.text or "").strip()
        return text if text else template_fallback
    except Exception as e:
        # Never let an LLM/network failure break the recommendation flow -
        # fall back to the deterministic, still-accurate template.
        print(f"[llm_reasoning] Falling back to template due to: {e}")
        return template_fallback


def detect_conflict_llm(user_query: str) -> str | None:
    """Optional LLM-based upgrade to the keyword conflict detector in
    agent.py. Returns a clarifying question string, or None if no
    conflict is detected. Falls back to None (i.e. defers to the
    keyword-based check) if the LLM isn't available."""

    if not _available:
        return None

    prompt = (
        "You detect when a skincare request contains conflicting or ambiguous "
        "signals (e.g. wanting strong actives like retinol/exfoliants while also "
        "describing sensitive/reactive skin). If you detect a real conflict, "
        "respond with ONLY a short clarifying question to ask the user. "
        "If there is no conflict, respond with exactly: NONE\n\n"
        f"User request: \"{user_query}\""
    )

    try:
        response = _client.models.generate_content(model=_MODEL_NAME, contents=prompt)
        text = (response.text or "").strip()
        return None if text.upper() == "NONE" else text
    except Exception as e:
        print(f"[llm_reasoning] Conflict detection unavailable: {e}")
        return None
