"""
Simplified Streamlit UI for Browsing AI Agent Demo
"""
import streamlit as st
import requests
import json
import uuid
from typing import Dict, Any, Optional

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
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API call failed: {e}")
        return None

def main():
    """Main Streamlit application"""
    
    # Header
    st.title("🤖 Browsing AI Agent")
    st.markdown("**An intelligent web automation system for e-commerce product discovery**")
    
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
        demo_mode = st.checkbox("Demo Mode (Headed Browser)", value=False)
        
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
    st.markdown("**Try these example commands:**")
    example_commands = [
        "Find smartphone on Amazon under 20k",
        "Search for laptop on Flipkart with good ratings", 
        "Find wireless headphones under 5k",
        "Look for running shoes with good reviews",
        "Find the cheapest smartphone with 5G support"
    ]
    
    # Display example commands as buttons
    st.markdown("**Quick Examples:**")
    cols = st.columns(2)
    for i, cmd in enumerate(example_commands):
        with cols[i % 2]:
            if st.button(f"📱 {cmd}", key=f"example_{i}"):
                st.session_state.selected_command = cmd
    
    # Command input
    command = st.text_area(
        "Enter your command:",
        value=st.session_state.get("selected_command", ""),
        height=100,
        placeholder="e.g., Find smartphone on Amazon under 20k"
    )
    
    # Action buttons
    col1, col2 = st.columns(2)
    
    with col1:
        execute_btn = st.button("🚀 Execute Command", type="primary", disabled=not command.strip())
    
    with col2:
        plan_btn = st.button("📋 Generate Plan Only", disabled=not command.strip())
    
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
                if result.get("status") == "success":
                    st.success("✅ Command executed successfully!")
                    
                    # Display plan
                    if result.get("plan"):
                        st.subheader("📝 Execution Plan")
                        for i, action in enumerate(result["plan"], 1):
                            action_type = action.get("action", "unknown")
                            st.write(f"**{i}. {action_type.replace('_', ' ').title()}**")
                            if action.get("url"):
                                st.write(f"   🌐 URL: {action['url']}")
                            if action.get("text"):
                                st.write(f"   📝 Text: {action['text']}")
                            if action.get("selector"):
                                st.write(f"   🎯 Selector: `{action['selector']}`")
                            st.write("---")
                    
                    # Display results
                    if result.get("result"):
                        result_data = result["result"]
                        
                        # Display selected item
                        if result_data.get("selected_item"):
                            st.subheader("🛍️ Selected Item")
                            item = result_data["selected_item"]
                            st.write(f"**Title:** {item.get('title', 'N/A')}")
                            if item.get('price'):
                                st.write(f"**Price:** ₹{item.get('price')}")
                            if item.get('rating'):
                                st.write(f"**Rating:** {item.get('rating')} ⭐")
                        
                        # Display action log
                        if result_data.get("action_log"):
                            st.subheader("📋 Action Log")
                            for action in result_data["action_log"]:
                                step = action.get("step", 0)
                                action_type = action.get("action", "unknown")
                                status = action.get("status", "unknown")
                                status_emoji = "✅" if status == "ok" else "❌" if status == "failed" else "⏳"
                                st.write(f"{status_emoji} Step {step}: {action_type.title()}")
                        
                        # Display extracted data
                        if result_data.get("extracted_data"):
                            st.subheader("📊 Extracted Data")
                            st.json(result_data["extracted_data"])
                    
                    # Display error if any
                    if result.get("error"):
                        st.error(f"❌ Error: {result['error']}")
                else:
                    st.error(f"❌ Command failed: {result.get('error', 'Unknown error')}")
    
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
                if result.get("status") == "success":
                    st.success("✅ Plan generated successfully!")
                    
                    # Display plan
                    if result.get("plan"):
                        st.subheader("📝 Generated Plan")
                        st.markdown("**Here's what the AI agent will do:**")
                        
                        for i, action in enumerate(result["plan"], 1):
                            action_type = action.get("action", "unknown")
                            
                            # Create a nice card for each action
                            with st.container():
                                col1, col2 = st.columns([1, 4])
                                
                                with col1:
                                    # Action emoji
                                    emoji_map = {
                                        "open_url": "🌐",
                                        "search": "🔍", 
                                        "click": "👆",
                                        "extract": "📊",
                                        "add_to_cart": "🛒",
                                        "scroll": "📜",
                                        "wait": "⏳"
                                    }
                                    emoji = emoji_map.get(action_type, "⚙️")
                                    st.markdown(f"### {emoji}")
                                
                                with col2:
                                    st.markdown(f"**{i}. {action_type.replace('_', ' ').title()}**")
                                    
                                    if action.get("url"):
                                        st.markdown(f"🌐 **URL:** {action['url']}")
                                    
                                    if action.get("text"):
                                        st.markdown(f"📝 **Text:** {action['text']}")
                                    
                                    if action.get("selector"):
                                        st.markdown(f"🎯 **Selector:** `{action['selector']}`")
                                    
                                    if action.get("meta"):
                                        meta = action["meta"]
                                        if meta.get("extract_fields"):
                                            st.markdown(f"📊 **Extract:** {', '.join(meta['extract_fields'])}")
                                
                                st.markdown("---")
                else:
                    st.error(f"❌ Plan generation failed: {result.get('error', 'Unknown error')}")
    
    # Instructions
    if not command.strip():
        st.info("👆 Enter a command above or click one of the example commands to get started!")
    
    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #666;'>
            <p><strong>Browsing AI Agent</strong> - E-commerce MVP</p>
            <p>Built with FastAPI, Playwright, and Streamlit</p>
        </div>
        """,
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()
