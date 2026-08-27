"""
Razorpay TEST MODE integration.

Only ever called from agent.py's confirm_purchase() after the user has
explicitly confirmed (user_confirmed=True). Never called from the
recommendation path. Reads credentials from environment variables -
never hardcode keys in this file or commit them anywhere.
"""

import os

_client = None
_available = False

try:
    import razorpay
    key_id = os.environ.get("RAZORPAY_KEY_ID")
    key_secret = os.environ.get("RAZORPAY_KEY_SECRET")
    if key_id and key_secret:
        _client = razorpay.Client(auth=(key_id, key_secret))
        _available = True
except ImportError:
    pass


def create_payment_link(product: dict) -> dict:
    """Creates a Razorpay TEST-MODE payment link for the given product.
    Returns a dict with status + link (or an error message). Never
    raises - failures are handled gracefully so the demo doesn't crash
    on a network blip."""

    if not _available:
        return {
            "status": "error",
            "message": (
                "Razorpay client not configured - set RAZORPAY_KEY_ID and "
                "RAZORPAY_KEY_SECRET environment variables (test-mode keys)."
            ),
        }

    try:
        link = _client.payment_link.create({
            "amount": int(product["price_inr"]) * 100,  # paise
            "currency": "INR",
            "accept_partial": False,
            "description": product["name"],
            "notify": {"sms": False, "email": False},
            "notes": {
                "product_id": product["product_id"],
                "brand": product["brand"],
                "source": "skincare-agent-demo",
            },
        })
        return {
            "status": "created",
            "payment_link_url": link.get("short_url"),
            "razorpay_link_id": link.get("id"),
        }
    except Exception as e:
        return {"status": "error", "message": f"Razorpay API call failed: {e}"}
