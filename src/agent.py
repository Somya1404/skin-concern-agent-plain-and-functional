"""
Skincare Concern-to-Product Agent.

Flow:
  1. User describes a skin concern in their own words.
  2. Agent retrieves grounded candidate products (FAISS over real catalog -
     it can ONLY recommend products that actually exist and were retrieved).
  3. Agent explains WHY each match fits (ingredient-level reasoning).
  4. Agent checks for conflicting concerns and asks a clarifying question
     if the input is ambiguous, instead of guessing (graceful failure).
  5. Every recommendation + user decision is logged to an audit trail.
  6. Nothing is purchased without explicit user confirmation (the gate).
     Checkout only creates a Razorpay test-mode payment link after "yes".
"""

import faiss
import pickle
import json
import datetime
import sys
import os

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SRC_DIR)
sys.path.insert(0, SRC_DIR)
from embedder import embed_texts, fit_vectorizer
import llm_reasoning
import razorpay_client

INDEX_PATH = os.path.join(PROJECT_ROOT, "data", "product_index.faiss")
META_PATH = os.path.join(PROJECT_ROOT, "data", "product_meta.pkl")
AUDIT_LOG_PATH = os.path.join(PROJECT_ROOT, "data", "audit_log.jsonl")
CATALOG_PATH = os.path.join(PROJECT_ROOT, "data", "catalog.csv")

# Ingredients that conflict when combined in a routine (well-documented
# dermatological interactions) - used for the "ask a clarifying question
# instead of guessing" failure case.
CONFLICTING_PAIRS = [
    ({"Retinol"}, {"Glycolic Acid", "Lactic Acid", "Vitamin C (Ascorbic Acid)"}),
    ({"Benzoyl Peroxide"}, {"Vitamin C (Ascorbic Acid)"}),
]

AUTO_CONFIRM_THRESHOLD_INR = 500  # bounded/gated: still always asks, but this
                                   # is the line where we'd flag "higher spend"


