#!/usr/bin/env python3
"""
Test the fixed semantic analysis and budget targeting
"""

import asyncio
import sys
import os
import json

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.agents.enhanced_unified_orchestrator import IntelligentOrchestrator

async def test_semantic_improvements():
    """Test the improved semantic analysis, budget targeting, and product diversity"""
    
    orchestrator = IntelligentOrchestrator()
    
    test_queries = [
        {
            "query": "gaming laptop under 100000 with RTX 4060",
            "expected": "Should target products around 80K-95K, not 50K laptops"
        },
        {
            "query": "best gaming laptop under 80000 for streaming",
            "expected": "Should return different laptop than above, optimized for streaming"
        },
        {
            "query": "bluetooth headphones with longest battery backup under 2000",
            "expected": "Should target products around 1500-2000, prioritize battery life"
        },
        {
            "query": "budget gaming laptop under 60000",
            "expected": "Should target products around 48K-58K with budget in mind"
        }
    ]
    
    results = []
    
    for i, test_case in enumerate(test_queries, 1):
        query = test_case["query"]
        expected = test_case["expected"]
        
        print(f"\n{'='*80}")
        print(f"Test {i}: {query}")
        print(f"Expected: {expected}")
        print(f"{'='*80}")
        
        try:
            result = await orchestrator.execute_agentic_command(
                command=query,
                options={"demo": False},  # Headless mode
                request_id=f"semantic_test_{i}",
                user_id="test_user"
            )
            
            print(f"✅ Success: {result['success']}")
            print(f"📊 Products found: {result.get('products_discovered', 0)}")
            
            # Analyze semantic processing
            action_history = result.get('action_history', [])
            semantic_action = next((a for a in action_history if a['type'] == 'semantic_analysis'), None)
            
            if semantic_action:
                obs = semantic_action['observation']
                print(f"🧠 Target product: {obs.get('target_product', 'N/A')}")
                print(f"🔍 Optimized query: '{obs.get('optimized_query', 'N/A')}' (from: '{query}')")
                semantic_intent = obs.get('semantic_intent', {})
                print(f"💡 Budget strategy: {semantic_intent.get('budget_strategy', 'N/A')}")
                print(f"⭐ Priority features: {semantic_intent.get('priority_features', [])}")
            
            # Analyze selected product price vs budget
            if result.get('selected_product'):
                selected = result['selected_product']
                print(f"\n🎯 Selected: {selected['title'][:100]}...")
                print(f"💰 Price: {selected['price']}")
                print(f"⭐ Rating: {selected['rating']}")
                print(f"📈 Score: {selected.get('score', 'N/A')}")
                
                # Extract budget from query
                import re
                budget_match = re.search(r"under\s*(\d+)(k)?(?:000)?", query.lower())
                if budget_match:
                    budget = float(budget_match.group(1)) * (1000 if budget_match.group(2) else 1)
                    if budget_match.group(1).endswith('000') or budget_match.group(2):
                        budget = budget  # Already in correct format
                    
                    # Extract price value
                    price_str = selected['price']
                    price_match = re.search(r'₹?([\d,]+)', price_str.replace(',', ''))
                    if price_match:
                        price_value = float(price_match.group(1))
                        budget_utilization = (price_value / budget) * 100
                        print(f"💹 Budget utilization: {budget_utilization:.1f}% ({price_value:.0f}/{budget:.0f})")
                        
                        if budget_utilization >= 80:
                            print("✅ Good budget utilization (80%+)")
                        elif budget_utilization >= 60:
                            print("⚠️ Moderate budget utilization (60-80%)")
                        else:
                            print("❌ Low budget utilization (<60%) - might be missing better options")
            
            # Check for comparison diversity
            comparison = result.get('product_comparison', {})
            if comparison:
                best_match = comparison.get('best_match', {})
                if best_match.get('reasoning'):
                    print(f"🤖 LLM reasoning: {best_match['reasoning'][:150]}...")
            
            results.append({
                "query": query,
                "success": result['success'],
                "selected_product": selected['title'][:50] if result.get('selected_product') else None,
                "price": selected['price'] if result.get('selected_product') else None
            })
            
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            results.append({
                "query": query,
                "success": False,
                "error": str(e)
            })
        
        print()
    
    # Summary analysis
    print(f"\n{'='*80}")
    print("SUMMARY ANALYSIS")
    print(f"{'='*80}")
    
    successful_tests = [r for r in results if r.get('success')]
    print(f"✅ Successful tests: {len(successful_tests)}/{len(results)}")
    
    # Check for product diversity
    laptop_products = [r['selected_product'] for r in successful_tests if 'laptop' in r['query'] and r.get('selected_product')]
    if len(laptop_products) > 1:
        unique_laptops = len(set(laptop_products))
        print(f"🔄 Laptop diversity: {unique_laptops}/{len(laptop_products)} unique products")
        if unique_laptops == len(laptop_products):
            print("✅ Good diversity - different laptops for different queries")
        else:
            print("⚠️ Limited diversity - same laptop recommended for different needs")
    
    print(f"\nDetailed results:")
    for r in results:
        status = "✅" if r.get('success') else "❌"
        print(f"{status} {r['query'][:40]}... → {r.get('selected_product', 'FAILED')[:40]}...")

if __name__ == "__main__":
    print("🧪 Testing Semantic Analysis Improvements")
    print("Focus: Query optimization, budget targeting, product diversity")
    asyncio.run(test_semantic_improvements())
