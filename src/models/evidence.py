"""
Evidence Metadata System

Provides evidence tracking for all factual claims made by the agent.
Every response should be backed by traceable evidence with confidence scores.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum
import hashlib
import uuid


class EvidenceSource(Enum):
    """Types of evidence sources"""
    WEB_SCRAPE = "web_scrape"          # Scraped from a website
    LLM_INFERENCE = "llm_inference"    # LLM-generated (lower confidence)
    USER_INPUT = "user_input"          # Provided by user
    CACHE = "cache"                     # From Elasticsearch cache
    API = "api"                         # From external API
    FALLBACK_REGEX = "fallback_regex"  # From regex-based fallback (high reliability)
    CONFIG = "config"                   # From configuration files


class ConfidenceLevel(Enum):
    """Confidence levels for evidence"""
    HIGH = "high"      # >= 0.8 - Verified, multi-source, or explicit user input
    MEDIUM = "medium"  # >= 0.6 - Single reliable source or strong LLM inference
    LOW = "low"        # < 0.6 - Unverified LLM inference or stale cache


@dataclass
class EvidenceItem:
    """
    Single piece of evidence supporting a claim.
    
    Attributes:
        id: Unique identifier for this evidence
        source: Type of evidence source
        snippet: Relevant text/data excerpt
        score: Confidence score (0.0 to 1.0)
        url: Source URL if applicable
        timestamp: When evidence was collected
        claim_supported: What claim this evidence supports
        metadata: Additional context (page title, selector used, etc.)
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    source: EvidenceSource = EvidenceSource.LLM_INFERENCE
    snippet: str = ""
    score: float = 0.5
    url: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    claim_supported: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def confidence_level(self) -> ConfidenceLevel:
        """Get confidence level based on score"""
        if self.score >= 0.8:
            return ConfidenceLevel.HIGH
        elif self.score >= 0.6:
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.LOW
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "id": self.id,
            "source": self.source.value,
            "snippet": self.snippet[:500],  # Truncate long snippets
            "score": round(self.score, 3),
            "confidence_level": self.confidence_level.value,
            "url": self.url,
            "timestamp": self.timestamp.isoformat(),
            "claim_supported": self.claim_supported,
            "metadata": self.metadata
        }


@dataclass
class EvidenceChain:
    """
    Collection of evidence supporting a response or claim.
    
    Used to track provenance of all factual statements.
    """
    evidence_items: List[EvidenceItem] = field(default_factory=list)
    aggregate_confidence: float = 0.0
    verification_status: str = "unverified"
    
    def add_evidence(self, evidence: EvidenceItem) -> None:
        """Add evidence item and recalculate aggregate confidence"""
        self.evidence_items.append(evidence)
        self._recalculate_confidence()
    
    def _recalculate_confidence(self) -> None:
        """Recalculate aggregate confidence from all evidence"""
        if not self.evidence_items:
            self.aggregate_confidence = 0.0
            return
        
        # Weighted average based on source reliability
        source_weights = {
            EvidenceSource.USER_INPUT: 1.0,
            EvidenceSource.WEB_SCRAPE: 0.9,
            EvidenceSource.API: 0.85,
            EvidenceSource.FALLBACK_REGEX: 0.8,
            EvidenceSource.CACHE: 0.7,
            EvidenceSource.CONFIG: 0.6,
            EvidenceSource.LLM_INFERENCE: 0.5,
        }
        
        total_weight = 0.0
        weighted_sum = 0.0
        
        for item in self.evidence_items:
            weight = source_weights.get(item.source, 0.5)
            weighted_sum += item.score * weight
            total_weight += weight
        
        self.aggregate_confidence = weighted_sum / total_weight if total_weight > 0 else 0.0
        
        # Update verification status
        if self.aggregate_confidence >= 0.8:
            self.verification_status = "verified"
        elif self.aggregate_confidence >= 0.6:
            self.verification_status = "partially_verified"
        else:
            self.verification_status = "unverified"
    
    @property
    def has_web_evidence(self) -> bool:
        """Check if chain has web-scraped evidence"""
        return any(e.source == EvidenceSource.WEB_SCRAPE for e in self.evidence_items)
    
    @property
    def has_llm_only(self) -> bool:
        """Check if chain only has LLM inference (hallucination risk)"""
        return all(e.source == EvidenceSource.LLM_INFERENCE for e in self.evidence_items)
    
    def get_primary_evidence(self) -> Optional[EvidenceItem]:
        """Get highest confidence evidence item"""
        if not self.evidence_items:
            return None
        return max(self.evidence_items, key=lambda e: e.score)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "evidence": [e.to_dict() for e in self.evidence_items],
            "aggregate_confidence": round(self.aggregate_confidence, 3),
            "verification_status": self.verification_status,
            "evidence_count": len(self.evidence_items),
            "has_web_evidence": self.has_web_evidence,
            "hallucination_risk": self.has_llm_only
        }


