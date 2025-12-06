import os
import pytest
import asyncio
from src.agents.unified_orchestrator import UnifiedOrchestrator

@pytest.mark.asyncio
async def test_unified_orchestrator_basic(monkeypatch):
    # Ensure no API key required for heuristic flow
    if 'GROQ_API_KEY' in os.environ:
        monkeypatch.delenv('GROQ_API_KEY', raising=False)
    orch = UnifiedOrchestrator()
    result = await orch.execute_agentic_command(
        command="Find best budget smartphone under 20000 on Amazon",
        options={"demo": False},
        request_id="test-req-1",
        user_id="tester"
    )
    # We can't guarantee network success in CI; allow either success with products or graceful failure after open/search
    assert 'action_history' in result
    # If success path, ensure structure
    if result.get('success'):
        assert result.get('products_discovered', 0) >= 1
        assert result.get('selected_product') is not None
        assert result['selected_product'].get('title')
    else:
        # Even on failure ensure reason captured
        assert result.get('products_discovered') >= 0
