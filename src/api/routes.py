"""
API routes for Browsing AI Agent
"""
import uuid
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
import uuid
from ..agents.real_intelligent_orchestrator import RealIntelligentOrchestrator
from ..agents.unified_orchestrator import UnifiedOrchestrator
from ..models.evidence import EvidenceCollector, EvidenceSource, ConfidenceLevel
from ..utils.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()

# Pydantic models for request/response validation
class CommandOptions(BaseModel):
    """Options for command execution"""
    site: Optional[str] = Field(None, description="Target site: amazon|flipkart|blinkit")
    demo: bool = Field(False, description="Run in demo mode with headed browser")
    dry_run: bool = Field(False, description="Return plan only, do not execute")

class CommandRequest(BaseModel):
    """Request model for /v1/command endpoint"""
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique request ID")
    user_id: Optional[str] = Field(None, description="User identifier")
    command: str = Field(..., description="Natural language command")
    options: CommandOptions = Field(default_factory=CommandOptions, description="Execution options")

class ActionLog(BaseModel):
    """Action log entry"""
    step: int
    action: str
    status: str
    details: Optional[Dict[str, Any]] = None

class SelectedItem(BaseModel):
    """Selected product item"""
    title: str
    price: Optional[str] = None  # Changed to string to handle currency formatting
    rating: Optional[float] = None
    specs: Optional[Dict[str, Any]] = None
    product_url: Optional[str] = None

class EvidenceItemModel(BaseModel):
    """Evidence item for traceability"""
    id: str
    source: str
    snippet: str
    score: float
    confidence_level: str
    url: Optional[str] = None
    claim_supported: str

class EvidenceChainModel(BaseModel):
    """Evidence chain for response verification"""
    evidence: List[EvidenceItemModel] = Field(default_factory=list)
    aggregate_confidence: float = 0.0
    verification_status: str = "unverified"
    evidence_count: int = 0
    has_web_evidence: bool = False
    hallucination_risk: bool = True

class CommandResult(BaseModel):
    """Result of command execution"""
    selected_item: Optional[SelectedItem] = None
    action_log: List[ActionLog] = Field(default_factory=list)
    extracted_data: Optional[Dict[str, Any]] = None
    evidence: Optional[EvidenceChainModel] = None  # NEW: Evidence metadata
    confidence_score: float = Field(default=0.0, description="Overall confidence in the response")

class CommandResponse(BaseModel):
    """Response model for /v1/command endpoint"""
    request_id: str
    status: str
    plan: List[Dict[str, Any]] = Field(default_factory=list)
    result: Optional[CommandResult] = None
    error: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    evidence_summary: Optional[Dict[str, Any]] = None  # NEW: Top-level evidence summary

# Dependency injection for orchestrator
def get_orchestrator() -> RealIntelligentOrchestrator:
    """Default orchestrator (backward compatibility)."""
    try:
        return RealIntelligentOrchestrator()
    except Exception:
        # Fallback if GROQ key missing
        return RealIntelligentOrchestrator()

def get_unified_orchestrator() -> UnifiedOrchestrator:
    return UnifiedOrchestrator()

@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "browsing-ai-agent"}