class EvidenceCollector:
    """
    Utility class to collect and attach evidence during agent execution.
    
    Usage:
        collector = EvidenceCollector()
        collector.add_scraped_evidence("Product title", "iPhone 15", url="https://amazon.in/...")
        collector.add_llm_evidence("Price analysis", "Best value at 80% budget utilization")
        evidence_chain = collector.finalize()
    """
    
    def __init__(self):
        self.chain = EvidenceChain()
        self._claim_map: Dict[str, List[str]] = {}  # claim -> evidence IDs
    
    def add_scraped_evidence(
        self, 
        claim: str, 
        snippet: str, 
        url: str,
        selector: Optional[str] = None,
        confidence: float = 0.9
    ) -> str:
        """Add evidence from web scraping"""
        evidence = EvidenceItem(
            source=EvidenceSource.WEB_SCRAPE,
            snippet=snippet,
            score=confidence,
            url=url,
            claim_supported=claim,
            metadata={
                "selector": selector,
                "scrape_method": "playwright"
            }
        )
        self.chain.add_evidence(evidence)
        self._track_claim(claim, evidence.id)
        return evidence.id
    
    def add_llm_evidence(
        self, 
        claim: str, 
        reasoning: str,
        model: Optional[str] = None,
        confidence: float = 0.6
    ) -> str:
        """Add evidence from LLM inference"""
        evidence = EvidenceItem(
            source=EvidenceSource.LLM_INFERENCE,
            snippet=reasoning,
            score=confidence,
            claim_supported=claim,
            metadata={
                "model": model or "unknown",
                "type": "inference"
            }
        )
        self.chain.add_evidence(evidence)
        self._track_claim(claim, evidence.id)
        return evidence.id
    
    def add_cache_evidence(
        self, 
        claim: str, 
        data: Dict[str, Any],
        cache_age_hours: float,
        confidence: float = 0.7
    ) -> str:
        """Add evidence from cache"""
        # Reduce confidence for stale cache
        if cache_age_hours > 12:
            confidence *= 0.8
        if cache_age_hours > 24:
            confidence *= 0.7
        
        evidence = EvidenceItem(
            source=EvidenceSource.CACHE,
            snippet=str(data)[:500],
            score=confidence,
            claim_supported=claim,
            metadata={
                "cache_age_hours": cache_age_hours,
                "cache_type": "elasticsearch"
            }
        )
        self.chain.add_evidence(evidence)
        self._track_claim(claim, evidence.id)
        return evidence.id
    
    def add_regex_evidence(
        self, 
        claim: str, 
        extracted_value: str,
        pattern: str,
        confidence: float = 0.85
    ) -> str:
        """Add evidence from regex extraction (fallback)"""
        evidence = EvidenceItem(
            source=EvidenceSource.FALLBACK_REGEX,
            snippet=extracted_value,
            score=confidence,
            claim_supported=claim,
            metadata={
                "pattern": pattern,
                "method": "regex_fallback"
            }
        )
        self.chain.add_evidence(evidence)
        self._track_claim(claim, evidence.id)
        return evidence.id
    
    def add_user_evidence(
        self, 
        claim: str, 
        user_input: str
    ) -> str:
        """Add evidence from user input (highest confidence)"""
        evidence = EvidenceItem(
            source=EvidenceSource.USER_INPUT,
            snippet=user_input,
            score=1.0,  # User input is always trusted
            claim_supported=claim,
            metadata={
                "type": "user_provided"
            }
        )
        self.chain.add_evidence(evidence)
        self._track_claim(claim, evidence.id)
        return evidence.id
    
    def _track_claim(self, claim: str, evidence_id: str) -> None:
        """Track which evidence supports which claims"""
        if claim not in self._claim_map:
            self._claim_map[claim] = []
        self._claim_map[claim].append(evidence_id)
    
    def get_evidence_for_claim(self, claim: str) -> List[EvidenceItem]:
        """Get all evidence supporting a specific claim"""
        evidence_ids = self._claim_map.get(claim, [])
        return [e for e in self.chain.evidence_items if e.id in evidence_ids]
    
    def finalize(self) -> EvidenceChain:
        """Finalize and return the evidence chain"""
        return self.chain
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert collector state to dictionary"""
        return {
            "evidence_chain": self.chain.to_dict(),
            "claim_map": {
                claim: [
                    next(
                        (e.to_dict() for e in self.chain.evidence_items if e.id == eid),
                        None
                    )
                    for eid in eids
                ]
                for claim, eids in self._claim_map.items()
            }
        }


def create_evidence_for_product(
    product: Dict[str, Any],
    source_url: str,
    scrape_confidence: float = 0.9
) -> EvidenceCollector:
    """
    Create evidence collector for a scraped product.
    
    Args:
        product: Product data dictionary
        source_url: URL where product was scraped from
        scrape_confidence: Base confidence for scraping
    
    Returns:
        EvidenceCollector with product evidence attached
    """
    collector = EvidenceCollector()
    
    # Add evidence for each product field
    if product.get("title"):
        collector.add_scraped_evidence(
            claim="product_title",
            snippet=product["title"],
            url=source_url,
            confidence=scrape_confidence
        )
    
    if product.get("price") or product.get("price_raw"):
        price = product.get("price_raw") or product.get("price")
        collector.add_scraped_evidence(
            claim="product_price",
            snippet=str(price),
            url=source_url,
            confidence=scrape_confidence
        )
    
    if product.get("rating"):
        collector.add_scraped_evidence(
            claim="product_rating",
            snippet=str(product["rating"]),
            url=source_url,
            confidence=scrape_confidence * 0.95  # Slightly lower - ratings can change
        )
    
    if product.get("specs"):
        collector.add_scraped_evidence(
            claim="product_specifications",
            snippet=str(product["specs"]),
            url=source_url,
            confidence=scrape_confidence
        )
    
    return collector


def requires_evidence(confidence_threshold: float = 0.6):
    """
    Decorator to mark functions that should collect evidence.
    
    Usage:
        @requires_evidence(confidence_threshold=0.7)
        async def get_product_recommendation(query: str) -> Dict[str, Any]:
            ...
    """
    def decorator(func):
        func._requires_evidence = True
        func._confidence_threshold = confidence_threshold
        return func
    return decorator
