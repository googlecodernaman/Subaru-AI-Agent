"""
Streamlit UI for Browsing AI Agent Demo
"""
import streamlit as st
import requests
import json
import uuid
from typing import Dict, Any, Optional
import time

# Configure Streamlit page
st.set_page_config(
    page_title="Browsing AI Agent",
    page_icon="🤖",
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
            timeout=300  # 5 minutes timeout for long operations
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API call failed: {e}")
        return None

def display_action_log(action_log: list):
    """Display action log in a nice format"""
    if not action_log:
        return
    
    st.subheader("📋 Action Log")
    
    for action in action_log:
        step = action.get("step", 0)
        action_type = action.get("action", "unknown")
        status = action.get("status", "unknown")
        details = action.get("details", {})
        
        # Status emoji
        status_emoji = "✅" if status == "ok" else "❌" if status == "failed" else "⏳"
        
        # Create expandable section for each action
        with st.expander(f"{status_emoji} Step {step}: {action_type.title()}", expanded=status == "failed"):
            col1, col2 = st.columns([1, 2])
            
            with col1:
                st.write(f"**Status:** {status}")
                st.write(f"**Action:** {action_type}")
            
            with col2:
                if details:
                    st.json(details)

def display_selected_item(item: Dict[str, Any]):
    """Display selected item information"""
    if not item:
        return
    
    st.subheader("🛍️ Selected Item")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.write(f"**Title:** {item.get('title', 'N/A')}")
        
        if item.get('price'):
            st.write(f"**Price:** ₹{item.get('price')}")
        
        if item.get('rating'):
            st.write(f"**Rating:** {item.get('rating')} ⭐")
        
        if item.get('product_url'):
            st.write(f"**URL:** [View Product]({item.get('product_url')})")
    
    with col2:
        if item.get('specs'):
            st.write("**Specifications:**")
            for key, value in item.get('specs', {}).items():
                st.write(f"• {key.title()}: {value}")

def main():
    """Main Streamlit application"""
    
    # Header
    st.title("🤖 Browsing AI Agent")
    st.markdown("An intelligent web automation system for e-commerce product discovery")
    
    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Site selection
        site = st.selectbox(
            "Target Site",
            ["amazon", "flipkart", "blinkit"],
            index=0
        )
        
        # Demo mode
        demo_mode = st.checkbox("Demo Mode (Headed Browser)", value=True)
        
        # Dry run option
        dry_run = st.checkbox("Dry Run (Plan Only)", value=False)
        
        # User ID (optional)
        user_id = st.text_input("User ID (Optional)", value="demo-user")
        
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
    
    # Main content area
    st.header("💬 Natural Language Commands")
    
    # Example commands
    st.markdown("**Example Commands:**")
    example_commands = [
        "Find the smartphone with the best camera on Amazon under 20k",
        "Search for wireless headphones on Flipkart with good ratings",
        "Find a laptop with 16GB RAM under 50k",
        "Look for running shoes with good reviews",
        "Find the cheapest smartphone with 5G support"
    ]
    
    selected_example = st.selectbox("Choose an example:", [""] + example_commands)
    
    # Command input
    command = st.text_area(
        "Enter your command:",
        value=selected_example,
        height=100,
        placeholder="e.g., Find the smartphone with the best camera on Amazon under 20k"
    )
    
    # Action buttons
    col1, col2, col3 = st.columns([1, 1, 2])
    
    with col1:
        execute_btn = st.button("🚀 Execute", type="primary", disabled=not command.strip())
    
    with col2:
        plan_btn = st.button("📋 Plan Only", disabled=not command.strip())
    
    # Execute command
    if execute_btn and command.strip():
        with st.spinner("Executing command..."):
            request_data = {
                "request_id": str(uuid.uuid4()),
                "user_id": user_id,
                "command": command,
                "options": {
                    "site": site,
                    "demo": demo_mode,
                    "dry_run": dry_run
                }
            }
            
            result = call_api("/v1/command", request_data)
            
            if result:
                st.success("✅ Command executed successfully!")
                
                # Display plan
                if result.get("plan"):
                    st.subheader("📝 Execution Plan")
                    st.json(result["plan"])
                
                # Display results
                if result.get("result"):
                    result_data = result["result"]
                    
                    # Display selected item
                    if result_data.get("selected_item"):
                        display_selected_item(result_data["selected_item"])
                    
                    # Display action log
                    if result_data.get("action_log"):
                        display_action_log(result_data["action_log"])
                    
                    # Display extracted data
                    if result_data.get("extracted_data"):
                        st.subheader("📊 Extracted Data")
                        st.json(result_data["extracted_data"])
                
                # Display error if any
                if result.get("error"):
                    st.error(f"❌ Error: {result['error']}")
    
    # Plan only
    if plan_btn and command.strip():
        with st.spinner("Generating plan..."):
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
                st.success("✅ Plan generated successfully!")
                
                # Display plan
                if result.get("plan"):
                    st.subheader("📝 Generated Plan")
                    st.json(result["plan"])
                    
                    # Show plan summary
                    st.subheader("📋 Plan Summary")
                    for i, action in enumerate(result["plan"], 1):
                        action_type = action.get("action", "unknown")
                        st.write(f"{i}. **{action_type.replace('_', ' ').title()}**")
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
            <p>Browsing AI Agent - E-commerce MVP</p>
            <p>Built with FastAPI, Playwright, and Streamlit</p>
        </div>
        """,
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()
