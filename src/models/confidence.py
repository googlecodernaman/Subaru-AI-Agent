"""
Confidence Scoring and Fallback System

Provides confidence calculation, threshold enforcement, and fallback templates
for handling uncertain or incomplete responses.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Callable
from enum import Enum
import re

from .evidence import EvidenceChain, EvidenceSource, ConfidenceLevel


class FallbackReason(Enum):
    """Reasons for triggering fallback behavior"""
    LOW_CONFIDENCE = "low_confidence"
    MISSING_EVIDENCE = "missing_evidence"
    MISSING_REQUIRED_SLOT = "missing_required_slot"
    HALLUCINATION_DETECTED = "hallucination_detected"
    TIMEOUT = "timeout"
    PARSE_ERROR = "parse_error"
    LLM_FAILURE = "llm_failure"
    NO_PRODUCTS_FOUND = "no_products_found"
    SITE_UNAVAILABLE = "site_unavailable"


@dataclass
class ConfidenceScore:
    """
    Comprehensive confidence score with component breakdown.
    """
    overall: float = 0.0
    
    # Component scores (all 0.0 to 1.0)
    evidence_score: float = 0.0      # From evidence chain
    retrieval_score: float = 0.0     # From search/scrape success
    llm_score: float = 0.0           # LLM confidence in its output
    freshness_score: float = 0.0     # Data recency
    consistency_score: float = 0.0   # Cross-source agreement
    
    # Metadata
    is_cached: bool = False
    cache_age_hours: float = 0.0
    sources_count: int = 0
    
    @property
    def confidence_level(self) -> ConfidenceLevel:
        """Get confidence level based on overall score"""
        if self.overall >= 0.8:
            return ConfidenceLevel.HIGH
        elif self.overall >= 0.6:
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.LOW
    
    @property
    def should_fallback(self) -> bool:
        """Check if confidence is too low and fallback is needed"""
        return self.overall < 0.5
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall": round(self.overall, 3),
            "confidence_level": self.confidence_level.value,
            "components": {
                "evidence": round(self.evidence_score, 3),
                "retrieval": round(self.retrieval_score, 3),
                "llm": round(self.llm_score, 3),
                "freshness": round(self.freshness_score, 3),
                "consistency": round(self.consistency_score, 3)
            },
            "metadata": {
                "is_cached": self.is_cached,
                "cache_age_hours": self.cache_age_hours,
                "sources_count": self.sources_count
            },
            "should_fallback": self.should_fallback
        }


class ConfidenceCalculator:
    """
    Calculate confidence scores based on multiple signals.
    """
    
    # Weights for different components
    WEIGHTS = {
        "evidence": 0.30,
        "retrieval": 0.25,
        "llm": 0.20,
        "freshness": 0.15,
        "consistency": 0.10
    }
    
    @classmethod
    def calculate(
        cls,
        evidence_chain: Optional[EvidenceChain] = None,
        retrieval_success: bool = True,
        products_found: int = 0,
        llm_confidence: float = 0.6,
        is_cached: bool = False,
        cache_age_hours: float = 0.0,
        sources: List[str] = None
    ) -> ConfidenceScore:
        """
        Calculate comprehensive confidence score.
        
        Args:
            evidence_chain: Evidence supporting the response
            retrieval_success: Whether search/scrape was successful
            products_found: Number of products found
            llm_confidence: LLM's reported confidence
            is_cached: Whether data came from cache
            cache_age_hours: Age of cached data
            sources: List of data sources used
        """
        score = ConfidenceScore(
            is_cached=is_cached,
            cache_age_hours=cache_age_hours,
            sources_count=len(sources) if sources else 0
        )
        
        # 1. Evidence score
        if evidence_chain:
            score.evidence_score = evidence_chain.aggregate_confidence
            if evidence_chain.has_llm_only:
                score.evidence_score *= 0.7  # Penalize LLM-only evidence
        else:
            score.evidence_score = 0.3  # Low default without evidence
        
        # 2. Retrieval score
        if retrieval_success and products_found > 0:
            if products_found >= 10:
                score.retrieval_score = 1.0
            elif products_found >= 5:
                score.retrieval_score = 0.85
            elif products_found >= 1:
                score.retrieval_score = 0.7
            else:
                score.retrieval_score = 0.4
        else:
            score.retrieval_score = 0.2
        
        # 3. LLM score
        score.llm_score = min(1.0, max(0.0, llm_confidence))
        
        # 4. Freshness score
        if is_cached:
            if cache_age_hours <= 1:
                score.freshness_score = 0.95
            elif cache_age_hours <= 6:
                score.freshness_score = 0.85
            elif cache_age_hours <= 12:
                score.freshness_score = 0.7
            elif cache_age_hours <= 24:
                score.freshness_score = 0.5
            else:
                score.freshness_score = 0.3
        else:
            score.freshness_score = 1.0  # Fresh data
        
        # 5. Consistency score (multiple sources agreeing)
        sources_count = len(sources) if sources else 1
        if sources_count >= 3:
            score.consistency_score = 1.0
        elif sources_count >= 2:
            score.consistency_score = 0.8
        else:
            score.consistency_score = 0.6
        
        # Calculate weighted overall score
        score.overall = (
            cls.WEIGHTS["evidence"] * score.evidence_score +
            cls.WEIGHTS["retrieval"] * score.retrieval_score +
            cls.WEIGHTS["llm"] * score.llm_score +
            cls.WEIGHTS["freshness"] * score.freshness_score +
            cls.WEIGHTS["consistency"] * score.consistency_score
        )
        
        return score


@dataclass
class FallbackResponse:
    """
    Fallback response when confidence is too low or slots are missing.
    """
    message: str
    reason: FallbackReason
    missing_slots: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    partial_data: Optional[Dict[str, Any]] = None
    confidence: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "fallback": True,
            "message": self.message,
            "reason": self.reason.value,
            "missing_slots": self.missing_slots,
            "suggestions": self.suggestions,
            "partial_data": self.partial_data,
            "confidence": round(self.confidence, 3)
        }


class FallbackTemplates:
    """
    Template responses for different fallback scenarios.
    """
    
    @staticmethod
    def ask_missing_slot(missing_slots: List[str], context: str = "") -> FallbackResponse:
        """Generate response asking for missing information"""
        slot_questions = {
            "site": "Which website would you like me to search? (Amazon, Flipkart, Myntra, etc.)",
            "product_type": "What type of product are you looking for?",
            "budget": "What's your budget range for this purchase?",
            "brand": "Do you have any brand preferences?",
            "size": "What size do you need?",
            "color": "Do you have a color preference?",
            "specifications": "Are there any specific features or specifications you need?",
        }
        
        questions = [slot_questions.get(slot, f"Please specify the {slot}") for slot in missing_slots]
        
        message = "I need a bit more information to find the right product for you:\n"
        message += "\n".join(f"• {q}" for q in questions)
        
        return FallbackResponse(
            message=message,
            reason=FallbackReason.MISSING_REQUIRED_SLOT,
            missing_slots=missing_slots,
            suggestions=[
                "Try adding more details like: 'RTX 4060 gaming laptop under 100000 on Amazon'",
                "Specify your preferred site: 'on Amazon', 'on Flipkart'"
            ]
        )
    
    @staticmethod
    def low_confidence_response(
        partial_data: Dict[str, Any],
        confidence: float,
        reason: str = ""
    ) -> FallbackResponse:
        """Generate cautious response when confidence is low"""
        message = "I found some results, but I'm not fully confident in this recommendation. "
        
        if confidence < 0.3:
            message += "The search results may not be accurate. Please verify before purchasing."
        elif confidence < 0.5:
            message += "Consider reviewing these options carefully or refining your search."
        else:
            message += "These results look promising but double-check the specifications."
        
        if reason:
            message += f"\n\nNote: {reason}"
        
        return FallbackResponse(
            message=message,
            reason=FallbackReason.LOW_CONFIDENCE,
            partial_data=partial_data,
            confidence=confidence,
            suggestions=[
                "Try being more specific with your requirements",
                "Add price range or brand preferences",
                "Specify the exact model if you know it"
            ]
        )
    
    @staticmethod
    def no_products_found(query: str, site: str = "") -> FallbackResponse:
        """Generate response when no products match the criteria"""
        message = f"I couldn't find products matching '{query}'"
        if site:
            message += f" on {site}"
        message += "."
        
        return FallbackResponse(
            message=message,
            reason=FallbackReason.NO_PRODUCTS_FOUND,
            suggestions=[
                "Try broader search terms",
                "Remove some filters or constraints",
                "Try a different website",
                "Check if the product exists with a different name"
            ]
        )
    
    @staticmethod
    def site_error(site: str, error_type: str = "unavailable") -> FallbackResponse:
        """Generate response when site is unavailable"""
        messages = {
            "unavailable": f"The website {site} is currently unavailable. Please try again later.",
            "login_required": f"Login is required to access {site}. Please configure your credentials.",
            "blocked": f"Access to {site} was blocked. The site may have anti-bot protection.",
            "timeout": f"Connection to {site} timed out. The site might be slow or unresponsive."
        }
        
        return FallbackResponse(
            message=messages.get(error_type, f"Error accessing {site}"),
            reason=FallbackReason.SITE_UNAVAILABLE,
            suggestions=[
                "Try a different website",
                "Check your internet connection",
                "Try again in a few minutes"
            ]
        )
    
    @staticmethod
    def llm_failure(fallback_used: bool = True) -> FallbackResponse:
        """Generate response when LLM analysis fails"""
        if fallback_used:
            message = "I'm using simplified analysis since the AI service is temporarily unavailable. Results may be less accurate."
        else:
            message = "The AI analysis service is currently unavailable. Please try again later."
        
        return FallbackResponse(
            message=message,
            reason=FallbackReason.LLM_FAILURE,
            suggestions=[
                "Try a simpler query",
                "Specify the product more directly",
                "Try again in a few moments"
            ]
        )
    
    @staticmethod
    def hallucination_warning(claim: str, evidence_score: float) -> FallbackResponse:
        """Generate warning when potential hallucination is detected"""
        message = f"⚠️ The information about '{claim}' may not be accurate (confidence: {evidence_score:.0%}). "
        message += "Please verify this information directly on the product page."
        
        return FallbackResponse(
            message=message,
            reason=FallbackReason.HALLUCINATION_DETECTED,
            confidence=evidence_score,
            suggestions=[
                "Click the product link to verify details",
                "Check multiple sources for this information",
                "Verify with customer reviews"
            ]
        )


class SlotValidator:
    """
    Validate that required slots are present in user intent.
    """
    
    REQUIRED_SLOTS = {
        "search": ["product_type"],
        "buy": ["product_type", "budget"],
        "wishlist": ["product_type"],
        "compare": ["product_type"]
    }
    
    OPTIONAL_SLOTS = ["site", "brand", "size", "color", "specifications", "rating_threshold"]
    
    @classmethod
    def validate(cls, intent: Dict[str, Any], action: str = "search") -> List[str]:
        """
        Validate intent has required slots for the action.
        
        Returns list of missing slots.
        """
        missing = []
        
        required = cls.REQUIRED_SLOTS.get(action, ["product_type"])
        
        for slot in required:
            if slot == "product_type":
                product = intent.get("product", {})
                if not product.get("type") or product.get("type") == "unknown":
                    missing.append("product_type")
            elif slot == "budget":
                budget = intent.get("budget", {})
                if not budget.get("max") and not budget.get("optimal_range"):
                    # Budget is soft-required for buy action, just log it
                    pass
            elif slot == "site":
                if not intent.get("best_sites"):
                    missing.append("site")
        
        return missing
    
    @classmethod
    def extract_missing_from_query(cls, query: str, intent: Dict[str, Any]) -> List[str]:
        """
        Identify which slots might be missing based on query analysis.
        """
        missing = []
        query_lower = query.lower()
        
        # Check if product type is vague
        product_type = intent.get("product", {}).get("type", "")
        if not product_type or product_type in ["product", "item", "thing", "unknown"]:
            missing.append("product_type")
        
        # Check if site preference could be clearer
        if not intent.get("explicit_site_requested") and len(intent.get("best_sites", [])) > 1:
            # User didn't specify a site and we're guessing
            if "site" not in missing:
                pass  # Site is optional, just note it
        
        # Check for ambiguous budget
        budget = intent.get("budget", {})
        if any(w in query_lower for w in ["around", "about", "roughly", "approximately"]):
            if budget.get("max") and not budget.get("optimal_range"):
                # Budget is approximate, might need clarification
                pass
        
        return missing


def should_use_fallback(
    confidence_score: ConfidenceScore,
    evidence_chain: Optional[EvidenceChain],
    intent: Dict[str, Any],
    products_found: int
) -> Optional[FallbackResponse]:
    """
    Determine if a fallback response should be used.
    
    Returns a FallbackResponse if fallback is needed, None otherwise.
    """
    action = intent.get("action_intent", {}).get("primary_action", "search")
    
    # 1. Check for missing required slots
    missing_slots = SlotValidator.validate(intent, action)
    if missing_slots:
        return FallbackTemplates.ask_missing_slot(missing_slots)
    
    # 2. Check for no products found
    if products_found == 0:
        query = " ".join(intent.get("product", {}).get("search_keywords", ["product"]))
        sites = intent.get("best_sites", [])
        site = sites[0] if sites else ""
        return FallbackTemplates.no_products_found(query, site)
    
    # 3. Check for low confidence
    if confidence_score.should_fallback:
        return FallbackTemplates.low_confidence_response(
            partial_data={"products_found": products_found},
            confidence=confidence_score.overall,
            reason="Confidence score below threshold"
        )
    
    # 4. Check for hallucination risk
    if evidence_chain and evidence_chain.has_llm_only and confidence_score.overall < 0.6:
        return FallbackTemplates.hallucination_warning(
            claim="product recommendation",
            evidence_score=confidence_score.evidence_score
        )
    
    return None  # No fallback needed
