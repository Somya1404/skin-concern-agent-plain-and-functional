"""
Run with: pytest tests/test_agent.py -v
(run from the project root, with src/ on the path)
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from unittest.mock import patch
from agent import SkincareAgent


@pytest.fixture
def agent():
    return SkincareAgent()


def test_normal_query_returns_grounded_results(agent):
    result = agent.recommend("my skin gets oily and I get breakouts")
    assert result["status"] == "ok"
    assert len(result["results"]) > 0
    for r in result["results"]:
        assert r["stock_qty"] > 0  # never recommends out-of-stock
        assert "why" in r and len(r["why"]) > 0  # always explains


def test_conflicting_concern_asks_clarifying_question(agent):
    result = agent.recommend(
        "I have sensitive irritated skin but want something strong for my wrinkles"
    )
    assert result["status"] == "needs_clarification"
    assert "question" in result


def test_over_budget_returns_no_match_not_fabrication(agent):
    result = agent.recommend("I want the most luxurious anti-aging serum", budget_inr=1)
    assert result["status"] == "no_match"


def test_decline_never_calls_razorpay(agent):
    with patch("agent.razorpay_client.create_payment_link") as mock_create:
        result = agent.confirm_purchase("P0001", user_confirmed=False)
        assert result["status"] == "declined"
        mock_create.assert_not_called()


def test_confirm_does_call_razorpay(agent):
    with patch("agent.razorpay_client.create_payment_link") as mock_create:
        mock_create.return_value = {
            "status": "created",
            "payment_link_url": "https://rzp.io/test/mock",
            "razorpay_link_id": "plink_mock123",
        }
        # use a real product_id from the generated catalog
        product_id = agent.products[0]["product_id"]
        result = agent.confirm_purchase(product_id, user_confirmed=True)
        assert result["status"] == "confirmed"
        mock_create.assert_called_once()


def test_unknown_product_id_errors_gracefully(agent):
    result = agent.confirm_purchase("P9999_DOES_NOT_EXIST", user_confirmed=True)
    assert result["status"] == "error"


def test_audit_log_records_every_event(agent, tmp_path):
    import agent as agent_module
    original_path = agent_module.AUDIT_LOG_PATH
    test_log = tmp_path / "audit_log.jsonl"
    agent_module.AUDIT_LOG_PATH = str(test_log)
    try:
        agent.recommend("dry dehydrated skin")
        assert test_log.exists()
        content = test_log.read_text()
        assert "recommendation_shown" in content
    finally:
        agent_module.AUDIT_LOG_PATH = original_path
