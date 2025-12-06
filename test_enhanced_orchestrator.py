#!/usr/bin/env python3
"""
Test the enhanced intelligent orchestrator with all new features
"""

import asyncio
import sys
import os
import json

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.agents.enhanced_unified_orchestrator import IntelligentOrchestrator

async def test_enhanced_orchestrator():
    """Test the enhanced orchestrator with intelligent features"""
    
    orchestrator = IntelligentOrchestrator()
    
    test_queries = [
        "find bluetooth headphones with longest battery backup under 2000",
        "search for gaming laptop with RTX 4060 under 100000 rupees",
        "get me wireless earbuds with noise cancellation for running"
    ]
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n{'='*60}")
        print(f"Test {i}: {query}")
        print(f"{'='*60}")
        
        try:
            result = await orchestrator.execute_agentic_command(
                command=query,
                options={"demo": False},  # Headless mode
                request_id=f"test_{i}",
                user_id="test_user"
            )
            
            print(f"✅ Success: {result['success']}")
            print(f"📊 Products found: {result.get('products_discovered', 0)}")
            
            if result.get('selected_product'):
                selected = result['selected_product']
                print(f"⭐ Selected: {selected['title']}")
                print(f"💰 Price: {selected['price']}")
                print(f"⭐ Rating: {selected['rating']}")
            
            if result.get('product_comparison'):
                comparison = result['product_comparison']
                print(f"🔍 Comparison available: {bool(comparison)}")
                if comparison and comparison.get('recommendation'):
                    print(f"🎯 LLM Recommendation: {comparison['recommendation'][:100]}...")
            
            # Show action history
            actions = result.get('action_history', [])
            print(f"📝 Actions performed: {len(actions)}")
            for action in actions[-3:]:  # Show last 3 actions
                print(f"   - {action['type']}: {action['status']}")
            
            print(f"⏱️  Elapsed: {result.get('elapsed_sec', 0)}s")
            
        except Exception as e:
            print(f"❌ Error: {str(e)}")
        
        print()

if __name__ == "__main__":
    print("🚀 Testing Enhanced Intelligent Orchestrator")
    print("Features: LLM search strategy, dynamic filtering, product comparison")
    asyncio.run(test_enhanced_orchestrator())
