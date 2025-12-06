"""
Intelligent Streamlit UI for the Advanced Browsing AI Agent
Showcases intelligent decision-making, adaptive strategies, and comprehensive analysis
"""
import streamlit as st
import requests
import json
import uuid
from typing import Dict, Any, Optional
import time

# Configure Streamlit page
st.set_page_config(
    page_title="Intelligent Browsing AI Agent",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# API configuration
API_BASE_URL = "http://localhost:8000/api"

def call_api(endpoint: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Call the FastAPI backend"""
    try:
        response = requests.post(
            f"{API_BASE_URL}{endpoint}",
            json=data,
            timeout=300  # 5 minutes timeout for intelligent operations
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API call failed: {e}")
        return None

def display_intelligent_analysis(result: Dict[str, Any]):
    """Display intelligent analysis results"""
    
    # Show execution state
    if result.get("state"):
        state = result["state"]
        state_emoji = {
            "planning": "🧠",
            "executing": "⚡", 
            "evaluating": "🔍",
            "adapting": "🔄",
            "completed": "✅",
            "failed": "❌"
        }
        st.subheader(f"{state_emoji.get(state, '❓')} Execution State: {state.title()}")
    
    # Show products discovered
    if result.get("products_discovered", 0) > 0:
        st.subheader(f"🔍 Products Discovered: {result['products_discovered']}")
    
    # Show search strategy
    if result.get("search_queries_used"):
        st.subheader("🔍 Intelligent Search Strategy")
        queries = result["search_queries_used"]
        for i, query in enumerate(queries, 1):
            st.write(f"   {i}. {query}")
    
    # Show selected product with detailed analysis
    if result.get("selected_product"):
        product = result["selected_product"]
        
        st.subheader("🛍️ Intelligently Selected Product")
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.write(f"**Title:** {product.get('title', 'N/A')}")
            st.write(f"**Price:** {product.get('price', 'N/A')}")
            
            if product.get('rating'):
                st.write(f"**Rating:** {product['rating']} ⭐")
            
            if product.get('comparison_score'):
                score = product['comparison_score']
                st.write(f"**Recommendation Score:** {score:.2f}/1.0")
                
                # Visual score bar
                st.progress(score)
                
                if score >= 0.8:
                    st.success("Excellent choice! Highly recommended")
                elif score >= 0.6:
                    st.info("Good choice! Solid recommendation")
                else:
                    st.warning("Consider alternatives")
            
            if product.get('url'):
                st.write(f"**URL:** [View Product]({product['url']})")
        
        with col2:
            if product.get('specifications'):
                st.write("**Key Specifications:**")
                for key, value in product['specifications'].items():
                    st.write(f"• {key.title()}: {value}")
    
    # Show comparison analysis
    if result.get("comparison_results"):
        comparison = result["comparison_results"]
        
        st.subheader("📊 Intelligent Comparison Analysis")
        
        if comparison.get("summary"):
            st.write(f"**Analysis Summary:** {comparison['summary']}")
        
        if comparison.get("recommendations"):
            st.write("**Recommendations:**")
            for rec in comparison["recommendations"]:
                confidence = rec.get("confidence", 0)
                reasoning = rec.get("reasoning", "No reasoning provided")
                st.write(f"   • Confidence: {confidence:.2f}")
                st.write(f"   • Reasoning: {reasoning}")
    
    # Show action history
    if result.get("action_history"):
        st.subheader("🧠 Intelligent Action History")
        
        for i, action in enumerate(result["action_history"], 1):
            action_type = action.get("type", "unknown")
            timestamp = action.get("timestamp", "")
            
            with st.expander(f"Step {i}: {action_type.replace('_', ' ').title()}", expanded=False):
                st.write(f"**Type:** {action_type}")
                if timestamp:
                    st.write(f"**Time:** {timestamp}")
                
                if action.get("plan"):
                    st.write("**Plan Details:**")
                    st.json(action["plan"])
                
                if action.get("reasoning"):
                    st.write("**Reasoning:**")
                    st.write(action["reasoning"])

def display_intelligent_features():
    """Display information about intelligent features"""
    
    st.sidebar.subheader("🧠 Intelligent Features")
    
    features = [
        "🔍 **Adaptive Search Strategy** - Tries multiple search approaches",
        "📊 **Multi-Product Analysis** - Compares multiple options intelligently", 
        "⚖️ **Smart Comparison** - Uses AI to compare features and value",
        "🎯 **Data-Driven Recommendations** - Scores products based on your needs",
        "🔄 **Dynamic Adaptation** - Adjusts strategy based on results",
        "🧠 **Multi-Step Reasoning** - Thinks through complex decisions",
        "📈 **Quality Assessment** - Analyzes reviews and specifications",
        "💰 **Value Analysis** - Considers price vs. features and quality"
    ]
    
    for feature in features:
        st.sidebar.write(feature)

def main():
    """Main Streamlit application"""
    
    # Header
    st.title("🧠 Intelligent Browsing AI Agent")
    st.markdown("**Truly intelligent web automation with adaptive decision-making and comprehensive analysis**")
    
    # Sidebar
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Site selection
        site = st.selectbox(
            "Target Site",
            ["amazon", "flipkart", "blinkit"],
            index=0
        )
        
        # Demo mode
        demo_mode = st.checkbox("Demo Mode (Show Browser)", value=True)
        
        # User ID
        user_id = st.text_input("User ID (Optional)", value="intelligent-user")
        
        st.markdown("---")
        
        # API status
        st.subheader("🔗 API Status")
        try:
            response = requests.get(f"{API_BASE_URL}/health", timeout=5)
            if response.status_code == 200:
                st.success("✅ API Connected")
            else:
                st.error("❌ API Error")
        except:
            st.error("❌ API Offline")
            st.info("Make sure the FastAPI server is running on port 8000")
        
        # Display intelligent features
        display_intelligent_features()
    
    # Main content
    st.header("💬 Intelligent Command Interface")
    
    # Example commands
    st.markdown("**🧠 Example Intelligent Commands:**")
    example_commands = [
        "Find the best smartphone under 25k with excellent camera and good battery life",
        "Search for a laptop for programming with 16GB RAM and good performance under 60k", 
        "Find wireless headphones with noise cancellation and good sound quality",
        "Look for a gaming laptop with RTX graphics and good cooling under 80k",
        "Find the best value smartphone with 5G support and good reviews under 20k"
    ]
    
    selected_example = st.selectbox("Choose an example:", [""] + example_commands)
    
    # Command input
    command = st.text_area(
        "Enter your intelligent command:",
        value=selected_example,
        height=100,
        placeholder="e.g., Find the best smartphone under 25k with excellent camera and good battery life"
    )
    
    # Action buttons
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        execute_btn = st.button("🧠 Execute Intelligently", type="primary", disabled=not command.strip())
    
    with col2:
        plan_btn = st.button("📋 Generate Plan", disabled=not command.strip())
    
    # Execute intelligent command
    if execute_btn and command.strip():
        with st.spinner("🧠 The intelligent agent is thinking, reasoning, and executing..."):
            request_data = {
                "request_id": str(uuid.uuid4()),
                "user_id": user_id,
                "command": command,
                "options": {
                    "site": site,
                    "demo": demo_mode,
                    "dry_run": False
                }
            }
            
            # Show progress
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            status_text.text("🔄 Initializing intelligent agent...")
            progress_bar.progress(10)
            
            result = call_api("/v1/command", request_data)
            
            if result:
                progress_bar.progress(100)
                status_text.text("✅ Intelligent execution completed!")
                
                # Display results
                display_intelligent_analysis(result)
                
                # Show success message
                if result.get("success"):
                    st.success("🎉 Intelligent command executed successfully!")
                    
                    # Show key insights
                    if result.get("products_discovered", 0) > 0:
                        st.info(f"🔍 Discovered {result['products_discovered']} products for analysis")
                    
                    if result.get("selected_product"):
                        st.success("🎯 Successfully selected the best product based on intelligent analysis")
                else:
                    st.error("❌ Command execution failed")
                    if result.get("error"):
                        st.error(f"Error: {result['error']}")
    
    # Generate plan only
    if plan_btn and command.strip():
        with st.spinner("🧠 Generating intelligent execution plan..."):
            request_data = {
                "request_id": str(uuid.uuid4()),
                "user_id": user_id,
                "command": command,
                "options": {
                    "site": site,
                    "demo": demo_mode,
                    "dry_run": True
                }
            }
            
            result = call_api("/v1/plan-only", request_data)
            
            if result:
                st.success("✅ Intelligent plan generated successfully!")
                
                if result.get("plan"):
                    st.subheader("📝 Generated Intelligent Plan")
                    st.json(result["plan"])
                    
                    # Show plan summary
                    st.subheader("📋 Plan Summary")
                    for i, action in enumerate(result["plan"], 1):
                        action_type = action.get("action", "unknown")
                        st.write(f"{i}. **{action_type.replace('_', ' ').title()}**")
                        if action.get("reasoning"):
                            st.write(f"   Reasoning: {action['reasoning']}")
                        if action.get("url"):
                            st.write(f"   URL: {action['url']}")
                        if action.get("text"):
                            st.write(f"   Text: {action['text']}")
                        if action.get("selector"):
                            st.write(f"   Selector: {action['selector']}")
    
    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #666;'>
            <p><strong>Intelligent Browsing AI Agent</strong> - Advanced E-commerce Automation</p>
            <p>Powered by AI reasoning, adaptive strategies, and comprehensive analysis</p>
        </div>
        """,
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()
