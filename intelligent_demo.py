#!/usr/bin/env python3
"""
Intelligent Browsing AI Agent Demo
Showcases the truly intelligent, adaptive web automation capabilities
"""
import os
import asyncio
import requests
import json
import time
from typing import Dict, Any

# API key should be set via environment variable
# export GROQ_API_KEY="your_key_here" or set in .env file
if not os.environ.get("GROQ_API_KEY"):
    print("⚠️  Warning: GROQ_API_KEY not set. Please set it in your environment or .env file")

def print_header(title: str):
    """Print a formatted header"""
    print("\n" + "=" * 80)
    print(f"🤖 {title}")
    print("=" * 80)

def print_section(title: str):
    """Print a formatted section"""
    print(f"\n📋 {title}")
    print("-" * 60)

def print_result(result: Dict[str, Any], show_details: bool = True):
    """Print formatted result"""
    if result.get("success"):
        print("✅ SUCCESS!")
    else:
        print("❌ FAILED!")
        if result.get("error"):
            print(f"   Error: {result['error']}")
        return
    
    if show_details:
        # Show basic info
        if result.get("original_command"):
            print(f"   Command: {result['original_command']}")
        
        if result.get("state"):
            print(f"   State: {result['state']}")
        
        if result.get("products_discovered"):
            print(f"   Products Found: {result['products_discovered']}")
        
        if result.get("search_queries_used"):
            print(f"   Search Queries: {', '.join(result['search_queries_used'])}")
        
        # Show selected product
        if result.get("selected_product"):
            product = result["selected_product"]
            print(f"\n   🛍️ SELECTED PRODUCT:")
            print(f"      Title: {product.get('title', 'N/A')}")
            print(f"      Price: {product.get('price', 'N/A')}")
            if product.get('rating'):
                print(f"      Rating: {product['rating']} ⭐")
            if product.get('comparison_score'):
                print(f"      Recommendation Score: {product['comparison_score']:.2f}")
            if product.get('url'):
                print(f"      URL: {product['url']}")
        
        # Show comparison results
        if result.get("comparison_results"):
            comparison = result["comparison_results"]
            print(f"\n   📊 COMPARISON ANALYSIS:")
            if comparison.get("summary"):
                print(f"      Summary: {comparison['summary']}")
            if comparison.get("recommendations"):
                print(f"      Recommendations: {len(comparison['recommendations'])} found")
        
        # Show action history
        if result.get("action_history"):
            print(f"\n   📝 INTELLIGENT ACTIONS TAKEN:")
            for i, action in enumerate(result["action_history"], 1):
                action_type = action.get("type", "unknown")
                print(f"      {i}. {action_type.replace('_', ' ').title()}")
                if action.get("timestamp"):
                    print(f"         Time: {action['timestamp']}")