@router.post("/v1/command", response_model=CommandResponse)
async def execute_command(
    request: CommandRequest,
    orchestrator_choice: Optional[str] = None,
    orchestrator: RealIntelligentOrchestrator = Depends(get_orchestrator),
    unified: UnifiedOrchestrator = Depends(get_unified_orchestrator)
) -> CommandResponse:
    """
    Execute a natural language command for web automation
    
    This endpoint accepts a natural language command, parses it into a structured plan,
    and executes the plan using web automation to find and extract product information.
    """
    logger.info(
        f"Received command request",
        extra={
            "request_id": request.request_id,
            "user_id": request.user_id,
            "command": request.command,
            "options": request.options.dict()
        }
    )
    
    try:
        if orchestrator_choice == "unified":
            result = await unified.execute_agentic_command(
                command=request.command,
                options=request.options.dict(),
                request_id=request.request_id,
                user_id=request.user_id
            )
        else:
            # Execute the command using legacy real intelligent orchestrator
            result = await orchestrator.execute_intelligent_command(
                command=request.command,
                options=request.options.dict(),
                request_id=request.request_id,
                user_id=request.user_id
            )
        
        # Build evidence chain from result
        evidence_chain = None
        confidence_score = 0.0
        evidence_summary = None
        
        if result.get("evidence_chain"):
            # Use evidence chain from orchestrator if available
            evidence_data = result["evidence_chain"]
            evidence_chain = EvidenceChainModel(
                evidence=[
                    EvidenceItemModel(
                        id=e.get("id", ""),
                        source=e.get("source", "unknown"),
                        snippet=e.get("snippet", "")[:500],
                        score=e.get("score", 0.0),
                        confidence_level=e.get("confidence_level", "low"),
                        url=e.get("url"),
                        claim_supported=e.get("claim_supported", "")
                    ) for e in evidence_data.get("evidence", [])
                ],
                aggregate_confidence=evidence_data.get("aggregate_confidence", 0.0),
                verification_status=evidence_data.get("verification_status", "unverified"),
                evidence_count=evidence_data.get("evidence_count", 0),
                has_web_evidence=evidence_data.get("has_web_evidence", False),
                hallucination_risk=evidence_data.get("hallucination_risk", True)
            )
            confidence_score = evidence_data.get("aggregate_confidence", 0.0)
            evidence_summary = {
                "total_evidence": evidence_data.get("evidence_count", 0),
                "confidence": confidence_score,
                "verification_status": evidence_data.get("verification_status", "unverified"),
                "hallucination_risk": evidence_data.get("hallucination_risk", True)
            }
        else:
            # Create basic evidence from scraped data
            evidence_collector = EvidenceCollector()
            selected_product = result.get("selected_product", {})
            
            if selected_product:
                if selected_product.get("title"):
                    evidence_collector.add_scraped_evidence(
                        claim="product_title",
                        snippet=selected_product["title"],
                        url=selected_product.get("url", ""),
                        confidence=0.9
                    )
                if selected_product.get("price"):
                    evidence_collector.add_scraped_evidence(
                        claim="product_price",
                        snippet=str(selected_product["price"]),
                        url=selected_product.get("url", ""),
                        confidence=0.85
                    )
                if selected_product.get("rating"):
                    evidence_collector.add_scraped_evidence(
                        claim="product_rating",
                        snippet=str(selected_product["rating"]),
                        url=selected_product.get("url", ""),
                        confidence=0.8
                    )
            
            # Add LLM inference evidence for recommendations
            if result.get("product_comparison"):
                evidence_collector.add_llm_evidence(
                    claim="product_recommendation",
                    reasoning=str(result["product_comparison"].get("recommendation", "")),
                    confidence=0.65
                )
            
            chain = evidence_collector.finalize()
            evidence_chain = EvidenceChainModel(
                evidence=[
                    EvidenceItemModel(
                        id=e.id,
                        source=e.source.value,
                        snippet=e.snippet[:500],
                        score=e.score,
                        confidence_level=e.confidence_level.value,
                        url=e.url,
                        claim_supported=e.claim_supported
                    ) for e in chain.evidence_items
                ],
                aggregate_confidence=chain.aggregate_confidence,
                verification_status=chain.verification_status,
                evidence_count=len(chain.evidence_items),
                has_web_evidence=chain.has_web_evidence,
                hallucination_risk=chain.has_llm_only
            )
            confidence_score = chain.aggregate_confidence
            evidence_summary = {
                "total_evidence": len(chain.evidence_items),
                "confidence": confidence_score,
                "verification_status": chain.verification_status,
                "hallucination_risk": chain.has_llm_only
            }
        
        command_result = CommandResult(
            selected_item=SelectedItem(
                title=result.get("selected_product", {}).get("title", ""),
                price=result.get("selected_product", {}).get("price", ""),
                rating=result.get("selected_product", {}).get("rating"),
                product_url=result.get("selected_product", {}).get("url")
            ) if result.get("selected_product") else None,
            action_log=[
                ActionLog(
                    step=action.get("step", i+1),
                    action=action.get("type", action.get("action", "unknown")),
                    status=action.get("status", "completed"),
                    details=action
                ) for i, action in enumerate(result.get("action_history", []))
            ],
            extracted_data={
                "products_discovered": result.get("products_discovered", 0),
                "search_queries_used": result.get("search_queries_used", []),
                "state": result.get("state"),
                "original_command": result.get("original_command"),
                "plan": result.get("plan", [])
            },
            evidence=evidence_chain,
            confidence_score=confidence_score
        )

        return CommandResponse(
            request_id=request.request_id,
            status="success" if result.get("success", False) else "failed",
            plan=result.get("plan", []),
            result=command_result,
            evidence_summary=evidence_summary
        )
        
    except Exception as e:
        logger.error(
            f"Command execution failed",
            extra={
                "request_id": request.request_id,
                "error": str(e)
            },
            exc_info=True
        )
        
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Command execution failed",
                "details": {"message": str(e)}
            }
        )

@router.post("/v1/plan-only", response_model=CommandResponse)
async def get_plan_only(
    request: CommandRequest,
    orchestrator_choice: Optional[str] = None,
    orchestrator: RealIntelligentOrchestrator = Depends(get_orchestrator),
    unified: UnifiedOrchestrator = Depends(get_unified_orchestrator)
) -> CommandResponse:
    """
    Get execution plan without executing it
    
    This endpoint parses the command into a structured plan and returns it
    without executing the plan. Useful for debugging and validation.
    """
    logger.info(
        f"Received plan-only request",
        extra={
            "request_id": request.request_id,
            "user_id": request.user_id,
            "command": request.command
        }
    )
    
    try:
        # Set dry_run to True to get plan only
        options = request.options.dict()
        options["dry_run"] = True
        
        if orchestrator_choice == "unified":
            result = await unified.execute_agentic_command(
                command=request.command,
                options=options,
                request_id=request.request_id,
                user_id=request.user_id
            )
        else:
            result = await orchestrator.execute_intelligent_command(
                command=request.command,
                options=options,
                request_id=request.request_id,
                user_id=request.user_id
            )
        
        command_result = CommandResult(
            selected_item=SelectedItem(
                title=result.get("selected_product", {}).get("title", ""),
                price=result.get("selected_product", {}).get("price", ""),
                rating=result.get("selected_product", {}).get("rating"),
                product_url=result.get("selected_product", {}).get("url")
            ) if result.get("selected_product") else None,
            action_log=[
                ActionLog(
                    step=action.get("step", i+1),
                    action=action.get("type", action.get("action", "unknown")),
                    status=action.get("status", "completed"),
                    details=action
                ) for i, action in enumerate(result.get("action_history", []))
            ],
            extracted_data={
                "products_discovered": result.get("products_discovered", 0),
                "search_queries_used": result.get("search_queries_used", []),
                "state": result.get("state"),
                "original_command": result.get("original_command"),
                "plan": result.get("plan", [])
            }
        )
        return CommandResponse(
            request_id=request.request_id,
            status="success" if result.get("success", False) else "failed",
            plan=result.get("plan", []),
            result=command_result
        )
        
    except Exception as e:
        logger.error(
            f"Plan generation failed",
            extra={
                "request_id": request.request_id,
                "error": str(e)
            },
            exc_info=True
        )
        
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Plan generation failed",
                "details": {"message": str(e)}
            }
        )
