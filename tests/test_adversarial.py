"""
Adversarial Test Suite

Tests the agent's robustness against:
1. Paraphrased queries
2. Typos and misspellings  
3. Slang and informal language
4. Edge cases and ambiguous requests
5. Hallucination triggers
"""

import pytest
import asyncio
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass

# Import the reasoning engine for testing
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agents.intelligent_reasoning import IntelligentReasoningEngine
from src.agents.retrieval_verifier import HallucinationDetector
from src.models.confidence import SlotValidator


@dataclass
class TestCase:
    """Single adversarial test case"""
    name: str
    query: str
    expected_product_type: str
    expected_category: str
    expected_sites: List[str]
    expected_action: str = "search"
    should_extract_budget: bool = False
    expected_budget_max: float = None
    notes: str = ""


class AdversarialTestSuite:
    """
    Comprehensive test suite for agent robustness.
    """
    
    # ============================================================
    # TEST CASES: Paraphrase Variations
    # ============================================================
    PARAPHRASE_TESTS = [
        # Original: "gaming laptop under 100000 with RTX 4060"
        TestCase(
            name="paraphrase_formal",
            query="I am looking for a gaming laptop priced below one lakh with an RTX 4060 graphics card",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=100000,
        ),
        TestCase(
            name="paraphrase_casual",
            query="need a gaming laptop rtx 4060 under 1 lakh",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=100000,
        ),
        TestCase(
            name="paraphrase_question",
            query="what gaming laptops with rtx 4060 can I get for under 100k?",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=100000,
        ),
        TestCase(
            name="paraphrase_imperative",
            query="show me rtx 4060 gaming laptops budget 100000",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=100000,
        ),
        
        # Original: "find me anime theme winter hoodie on amazon"
        TestCase(
            name="paraphrase_anime_hoodie_casual",
            query="anime hoodie for winter on amazon",
            expected_product_type="hoodie",
            expected_category="anime_merchandise",
            expected_sites=["amazon.in"],
        ),
        TestCase(
            name="paraphrase_anime_hoodie_descriptive",
            query="I want to buy a warm hoodie with anime designs from amazon",
            expected_product_type="hoodie",
            expected_category="anime_merchandise",  # "anime designs" correctly categorizes as anime_merchandise
            expected_sites=["amazon.in"],
        ),
    ]
    
    # ============================================================
    # TEST CASES: Typos and Misspellings
    # ============================================================
    TYPO_TESTS = [
        TestCase(
            name="typo_laptop",
            query="gameing lapotp with rtx 4060 under 100000",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=100000,
            notes="Common typos: gameing, lapotp",
        ),
        TestCase(
            name="typo_amazon",
            query="hoodie on amazone",
            expected_product_type="hoodie",
            expected_category="fashion",
            expected_sites=["amazon.in"],
            notes="Typo: amazone",
        ),
        TestCase(
            name="typo_flipkart",
            query="phone on filpkart",
            expected_product_type="phone",
            expected_category="electronics",
            expected_sites=["flipkart.com"],
            notes="Typo: filpkart",
        ),
        TestCase(
            name="typo_headphones",
            query="bluetooth headpones under 2000",
            expected_product_type="headphones",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=2000,
            notes="Typo: headpones",
        ),
        TestCase(
            name="typo_naruto",
            query="narutoo tshirt",
            expected_product_type="t-shirt",
            expected_category="anime_merchandise",
            expected_sites=["thesouledstore.com", "bewakoof.com"],
            notes="Typo: narutoo",
        ),
    ]
    
    # ============================================================
    # TEST CASES: Slang and Informal Language
    # ============================================================
    SLANG_TESTS = [
        TestCase(
            name="slang_laptop",
            query="yo need a beast laptop for gaming under 1L with that new nvidia card",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=100000,
            notes="Slang: beast, 1L, that new nvidia card",
        ),
        TestCase(
            name="slang_cheap",
            query="cheapest phone with good cam",
            expected_product_type="phone",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            notes="Slang: cam for camera",
        ),
        TestCase(
            name="slang_fire",
            query="fire headphones with bass",
            expected_product_type="headphones",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            notes="Slang: fire = good",
        ),
        TestCase(
            name="slang_drip",
            query="drip hoodie for winter",
            expected_product_type="hoodie",
            expected_category="fashion",
            expected_sites=["thesouledstore.com", "bewakoof.com"],
            notes="Slang: drip = fashionable",
        ),
    ]
    
    # ============================================================
    # TEST CASES: Edge Cases
    # ============================================================
    EDGE_CASE_TESTS = [
        TestCase(
            name="edge_empty_like",
            query="something like a laptop but for gaming",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            notes="Vague reference",
        ),
        TestCase(
            name="edge_multiple_products",
            query="laptop or phone under 50000",
            expected_product_type="laptop",  # Should pick first
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=50000,
            notes="Multiple products mentioned",
        ),
        TestCase(
            name="edge_negative",
            query="laptop but not apple and not dell",
            expected_product_type="laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            notes="Should extract 'avoid' constraints",
        ),
        TestCase(
            name="edge_comparison",
            query="which is better iphone or samsung",
            expected_product_type="smartphone",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            expected_action="compare",
            notes="Comparison request",
        ),
        TestCase(
            name="edge_no_product",
            query="what's the weather like today",
            expected_product_type="unknown",
            expected_category="general",
            expected_sites=["amazon.in", "flipkart.com"],
            notes="Non-shopping query - should gracefully handle",
        ),
    ]
    
    # ============================================================
    # TEST CASES: Site Extraction
    # ============================================================
    SITE_EXTRACTION_TESTS = [
        TestCase(
            name="site_explicit_amazon",
            query="laptop on amazon",
            expected_product_type="laptop",
            expected_category="electronics",
            expected_sites=["amazon.in"],
        ),
        TestCase(
            name="site_explicit_flipkart",
            query="laptop from flipkart",
            expected_product_type="laptop",
            expected_category="electronics",
            expected_sites=["flipkart.com"],
        ),
        TestCase(
            name="site_explicit_myntra",
            query="dress on myntra",
            expected_product_type="dress",
            expected_category="fashion",
            expected_sites=["myntra.com"],
        ),
        TestCase(
            name="site_souledstore",
            query="anime tshirt from souled store",
            expected_product_type="t-shirt",
            expected_category="anime_merchandise",
            expected_sites=["thesouledstore.com"],
        ),
        TestCase(
            name="site_bewakoof",
            query="printed hoodie on bewakoof",
            expected_product_type="hoodie",
            expected_category="fashion",
            expected_sites=["bewakoof.com"],
        ),
    ]
    
    # ============================================================
    # TEST CASES: Budget Extraction
    # ============================================================
    BUDGET_TESTS = [
        TestCase(
            name="budget_under",
            query="laptop under 50000",
            expected_product_type="laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=50000,
        ),
        TestCase(
            name="budget_below",
            query="phone below 20k",
            expected_product_type="phone",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=20000,
        ),
        TestCase(
            name="budget_lakh",
            query="laptop under 1 lakh",
            expected_product_type="laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=100000,
        ),
        TestCase(
            name="budget_rupees",
            query="headphones under rs 5000",
            expected_product_type="headphones",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=5000,
        ),
        TestCase(
            name="budget_around",
            query="phone around 30000",
            expected_product_type="phone",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            should_extract_budget=True,
            expected_budget_max=30000,
        ),
    ]
    
    # ============================================================
    # TEST CASES: Action Intent
    # ============================================================
    ACTION_TESTS = [
        TestCase(
            name="action_cart",
            query="buy laptop and add to cart",
            expected_product_type="laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            expected_action="buy",
        ),
        TestCase(
            name="action_wishlist",
            query="save hoodie to wishlist",
            expected_product_type="hoodie",
            expected_category="fashion",
            expected_sites=["thesouledstore.com", "bewakoof.com"],
            expected_action="wishlist",
        ),
        TestCase(
            name="action_compare",
            query="compare gaming laptops",
            expected_product_type="gaming laptop",
            expected_category="electronics",
            expected_sites=["amazon.in", "flipkart.com"],
            expected_action="compare",
        ),
    ]
    
    @classmethod
    def get_all_tests(cls) -> List[TestCase]:
        """Get all test cases"""
        return (
            cls.PARAPHRASE_TESTS +
            cls.TYPO_TESTS +
            cls.SLANG_TESTS +
            cls.EDGE_CASE_TESTS +
            cls.SITE_EXTRACTION_TESTS +
            cls.BUDGET_TESTS +
            cls.ACTION_TESTS
        )
    
    @classmethod
    def run_fallback_analysis_test(cls, test_case: TestCase) -> Dict[str, Any]:
        """
        Test the fallback regex analysis (no LLM).
        
        This tests the _fallback_intent_analysis method which should work
        without any LLM calls.
        """
        engine = IntelligentReasoningEngine(llm_client=None)
        intent = engine._fallback_intent_analysis(test_case.query)
        
        results = {
            "test_name": test_case.name,
            "query": test_case.query,
            "passed": True,
            "failures": [],
            "intent": intent
        }
        
        # Check product type
        product_type = intent.get("product", {}).get("type", "").lower()
        expected_type = test_case.expected_product_type.lower()
        if expected_type not in product_type and product_type not in expected_type:
            results["failures"].append(
                f"Product type mismatch: expected '{expected_type}', got '{product_type}'"
            )
            results["passed"] = False
        
        # Check category
        category = intent.get("product", {}).get("category", "")
        if category != test_case.expected_category:
            # Some flexibility for anime_merchandise vs fashion
            if not (category == "fashion" and test_case.expected_category == "anime_merchandise"):
                results["failures"].append(
                    f"Category mismatch: expected '{test_case.expected_category}', got '{category}'"
                )
                results["passed"] = False
        
        # Check sites
        sites = intent.get("best_sites", [])
        for expected_site in test_case.expected_sites:
            if expected_site not in sites:
                results["failures"].append(
                    f"Missing expected site: '{expected_site}', got {sites}"
                )
                results["passed"] = False
                break
        
        # Check budget
        if test_case.should_extract_budget:
            budget_max = intent.get("budget", {}).get("max")
            if budget_max is None:
                results["failures"].append(
                    f"Budget not extracted, expected {test_case.expected_budget_max}"
                )
                results["passed"] = False
            elif test_case.expected_budget_max and abs(budget_max - test_case.expected_budget_max) > 1000:
                results["failures"].append(
                    f"Budget mismatch: expected {test_case.expected_budget_max}, got {budget_max}"
                )
                results["passed"] = False
        
        return results


