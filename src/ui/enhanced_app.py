"""
Enhanced Streamlit UI for Intelligent Orchestrator with thread-safe async handling
"""
import streamlit as st
import asyncio
import json
import uuid
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from src.agents.enhanced_unified_orchestrator import IntelligentOrchestrator

# Configure Streamlit page
st.set_page_config(
    page_title="AI Shopping Agent",
    page_icon="🛒",
    layout="wide"
)

def run_async_in_thread(coro):
    """Run async coroutine in a separate thread with its own event loop"""
    def thread_runner():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()
    
    with ThreadPoolExecutor() as executor:
        future = executor.submit(thread_runner)
        return future.result()

# Initialize orchestrator
@st.cache_resource
def get_orchestrator():
    return IntelligentOrchestrator()

def main():
    st.title("🛒 Intelligent Shopping Agent")
    st.markdown("**AI-powered multi-site shopping with intelligent planning and execution**")
    
    # Sidebar configuration
    with st.sidebar:
        st.header("Configuration")
        
        # API key input - check environment first
        env_key = os.getenv("GEMINI_API_KEY", "")
        if env_key:
            st.success("✅ Gemini API key loaded from environment")
            gemini_key = env_key
        else:
            gemini_key = st.text_input(
                "Gemini API Key", 
                value="",
                type="password",
                help="Enter your Google Gemini API key for enhanced intelligence"
            )
            
            if gemini_key:
                os.environ["GEMINI_API_KEY"] = gemini_key
                st.success("✅ Gemini API key configured")
            else:
                st.warning("⚠️ No API key - using heuristic planning")
        
        max_pages = st.slider("Max pages per site", 1, 5, 2)
        headed_mode = st.checkbox("Show browser (headed mode)", value=False)
        
        st.markdown("---")
        st.markdown("**Supported Sites:**")
        st.markdown("""
        - 🛒 **Amazon.in** - General e-commerce
        - 🏪 **Flipkart.com** - Electronics & fashion  
        - 👕 **TheSouledStore** - Pop culture merchandise
        - 😎 **Bewakoof** - Trendy casual wear
        - 🥬 **Blinkit** - Quick groceries & essentials
        """)
    
    # Main interface
    col1, col2 = st.columns([2, 1])
    
    with col1:
        user_query = st.text_area(
            "What would you like me to help you with?",
            placeholder="Examples:\n• Find best smartphone on Amazon under 20k\n• Get latest Naruto merch from TheSouledStore\n• Restock groceries from Blinkit",
            height=100
        )
    
    with col2:
        st.markdown("**Example Commands:**")
        examples = [
            "Find best budget laptop under 50k",
            "Get Naruto merchandise from souled store", 
            "Restock daily groceries",
            "Find trending hoodies on bewakoof"
        ]
        
        for ex in examples:
            if st.button(f"📝 {ex}", key=ex):
                user_query = ex
                st.rerun()
    
    if st.button("🚀 Execute Task", type="primary", disabled=not user_query):
        if not user_query.strip():
            st.error("Please enter a task description")
            return
            
        st.markdown("---")
        
        # Progress tracking
        progress_placeholder = st.empty()
        status_placeholder = st.empty()
        
        with status_placeholder.container():
            st.info("🤖 Initializing intelligent agent...")
        
        try:
            # Get orchestrator
            orchestrator = get_orchestrator()
            
            # Configure options
            options = {
                "demo": headed_mode,
                "max_pages_per_site": max_pages
            }
            
            with status_placeholder.container():
                st.info("🧠 Analyzing task and selecting optimal sites...")
            
            # Execute with thread-safe async
            result = run_async_in_thread(
                orchestrator.execute_agentic_command(
                    user_query,
                    options,
                    str(uuid.uuid4()),
                    "streamlit-user"
                )
            )
            
            # Clear status
            status_placeholder.empty()
            
            # Display results
            if result.get("success"):
                st.success("✅ Task completed successfully!")
                
                # Selected product
                selected = result.get("selected_product")
                if selected:
                    st.markdown("### 🎯 Best Match Found")
                    
                    prod_col1, prod_col2, prod_col3 = st.columns([2, 1, 1])
                    
                    with prod_col1:
                        st.markdown(f"**{selected['title']}**")
                        if selected.get('specs'):
                            specs_text = " | ".join([f"{k}: {v}" for k, v in selected['specs'].items()])
                            st.caption(f"📊 Specs: {specs_text}")
                        
                        if selected.get('url'):
                            st.markdown(f"🔗 [View Product]({selected['url']})")
                    
                    with prod_col2:
                        if selected.get('price'):
                            st.metric("💰 Price", selected['price'])
                        if selected.get('rating'):
                            st.metric("⭐ Rating", f"{selected['rating']}/5")
                    
                    with prod_col3:
                        if selected.get('score'):
                            st.metric("🎯 AI Score", f"{selected['score']:.3f}")
                        if selected.get('reviews_count'):
                            st.metric("💬 Reviews", selected['reviews_count'])
                
                # Site breakdown
                st.markdown("### 📊 Search Results by Site")
                site_counts = result.get("per_site_counts", {})
                selected_sites = result.get("selected_sites", [])
                
                if site_counts:
                    site_cols = st.columns(len(site_counts))
                    for i, (site, count) in enumerate(site_counts.items()):
                        with site_cols[i]:
                            icon = {"amazon.in": "🛒", "flipkart.com": "🏪", "thesouledstore.com": "👕", "bewakoof.com": "😎", "blinkit.com": "🥬"}.get(site, "🌐")
                            st.metric(f"{icon} {site}", f"{count} products")
                
                # Action history with intelligence insights
                st.markdown("### 🔍 Execution Timeline")
                action_history = result.get("action_history", [])
                
                if action_history:
                    for action in action_history[-8:]:  # Show last 8 actions
                        action_type = action.get("type", "unknown")
                        status = action.get("status", "unknown")
                        
                        # Icon mapping
                        icons = {
                            "intelligent_site_selection": "🎯",
                            "llm_planning": "🧠", 
                            "navigate_to_site": "🌐",
                            "intelligent_search": "🔍",
                            "apply_filters": "🔧",
                            "context_analysis": "📊",
                            "intelligent_selection": "✨"
                        }
                        
                        icon = icons.get(action_type, "⚙️")
                        status_color = "🟢" if status == "ok" else "🔴" if status == "failed" else "🟡"
                        
                        with st.expander(f"{icon} {action_type.replace('_', ' ').title()} {status_color}"):
                            col1, col2 = st.columns(2)
                            
                            with col1:
                                st.markdown("**Input:**")
                                st.json(action.get("input", {}))
                            
                            with col2:
                                st.markdown("**Observation:**")
                                st.json(action.get("observation", {}))
                            
                            if action.get("llm_reasoning"):
                                st.markdown("**🧠 AI Reasoning:**")
                                st.info(action["llm_reasoning"])
                
                # Products preview
                products_preview = result.get("products_preview", [])
                if products_preview:
                    st.markdown("### 🛍️ Products Discovered")
                    
                    # Display in grid
                    cols = st.columns(3)
                    for i, product in enumerate(products_preview[:9]):
                        with cols[i % 3]:
                            with st.container():
                                st.markdown(f"**{product.get('title', 'Unknown')[:50]}...**")
                                
                                price_rating_col1, price_rating_col2 = st.columns(2)
                                with price_rating_col1:
                                    if product.get('price_raw'):
                                        st.caption(f"💰 {product['price_raw']}")
                                with price_rating_col2:
                                    if product.get('rating'):
                                        st.caption(f"⭐ {product['rating']}")
                                
                                if product.get('score'):
                                    st.progress(min(product['score'], 1.0))
                
                # Summary metrics
                st.markdown("### 📈 Execution Summary")
                summary_col1, summary_col2, summary_col3, summary_col4 = st.columns(4)
                
                with summary_col1:
                    st.metric("⏱️ Duration", f"{result.get('elapsed_sec', 0):.1f}s")
                with summary_col2:
                    st.metric("🔍 Sites Searched", len(selected_sites))
                with summary_col3:
                    st.metric("📦 Products Found", result.get('products_discovered', 0))
                with summary_col4:
                    st.metric("🧠 Intelligence", "Gemini" if gemini_key else "Heuristic")
                
            else:
                st.error("❌ Task execution failed")
                error_msg = result.get("error", "Unknown error occurred")
                st.error(f"Error: {error_msg}")
                
                # Show partial results if available
                if result.get("action_history"):
                    with st.expander("🔍 Debug Information"):
                        st.json(result)
        
        except Exception as e:
            status_placeholder.empty()
            st.error(f"❌ Execution failed: {str(e)}")
            
            if st.checkbox("Show debug details"):
                st.exception(e)

if __name__ == "__main__":
    main()
