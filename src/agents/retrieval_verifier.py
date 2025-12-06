"""
Retrieval Verification Loop

Implements verification of retrieved information to detect and prevent hallucinations.
Ensures all factual claims are backed by scraped evidence before being returned.
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime

from ..models.evidence import EvidenceCollector, EvidenceSource, EvidenceChain
from ..models.confidence import ConfidenceScore, ConfidenceCalculator
from ..utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class VerificationResult:
    """Result of verification check"""
    passed: bool
    claim: str
    source_evidence: Optional[str] = None
    confidence: float = 0.0
    method: str = "none"  # "exact_match", "fuzzy_match", "llm_verify", "unverified"
    warning: Optional[str] = None


@dataclass
class RetrievalVerifier:
    """
    Verifies that LLM outputs are grounded in retrieved evidence.
    
    Key responsibilities:
    1. Compare LLM claims against scraped data
    2. Flag potential hallucinations
    3. Track verification coverage
    4. Provide confidence adjustments
    """
    
    evidence_collector: EvidenceCollector = field(default_factory=EvidenceCollector)
    scraped_data: Dict[str, Any] = field(default_factory=dict)
    verified_claims: List[VerificationResult] = field(default_factory=list)
    
    def add_scraped_data(
        self, 
        data_type: str, 
        data: Any, 
        url: str = "",
        selector: str = ""
    ) -> None:
        """
        Add scraped data that can be used for verification.
        
        Args:
            data_type: Type of data (e.g., "product_title", "price", "rating")
            data: The actual scraped data
            url: Source URL
            selector: CSS selector used
        """
        if data_type not in self.scraped_data:
            self.scraped_data[data_type] = []
        
        self.scraped_data[data_type].append({
            "value": data,
            "url": url,
            "selector": selector,
            "timestamp": datetime.now().isoformat()
        })
        
        # Also add to evidence collector
        self.evidence_collector.add_scraped_evidence(
            claim=data_type,
            snippet=str(data)[:500],
            url=url,
            selector=selector,
            confidence=0.9
        )
    
    def verify_claim(
        self, 
        claim_type: str, 
        claimed_value: Any,
        tolerance: float = 0.1  # For numeric comparisons
    ) -> VerificationResult:
        """
        Verify a claim against scraped data.
        
        Args:
            claim_type: Type of claim (e.g., "product_title", "price")
            claimed_value: The value being claimed
            tolerance: Tolerance for numeric comparisons (10% default)
        
        Returns:
            VerificationResult indicating if claim is verified
        """
        if claim_type not in self.scraped_data:
            return VerificationResult(
                passed=False,
                claim=f"{claim_type}: {claimed_value}",
                method="unverified",
                warning=f"No scraped data available for {claim_type}"
            )
        
        scraped_items = self.scraped_data[claim_type]
        
        for item in scraped_items:
            scraped_value = item["value"]
            
            # Exact match for strings
            if isinstance(claimed_value, str) and isinstance(scraped_value, str):
                if self._string_match(claimed_value, scraped_value):
                    result = VerificationResult(
                        passed=True,
                        claim=f"{claim_type}: {claimed_value}",
                        source_evidence=str(scraped_value)[:200],
                        confidence=0.95,
                        method="exact_match"
                    )
                    self.verified_claims.append(result)
                    return result
                
                # Fuzzy match
                if self._fuzzy_match(claimed_value, scraped_value):
                    result = VerificationResult(
                        passed=True,
                        claim=f"{claim_type}: {claimed_value}",
                        source_evidence=str(scraped_value)[:200],
                        confidence=0.8,
                        method="fuzzy_match"
                    )
                    self.verified_claims.append(result)
                    return result
            
            # Numeric comparison with tolerance
            if isinstance(claimed_value, (int, float)) and isinstance(scraped_value, (int, float)):
                if abs(claimed_value - scraped_value) <= scraped_value * tolerance:
                    result = VerificationResult(
                        passed=True,
                        claim=f"{claim_type}: {claimed_value}",
                        source_evidence=str(scraped_value),
                        confidence=0.9,
                        method="numeric_match"
                    )
                    self.verified_claims.append(result)
                    return result
        
        # No match found
        result = VerificationResult(
            passed=False,
            claim=f"{claim_type}: {claimed_value}",
            method="unverified",
            warning=f"Claimed {claim_type} '{claimed_value}' not found in scraped data"
        )
        self.verified_claims.append(result)
        return result
    
    def verify_product(self, product: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        """
        Verify all claims in a product recommendation.
        
        Args:
            product: Product dictionary with title, price, rating, etc.
        
        Returns:
            Tuple of (verified_product, list of warnings)
        """
        warnings = []
        verified_product = product.copy()
        
        # Verify title
        if product.get("title"):
            result = self.verify_claim("product_title", product["title"])
            if not result.passed:
                warnings.append(f"⚠️ Product title not verified: {result.warning}")
                verified_product["_title_verified"] = False
            else:
                verified_product["_title_verified"] = True
                verified_product["_title_confidence"] = result.confidence
        
        # Verify price
        if product.get("price") or product.get("price_value"):
            price = product.get("price_value") or self._extract_price(product.get("price", ""))
            if price:
                result = self.verify_claim("price", price)
                if not result.passed:
                    warnings.append(f"⚠️ Price not verified: {result.warning}")
                    verified_product["_price_verified"] = False
                else:
                    verified_product["_price_verified"] = True
        
        # Verify rating
        if product.get("rating"):
            result = self.verify_claim("rating", product["rating"], tolerance=0.2)
            if not result.passed:
                warnings.append(f"⚠️ Rating not verified: {result.warning}")
                verified_product["_rating_verified"] = False
            else:
                verified_product["_rating_verified"] = True
        
        # Add verification metadata
        verified_product["_verification_summary"] = {
            "total_claims": len(self.verified_claims),
            "verified": sum(1 for v in self.verified_claims if v.passed),
            "unverified": sum(1 for v in self.verified_claims if not v.passed),
            "warnings": warnings
        }
        
        return verified_product, warnings
    
    def verify_llm_response(
        self, 
        llm_output: Dict[str, Any],
        expected_fields: List[str] = None
    ) -> Dict[str, Any]:
        """
        Verify LLM-generated response against scraped data.
        
        Args:
            llm_output: LLM's JSON response
            expected_fields: Fields that should be verified
        
        Returns:
            Annotated LLM output with verification status
        """
        expected_fields = expected_fields or ["product", "price", "rating", "recommendation"]
        result = llm_output.copy()
        result["_verification"] = {}
        
        for field in expected_fields:
            if field in llm_output:
                value = llm_output[field]
                
                # Nested product object
                if field == "product" and isinstance(value, dict):
                    verified, warnings = self.verify_product(value)
                    result[field] = verified
                    result["_verification"]["product"] = {
                        "verified": verified.get("_title_verified", False),
                        "warnings": warnings
                    }
                else:
                    # Simple field verification
                    ver_result = self.verify_claim(field, value)
                    result["_verification"][field] = {
                        "verified": ver_result.passed,
                        "confidence": ver_result.confidence,
                        "method": ver_result.method
                    }
        
        return result
    
    def get_verification_summary(self) -> Dict[str, Any]:
        """Get summary of all verification results"""
        total = len(self.verified_claims)
        passed = sum(1 for v in self.verified_claims if v.passed)
        
        return {
            "total_claims_checked": total,
            "verified": passed,
            "unverified": total - passed,
            "verification_rate": passed / total if total > 0 else 0.0,
            "methods_used": list(set(v.method for v in self.verified_claims)),
            "warnings": [v.warning for v in self.verified_claims if v.warning]
        }
    
    def get_evidence_chain(self) -> EvidenceChain:
        """Get the evidence chain with all collected evidence"""
        return self.evidence_collector.finalize()
    
    def calculate_confidence(self) -> ConfidenceScore:
        """Calculate confidence score based on verification results"""
        summary = self.get_verification_summary()
        verification_rate = summary["verification_rate"]
        
        # Adjust confidence based on verification
        evidence_chain = self.get_evidence_chain()
        
        return ConfidenceCalculator.calculate(
            evidence_chain=evidence_chain,
            retrieval_success=len(self.scraped_data) > 0,
            products_found=len(self.scraped_data.get("product_title", [])),
            llm_confidence=0.6 + (verification_rate * 0.3),  # Boost if verified
            is_cached=False,
            sources=list(self.scraped_data.keys())
        )
    
    # Helper methods
    
    def _string_match(self, claimed: str, scraped: str) -> bool:
        """Check if strings match (case-insensitive, normalized)"""
        claimed_norm = self._normalize_string(claimed)
        scraped_norm = self._normalize_string(scraped)
        return claimed_norm == scraped_norm or claimed_norm in scraped_norm
    
    def _fuzzy_match(self, claimed: str, scraped: str, threshold: float = 0.8) -> bool:
        """Check if strings are similar enough (fuzzy match)"""
        claimed_norm = self._normalize_string(claimed)
        scraped_norm = self._normalize_string(scraped)
        
        # Simple word overlap ratio
        claimed_words = set(claimed_norm.split())
        scraped_words = set(scraped_norm.split())
        
        if not claimed_words:
            return False
        
        overlap = len(claimed_words & scraped_words)
        ratio = overlap / len(claimed_words)
        
        return ratio >= threshold
    
    def _normalize_string(self, s: str) -> str:
        """Normalize string for comparison"""
        # Lowercase, remove extra whitespace, remove special chars
        s = s.lower().strip()
        s = re.sub(r'\s+', ' ', s)
        s = re.sub(r'[^\w\s]', '', s)
        return s
    
    def _extract_price(self, price_str: str) -> Optional[float]:
        """Extract numeric price from price string"""
        if not price_str:
            return None
        
        # Remove currency symbols and commas
        cleaned = re.sub(r'[₹$€£,]', '', str(price_str))
        match = re.search(r'[\d.]+', cleaned)
        if match:
            try:
                return float(match.group())
            except ValueError:
                pass
        return None


def create_verification_loop(scraped_products: List[Dict[str, Any]], source_url: str = "") -> RetrievalVerifier:
    """
    Create a verification loop with scraped product data.
    
    Args:
        scraped_products: List of products scraped from the web
        source_url: Base URL of the source
    
    Returns:
        RetrievalVerifier with pre-loaded scraped data
    """
    verifier = RetrievalVerifier()
    
    for product in scraped_products:
        product_url = product.get("url", source_url)
        
        if product.get("title"):
            verifier.add_scraped_data("product_title", product["title"], url=product_url)
        
        if product.get("price") or product.get("price_raw"):
            price = product.get("price_raw") or product.get("price")
            verifier.add_scraped_data("price", price, url=product_url)
            
            # Also add numeric price
            price_value = product.get("price_value") or verifier._extract_price(str(price))
            if price_value:
                verifier.add_scraped_data("price_numeric", price_value, url=product_url)
        
        if product.get("rating"):
            verifier.add_scraped_data("rating", product["rating"], url=product_url)
        
        if product.get("reviews_count"):
            verifier.add_scraped_data("reviews_count", product["reviews_count"], url=product_url)
    
    return verifier


class HallucinationDetector:
    """
    Detect potential hallucinations in LLM outputs.
    
    Checks for:
    1. Claims not grounded in scraped data
    2. Fabricated product names/prices
    3. Invented specifications
    4. Made-up URLs
    """
    
    # Common hallucination patterns
    SUSPICIOUS_PATTERNS = [
        r"I believe",
        r"I think",
        r"probably",
        r"might be",
        r"could be around",
        r"approximately \$?\d+",  # Vague prices
        r"about \d+ stars",  # Vague ratings
        r"various|several|multiple",  # Vague quantities
    ]
    
    @classmethod
    def detect(
        cls, 
        text: str, 
        scraped_context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Detect potential hallucinations in text.
        
        Args:
            text: Text to analyze
            scraped_context: Available scraped data for grounding
        
        Returns:
            Detection result with confidence and flags
        """
        result = {
            "has_suspicious_patterns": False,
            "suspicious_phrases": [],
            "ungrounded_claims": [],
            "hallucination_risk": "low",
            "confidence": 0.9
        }
        
        # Check for suspicious patterns
        for pattern in cls.SUSPICIOUS_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                result["suspicious_phrases"].extend(matches)
                result["has_suspicious_patterns"] = True
        
        # Adjust risk level
        if len(result["suspicious_phrases"]) > 3:
            result["hallucination_risk"] = "high"
            result["confidence"] = 0.5
        elif len(result["suspicious_phrases"]) > 0:
            result["hallucination_risk"] = "medium"
            result["confidence"] = 0.7
        
        # Check for ungrounded claims if context provided
        if scraped_context:
            # Extract potential product references
            price_pattern = r'₹\s*[\d,]+(?:\.\d+)?|Rs\.?\s*[\d,]+(?:\.\d+)?'
            prices_in_text = re.findall(price_pattern, text)
            
            scraped_prices = set()
            for p in scraped_context.get("products", []):
                if p.get("price"):
                    scraped_prices.add(str(p["price"]).lower())
                if p.get("price_raw"):
                    scraped_prices.add(str(p["price_raw"]).lower())
            
            for price in prices_in_text:
                normalized = price.lower().replace(" ", "")
                if not any(normalized in sp or sp in normalized for sp in scraped_prices):
                    result["ungrounded_claims"].append(f"Price {price} not in scraped data")
                    result["hallucination_risk"] = "high"
                    result["confidence"] = 0.4
        
        return result
    
    @classmethod
    def is_safe_response(cls, response: Dict[str, Any], threshold: float = 0.6) -> bool:
        """
        Quick check if a response is safe (low hallucination risk).
        
        Args:
            response: LLM response to check
            threshold: Minimum confidence threshold
        
        Returns:
            True if response appears safe
        """
        # Convert response to text for analysis
        text = str(response.get("recommendation", ""))
        text += str(response.get("reasoning", ""))
        
        detection = cls.detect(text)
        return detection["confidence"] >= threshold