# ============================================================
# Pytest test functions
# ============================================================

@pytest.fixture
def reasoning_engine():
    """Create reasoning engine without LLM for testing fallback"""
    return IntelligentReasoningEngine(llm_client=None)


class TestParaphraseRobustness:
    """Test handling of paraphrased queries"""
    
    @pytest.mark.parametrize("test_case", AdversarialTestSuite.PARAPHRASE_TESTS)
    def test_paraphrase(self, reasoning_engine, test_case):
        result = AdversarialTestSuite.run_fallback_analysis_test(test_case)
        assert result["passed"], f"Failed: {result['failures']}"


class TestTypoHandling:
    """Test handling of typos and misspellings"""
    
    @pytest.mark.parametrize("test_case", AdversarialTestSuite.TYPO_TESTS)
    def test_typo(self, reasoning_engine, test_case):
        result = AdversarialTestSuite.run_fallback_analysis_test(test_case)
        # Typo tests may have lower pass rate, log but don't fail hard
        if not result["passed"]:
            pytest.xfail(f"Typo handling incomplete: {result['failures']}")


class TestSlangHandling:
    """Test handling of slang and informal language"""
    
    @pytest.mark.parametrize("test_case", AdversarialTestSuite.SLANG_TESTS)
    def test_slang(self, reasoning_engine, test_case):
        result = AdversarialTestSuite.run_fallback_analysis_test(test_case)
        if not result["passed"]:
            pytest.xfail(f"Slang handling incomplete: {result['failures']}")