class SkincareAgent:
    def __init__(self):
        self.index = faiss.read_index(INDEX_PATH)
        with open(META_PATH, "rb") as f:
            self.products = pickle.load(f)
        # refit vectorizer on same corpus so query embeddings live in the same space
        corpus = [self._doc_text(p) for p in self.products]
        fit_vectorizer(corpus)

    def _doc_text(self, row):
        return (
            f"{row['name']} by {row['brand']}. Category: {row['category']}. "
            f"Key active ingredients: {row['key_actives']}. "
            f"Targets: {row['targets_concerns']}. "
            f"Suitable for: {row['suitable_skin_types']} skin. "
            f"{row['ingredient_notes']}"
        )

    def _log(self, event: dict):
        event["timestamp"] = datetime.datetime.now(datetime.timezone.utc).isoformat() + "Z"
        with open(AUDIT_LOG_PATH, "a") as f:
            f.write(json.dumps(event) + "\n")

    def _detect_conflict(self, query_text: str):
        """Tries the LLM-based conflict detector first (catches more
        nuanced phrasing); falls back to keyword matching if the LLM
        is unavailable, so this never depends on the API being up."""
        llm_result = llm_reasoning.detect_conflict_llm(query_text)
        if llm_result:
            return llm_result

        text = query_text.lower()
        mentions_retinol_need = any(k in text for k in ["fine lines", "wrinkle", "aging", "anti-aging"])
        mentions_exfoliant_need = any(k in text for k in ["dull", "texture", "brighten"])
        mentions_sensitive = any(k in text for k in ["sensitive", "irritat", "redness", "reactive"])
        if mentions_sensitive and (mentions_retinol_need or mentions_exfoliant_need):
            return (
                "You mentioned sensitivity/irritation alongside a concern that usually "
                "calls for stronger actives (retinol/exfoliants). Those can conflict. "
                "Do you want gentle alternatives (e.g. Bakuchiol, Azelaic Acid) or the "
                "stronger actives with a caution note?"
            )
        return None

    def recommend(self, user_query: str, top_k: int = 3, budget_inr: int = None):
        conflict_question = self._detect_conflict(user_query)
        if conflict_question:
            self._log({
                "event": "clarifying_question_asked",
                "user_query": user_query,
                "question": conflict_question,
            })
            return {"status": "needs_clarification", "question": conflict_question}

        query_vec = embed_texts([user_query])
        scores, idxs = self.index.search(query_vec, top_k * 3)  # overfetch, then filter

        candidates = []
        for score, idx in zip(scores[0], idxs[0]):
            if idx == -1:
                continue
            p = self.products[idx]
            if budget_inr and p["price_inr"] > budget_inr:
                continue
            if p["stock_qty"] <= 0:
                continue  # graceful handling: skip out-of-stock, don't recommend dead items
            candidates.append((float(score), p))
            if len(candidates) >= top_k:
                break

        if not candidates:
            self._log({"event": "no_match_found", "user_query": user_query, "budget_inr": budget_inr})
            return {
                "status": "no_match",
                "message": (
                    "I couldn't find an in-stock product matching that within your budget. "
                    "Want me to search without the budget limit, or a different concern?"
                ),
            }

        results = []
        for score, p in candidates:
            reasoning = self._explain(user_query, p)
            results.append({
                "product_id": p["product_id"],
                "name": p["name"],
                "brand": p["brand"],
                "price_inr": p["price_inr"],
                "match_score": round(score, 3),
                "why": reasoning,
                "stock_qty": p["stock_qty"],
            })

        self._log({
            "event": "recommendation_shown",
            "user_query": user_query,
            "results": [r["product_id"] for r in results],
        })

        return {"status": "ok", "results": results}

    def _explain(self, user_query, product):
        """Ingredient-level explanation. Uses the LLM to phrase it naturally,
        constrained to only the product's own retrieved facts (see
        llm_reasoning.py) - falls back to a deterministic template if the
        LLM is unavailable, so this never breaks the demo."""
        return llm_reasoning.explain_match(user_query, product)

    def confirm_purchase(self, product_id: str, user_confirmed: bool):
        """The GATE. No money action happens without user_confirmed=True.
        This is where Razorpay test-mode Payment Link creation would be called."""
        product = next((p for p in self.products if p["product_id"] == product_id), None)
        if not product:
            self._log({"event": "purchase_failed", "reason": "product_not_found", "product_id": product_id})
            return {"status": "error", "message": "Product not found."}

        if not user_confirmed:
            self._log({"event": "purchase_declined", "product_id": product_id})
            return {"status": "declined", "message": "No problem, not purchasing."}

        self._log({
            "event": "purchase_confirmed",
            "product_id": product_id,
            "name": product["name"],
            "price_inr": product["price_inr"],
        })

        result = razorpay_client.create_payment_link(product)

        self._log({
            "event": "payment_link_result",
            "product_id": product_id,
            "razorpay_status": result["status"],
        })

        if result["status"] == "created":
            return {
                "status": "confirmed",
                "message": f"Payment link created for {product['name']} (₹{product['price_inr']}).",
                "payment_link_url": result["payment_link_url"],
            }
        else:
            return {
                "status": "error",
                "message": result.get("message", "Payment link creation failed."),
            }


if __name__ == "__main__":
    agent = SkincareAgent()

    print("\n=== Test 1: straightforward concern ===")
    res = agent.recommend("my skin gets really oily by afternoon and I get bumpy texture near my jaw")
    print(json.dumps(res, indent=2))

    print("\n=== Test 2: conflicting concern (should ask clarifying question) ===")
    res2 = agent.recommend("I have sensitive skin but also want to reduce fine lines and wrinkles")
    print(json.dumps(res2, indent=2))

    print("\n=== Test 3: budget-constrained ===")
    res3 = agent.recommend("I have dry, dehydrated skin", budget_inr=350)
    print(json.dumps(res3, indent=2))

    print("\n=== Test 4: purchase gate ===")
    if res["status"] == "ok":
        pid = res["results"][0]["product_id"]
        print("Declining first:", agent.confirm_purchase(pid, user_confirmed=False))
        print("Confirming:", agent.confirm_purchase(pid, user_confirmed=True))