def test_intelligent_agent():
    """Test the intelligent browsing agent"""
    
    print_header("INTELLIGENT BROWSING AI AGENT DEMO")
    print("This demo showcases truly intelligent, adaptive web automation")
    print("The agent will reason, adapt, and make decisions at each step")
    
    # Test scenarios
    test_scenarios = [
        {
            "name": "Smartphone Research & Comparison",
            "command": "Find the best smartphone under 25k with excellent camera and good battery life",
            "site": "amazon",
            "demo": True,
            "description": "The agent will research multiple smartphones, compare features, analyze reviews, and select the best option based on your requirements."
        },
        {
            "name": "Laptop Discovery & Analysis", 
            "command": "Find a laptop for programming with 16GB RAM, good performance, and decent build quality under 60k",
            "site": "flipkart",
            "demo": True,
            "description": "The agent will discover laptops, analyze specifications, compare performance metrics, and recommend the best option for programming."
        },
        {
            "name": "Adaptive Search Strategy",
            "command": "Find wireless headphones with noise cancellation and good sound quality",
            "site": "amazon", 
            "demo": True,
            "description": "The agent will try multiple search strategies, refine queries based on results, and adapt its approach for better outcomes."
        }
    ]
    
    for i, scenario in enumerate(test_scenarios, 1):
        print_header(f"SCENARIO {i}: {scenario['name']}")
        print(f"Description: {scenario['description']}")
        print(f"Command: {scenario['command']}")
        
        # Make API call
        request_data = {
            "request_id": f"intelligent-demo-{i}",
            "user_id": "demo-user",
            "command": scenario["command"],
            "options": {
                "site": scenario["site"],
                "demo": scenario["demo"],
                "dry_run": False
            }
        }
        
        print_section("Executing Intelligent Command")
        print("🔄 The agent is now thinking, reasoning, and executing...")
        print("   This may take 1-3 minutes as the agent performs comprehensive research")
        
        try:
            start_time = time.time()
            response = requests.post(
                "http://localhost:8000/api/v1/command",
                json=request_data,
                timeout=300  # 5 minutes timeout
            )
            end_time = time.time()
            
            if response.status_code == 200:
                result = response.json()
                execution_time = end_time - start_time
                
                print(f"⏱️  Execution completed in {execution_time:.1f} seconds")
                print_result(result, show_details=True)
                
                # Show intelligent features demonstrated
                print_section("Intelligent Features Demonstrated")
                features = []
                
                if result.get("search_queries_used") and len(result["search_queries_used"]) > 1:
                    features.append("🔍 Adaptive Search Strategy")
                
                if result.get("products_discovered", 0) > 1:
                    features.append("📊 Multi-Product Analysis")
                
                if result.get("comparison_results"):
                    features.append("⚖️ Intelligent Product Comparison")
                
                if result.get("selected_product", {}).get("comparison_score"):
                    features.append("🎯 Data-Driven Recommendations")
                
                if result.get("action_history") and len(result["action_history"]) > 3:
                    features.append("🧠 Multi-Step Reasoning")
                
                if features:
                    for feature in features:
                        print(f"   {feature}")
                else:
                    print("   Basic automation completed")
                
            else:
                print(f"❌ API Error: {response.status_code}")
                print(f"   Response: {response.text}")
                
        except requests.exceptions.Timeout:
            print("⏰ Request timed out - the agent may still be working")
            print("   This is normal for complex intelligent tasks")
        except Exception as e:
            print(f"❌ Error: {e}")
        
        print("\n" + "=" * 80)
        
        if i < len(test_scenarios):
            print("Press Enter to continue to next scenario...")
            input()

def test_plan_generation():
    """Test intelligent plan generation"""
    
    print_header("INTELLIGENT PLAN GENERATION TEST")
    print("Testing the agent's ability to create intelligent execution plans")
    
    test_commands = [
        "Find the best gaming laptop under 80k with RTX graphics",
        "Search for wireless earbuds with active noise cancellation and good battery",
        "Find a smartphone with excellent camera for photography under 30k"
    ]
    
    for i, command in enumerate(test_commands, 1):
        print_section(f"Plan Generation Test {i}")
        print(f"Command: {command}")
        
        request_data = {
            "request_id": f"plan-test-{i}",
            "user_id": "demo-user", 
            "command": command,
            "options": {
                "site": "amazon",
                "demo": False,
                "dry_run": True
            }
        }
        
        try:
            response = requests.post(
                "http://localhost:8000/api/v1/plan-only",
                json=request_data,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                print("✅ Plan generated successfully!")
                
                if result.get("plan"):
                    print(f"   Generated {len(result['plan'])} intelligent steps:")
                    for j, step in enumerate(result["plan"], 1):
                        action = step.get("action", "unknown")
                        print(f"      {j}. {action.replace('_', ' ').title()}")
                        if step.get("reasoning"):
                            print(f"         Reasoning: {step['reasoning']}")
            else:
                print(f"❌ Error: {response.status_code}")
                
        except Exception as e:
            print(f"❌ Error: {e}")
        
        print()

if __name__ == "__main__":
    print("🚀 Starting Intelligent Browsing AI Agent Demo")
    print("Make sure the FastAPI server is running on port 8000")
    print("This demo will showcase truly intelligent web automation")
    print("\nPress Enter to start...")
    input()
    
    try:
        # Test plan generation first
        test_plan_generation()
        
        print("\nPress Enter to start intelligent execution demo...")
        input()
        
        # Test intelligent execution
        test_intelligent_agent()
        
        print_header("DEMO COMPLETED")
        print("🎉 You've seen the power of truly intelligent web automation!")
        print("The agent demonstrated:")
        print("   • Adaptive search strategies")
        print("   • Multi-product analysis and comparison") 
        print("   • Intelligent decision making")
        print("   • Dynamic plan adaptation")
        print("   • Comprehensive product research")
        
    except KeyboardInterrupt:
        print("\n\n👋 Demo stopped by user")
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
