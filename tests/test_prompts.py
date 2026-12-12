from typing import get_args

from app.graph.prompts import INTENT_PROMPTS, SYSTEM_PROMPT
from app.graph.state import IntentLabel

def test_intent_prompts_cover_all_labels():
    assert set(INTENT_PROMPTS) == set(get_args(IntentLabel))

def test_intent_prompts_not_empty():
    assert all(text.strip() for text in INTENT_PROMPTS.values())

def test_base_prompt_keeps_boundaries():
    assert "查不到" in SYSTEM_PROMPT