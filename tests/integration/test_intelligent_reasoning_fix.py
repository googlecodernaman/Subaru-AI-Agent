
import pytest
from src.agents.intelligent_reasoning import IntelligentReasoningEngine
from src.models.domain import UserQuery

@pytest.fixture
def reasoning_engine():
    """Fixture to provide an instance of the IntelligentReasoningEngine."""
    return IntelligentReasoningEngine()

def test_user_prompt_with_specific_site_and_product(reasoning_engine):
    """
    Tests if the reasoning engine can correctly parse a user prompt
    that specifies a website, a product, and desired attributes.
    This simulates the user's failing case.
    """
    # The user's prompt that was failing
    prompt = "find me anime theme winter hoodie on amazon and add it to wishlist"
    user_query = UserQuery(query=prompt)

    # Analyze the user intent
    intent = reasoning_engine.analyze_user_intent(user_query)

    # 1. Test if the site is correctly identified
    assert intent.site_preferences.mode == "specific_sites"
    assert intent.site_preferences.sites is not None
    assert len(intent.site_preferences.sites) == 1
    assert "amazon" in intent.site_preferences.sites

    # 2. Test if the search query is optimal
    # The query should be more specific than just "anime merchandise"
    assert "anime" in intent.search_query.lower()
    assert "hoodie" in intent.search_query.lower()
    assert "winter" in intent.search_query.lower()

    # 3. Test if product details are extracted
    # Although the original prompt doesn't have a specific category,
    # "hoodie" can be considered a category.
    assert intent.product_details is not None
    assert "hoodie" in intent.product_details.category.lower()