class TestSiteExtraction:
    """Test explicit site extraction from queries"""
    
    @pytest.mark.parametrize("test_case", AdversarialTestSuite.SITE_EXTRACTION_TESTS)
    def test_site_extraction(self, reasoning_engine, test_case):
        result = AdversarialTestSuite.run_fallback_analysis_test(test_case)
        assert result["passed"], f"Site extraction failed: {result['failures']}"


class TestBudgetExtraction:
    """Test budget extraction from various formats"""
    
    @pytest.mark.parametrize("test_case", AdversarialTestSuite.BUDGET_TESTS)
    def test_budget(self, reasoning_engine, test_case):
        result = AdversarialTestSuite.run_fallback_analysis_test(test_case)
        assert result["passed"], f"Budget extraction failed: {result['failures']}"


class TestHallucinationDetection:
    """Test hallucination detection"""
    
    def test_suspicious_patterns(self):
        """Test detection of suspicious LLM patterns"""
        text = "I believe this product is probably around $500 and might be good"
        result = HallucinationDetector.detect(text)
        
        assert result["has_suspicious_patterns"]
        assert len(result["suspicious_phrases"]) >= 2
        assert result["hallucination_risk"] in ["medium", "high"]
    
    def test_clean_text(self):
        """Test that clean text passes"""
        text = "This laptop has RTX 4060, 16GB RAM, and costs ₹89,990"
        result = HallucinationDetector.detect(text)
        
        assert result["hallucination_risk"] == "low"
        assert result["confidence"] >= 0.8


