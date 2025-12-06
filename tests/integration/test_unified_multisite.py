import os
import pytest
import asyncio
from src.agents.unified_orchestrator import UnifiedOrchestrator

@pytest.mark.asyncio
async def test_multi_site_sequence(monkeypatch):
    # Force no LLM to ensure heuristic multi-site order executes
    if 'GROQ_API_KEY' in os.environ:
        monkeypatch.delenv('GROQ_API_KEY', raising=False)
    orch = UnifiedOrchestrator()
    result = await orch.execute_agentic_command(
        command="Show me trendy graphic t shirts under 1200 on thesouledstore and bewkoof",
        options={"demo": False},
        request_id="multi-site-1",
        user_id="tester"
    )
    assert 'action_history' in result
    # Accept either success or partial extraction due to network variability
    if result.get('success'):
        assert result.get('products_discovered', 0) >= 1
    # Ensure per-site counts key present (may be empty if network blocked)
    assert 'per_site_counts' in result