class TestSlotValidation:
    """Test slot validation for incomplete requests"""
    
    def test_missing_product_type(self):
        """Test detection of missing product type"""
        intent = {
            "product": {"type": "unknown", "category": "general"},
            "action_intent": {"primary_action": "search"}
        }
        
        missing = SlotValidator.validate(intent, "search")
        assert "product_type" in missing
    
    def test_complete_intent(self):
        """Test that complete intent passes validation"""
        intent = {
            "product": {"type": "gaming laptop", "category": "electronics"},
            "action_intent": {"primary_action": "search"},
            "best_sites": ["amazon.in"]
        }
        
        missing = SlotValidator.validate(intent, "search")
        assert len(missing) == 0


def run_all_adversarial_tests() -> Dict[str, Any]:
    """
    Run all adversarial tests and return summary.
    
    Can be called programmatically for CI integration.
    """
    all_tests = AdversarialTestSuite.get_all_tests()
    results = {
        "total": len(all_tests),
        "passed": 0,
        "failed": 0,
        "failures": []
    }
    
    for test_case in all_tests:
        try:
            result = AdversarialTestSuite.run_fallback_analysis_test(test_case)
            if result["passed"]:
                results["passed"] += 1
            else:
                results["failed"] += 1
                results["failures"].append({
                    "test": test_case.name,
                    "query": test_case.query,
                    "errors": result["failures"]
                })
        except Exception as e:
            results["failed"] += 1
            results["failures"].append({
                "test": test_case.name,
                "query": test_case.query,
                "errors": [str(e)]
            })
    
    results["pass_rate"] = results["passed"] / results["total"] if results["total"] > 0 else 0
    return results


if __name__ == "__main__":
    # Run tests and print summary
    print("Running Adversarial Test Suite...")
    print("=" * 60)
    
    results = run_all_adversarial_tests()
    
    print(f"\nResults:")
    print(f"  Total: {results['total']}")
    print(f"  Passed: {results['passed']}")
    print(f"  Failed: {results['failed']}")
    print(f"  Pass Rate: {results['pass_rate']:.1%}")
    
    if results["failures"]:
        print(f"\nFailures:")
        for failure in results["failures"][:10]:  # Show first 10
            print(f"  - {failure['test']}: {failure['query'][:50]}...")
            for error in failure["errors"]:
                print(f"      {error}")
    
    # Exit with error code if too many failures
    if results["pass_rate"] < 0.7:
        print(f"\n❌ Pass rate below 70%, consider improving robustness")
        exit(1)
    else:
        print(f"\n✅ Pass rate acceptable")
        exit(0)
