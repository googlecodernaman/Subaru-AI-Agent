"""
Working Streamlit app that connects to the intelligent agent
"""
import streamlit as st
import asyncio
import sys
import json
import time
import threading
import platform
import subprocess
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from src.agents.enhanced_unified_orchestrator import IntelligentOrchestrator

# Apply Windows event loop fix at module load time - BEFORE any async operations
def setup_windows_event_loop():
    """Setup Windows-compatible event loop for Playwright"""
    if platform.system() == "Windows":
        # Use ProactorEventLoop for Windows subprocess support
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        print("🔧 Applied Windows ProactorEventLoop policy")

# Apply immediately on module import
setup_windows_event_loop()

def run_playwright_in_subprocess(query: str, headless: bool = True):
    """
    Run Playwright in a separate subprocess to avoid Windows event loop issues.
    This is the most reliable approach for Streamlit + Playwright on Windows.
    """
    import json
    import subprocess
    import sys
    
    # Create a script to run the agent
    script = f'''
import asyncio
import sys
import json
import platform

# Windows event loop fix
if platform.system() == "Windows":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

sys.path.insert(0, r"{sys.path[0] if sys.path else '.'}")

from src.agents.enhanced_unified_orchestrator import IntelligentOrchestrator

async def main():
    try:
        orchestrator = IntelligentOrchestrator()
        result = await orchestrator.execute_agentic_command(
            command={repr(query)},
            options={{"demo": {not headless}}},
            request_id="subprocess-{int(time.time())}"
        )
        print(json.dumps(result, default=str))
    except Exception as e:
        print(json.dumps({{"success": False, "error": str(e)}}))

asyncio.run(main())
'''
    
    try:
        # Run in subprocess with fresh Python interpreter
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=300,  # 5 minute timeout (login + search can take time)
            cwd=r"e:\subaru.ai"
        )
        
        # Parse the JSON output
        output = result.stdout.strip()
        if output:
            # Find the last JSON object in output (in case of debug prints)
            lines = output.split('\n')
            for line in reversed(lines):
                line = line.strip()
                if line.startswith('{') and line.endswith('}'):
                    return json.loads(line)
        
        # If no valid JSON, return error
        return {
            "success": False,
            "error": f"No valid output. stderr: {result.stderr[:500] if result.stderr else 'None'}"
        }
        
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Search timed out after 5 minutes. The site may be slow or there was an issue with login."}
    except Exception as e:
        return {"success": False, "error": str(e)}

async def run_intelligent_agent_async(query: str, headless: bool = True):
    """Run the intelligent agent directly with async support"""
    
    try:
        print(f"🔧 Creating orchestrator for query: '{query}' (headless={headless})")
        orchestrator = IntelligentOrchestrator()
        print("🔧 Orchestrator created successfully")
        
        # Execute with headless mode setting
        print(f"🔧 Starting execution with demo={not headless}")
        result = await orchestrator.execute_agentic_command(
            command=query,
            options={"demo": not headless},  # demo=True means headed mode
            request_id=f"live-ui-{int(time.time())}"
        )
        
        print(f"🔧 Execution completed: success={result.get('success')}")
        return result
        
    except Exception as e:
        print(f"🔧 Exception in run_intelligent_agent_async: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "error": str(e)
        }

def run_intelligent_agent(query: str, headless: bool = True):
    """Run the intelligent agent - uses subprocess approach for Windows reliability"""
    
    # Use subprocess approach for maximum Windows compatibility
    print(f"🔧 Running agent via subprocess for query: '{query}'")
    return run_playwright_in_subprocess(query, headless)

def main():
    st.set_page_config(
        page_title="Subaru AI - Live Agent",
        page_icon="🛒",
        layout="wide"
    )
    
    st.title("🛒 Subaru AI - Live Intelligent Agent")
    st.markdown("### Real-time product discovery with AI-powered automation")
    
    # Sidebar
    with st.sidebar:
        st.header("🤖 System Status")
        st.success("✅ Live Agent Ready")
        st.info("🔗 Gemini AI Active")
        st.info("🌐 Browser Automation")
        
        st.header("📊 Features")
        st.write("• Multi-site search")
        st.write("• AI-powered selection")
        st.write("• Real-time browser automation")
        st.write("• Intelligent product scoring")
        st.write("• Elasticsearch caching")
        
        st.header("⚙️ Settings")
        headless_mode = st.checkbox("Headless Mode", value=True, help="Run browser in background (uncheck to see browser)")
        
        # Elasticsearch Cache Status
        st.header("📦 Cache Status")
        try:
            from src.storage.elasticsearch_client import get_elasticsearch_cache
            es_cache = get_elasticsearch_cache()
            if es_cache.is_available():
                st.success("✅ Elasticsearch Connected")
                # Note: Can't run async in sidebar easily, show basic status
                st.write("Cache: Active")
            else:
                st.warning("⚠️ Elasticsearch Offline")
                st.write("Running without cache")
                with st.expander("🔧 Setup Instructions"):
                    st.code("""# Start Elasticsearch with Docker:
docker run -d --name elasticsearch \\
  -p 9200:9200 \\
  -e "discovery.type=single-node" \\
  -e "xpack.security.enabled=false" \\
  elasticsearch:8.11.0""", language="bash")
        except Exception as e:
            st.error(f"Cache error: {e}")
    
    # Main interface
    st.header("🔍 Live Product Search")
    
    # Search input
    search_query = st.text_input(
        "Enter your search query:",
        placeholder="find best smartphone under 20000",
        help="Be specific about what you're looking for"
    )
    
    # Example buttons
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("📱 Smartphones"):
            search_query = "find best smartphone under 20000"
    with col2:
        if st.button("💻 Laptops"):
            search_query = "gaming laptop under 50000"
    with col3:
        if st.button("👕 Merchandise"):
            search_query = "find naruto anime t-shirt and add to cart"
    
    # Search execution
    if st.button("🚀 Search Now", type="primary", use_container_width=True):
        if search_query:
            with st.spinner("🔄 Running intelligent agent..."):
                # Show progress
                progress_container = st.container()
                with progress_container:
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    # Simulate progress while running
                    status_text.text("🎯 Starting intelligent agent...")
                    progress_bar.progress(0.1)
                    
                    # Run the actual agent with headless mode setting
                    results = run_intelligent_agent(search_query, headless_mode)
                    
                    progress_bar.progress(1.0)
                    status_text.text("✅ Search completed!")
                
                # Display results
                display_results(results, search_query)
        else:
            st.warning("Please enter a search query")

def display_results(results, query):
    """Display the search results"""
    
    st.header("📊 Search Results")
    
    if not results.get("success"):
        st.error(f"❌ Search failed: {results.get('error', 'Unknown error')}")
        
        # Show debug info
        with st.expander("🔧 Debug Information"):
            st.json(results)
        return
    
    # Check if results came from cache
    action_history = results.get("action_history", [])
    cache_hit = any(a.get("type") in ["elasticsearch_cache_hit", "cache_hit"] for a in action_history)
    
    if cache_hit:
        st.info("⚡ **Results from Elasticsearch cache** (instant retrieval)")
    
    # Success metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Products Found", results.get("products_discovered", 0))
    
    with col2:
        sites = results.get("selected_sites", [])
        st.metric("Sites Searched", len(sites))
    
    with col3:
        elapsed = results.get("elapsed_sec", 0)
        cache_label = "⚡ Cached" if cache_hit else "🌐 Live"
        st.metric("Time Taken", f"{elapsed}s", cache_label)
    
    with col4:
        selected = results.get("selected_product")
        if selected and selected.get("score"):
            st.metric("Match Score", f"{selected['score']:.2f}")
    
    # Display Intent Analysis (new intelligent reasoning info)
    intent = results.get("intent_analysis")
    if intent:
        with st.expander("🧠 AI Intent Analysis", expanded=True):
            col1, col2 = st.columns(2)
            
            with col1:
                product_info = intent.get("product", {})
                st.write("**Product Identified:**")
                st.write(f"• Type: {product_info.get('type', 'Unknown')}")
                st.write(f"• Category: {product_info.get('category', 'general')}")
                if product_info.get("search_keywords"):
                    st.write(f"• Search Terms: {', '.join(product_info.get('search_keywords', []))}")
            
            with col2:
                budget = intent.get("budget", {})
                st.write("**Budget Analysis:**")
                if budget.get("max"):
                    st.write(f"• Maximum: ₹{budget.get('max'):,.0f}")
                if budget.get("optimal_range"):
                    st.write(f"• Target Range: ₹{budget['optimal_range'][0]:,.0f} - ₹{budget['optimal_range'][1]:,.0f}")
                st.write(f"• Strategy: {budget.get('strategy', 'flexible')}")
            
            # Action Intent
            action_intent = intent.get("action_intent", {})
            if action_intent:
                st.write("**Action Intent:**")
                st.write(f"• Primary: {action_intent.get('primary_action', 'search')}")
                st.write(f"• Add to Cart: {'✅' if action_intent.get('add_to_cart') else '❌'}")
                st.write(f"• Add to Wishlist: {'✅' if action_intent.get('add_to_wishlist') else '❌'}")
    
    # Best product
    selected_product = results.get("selected_product")
    if selected_product:
        st.success("🏆 **Best Match Found!**")
        
        with st.container():
            st.markdown(f"### {selected_product.get('title', 'Unknown Product')}")
            
            # Product metrics
            col1, col2, col3 = st.columns(3)
            
            with col1:
                price = selected_product.get("price", "N/A")
                st.metric("💰 Price", price)
            
            with col2:
                rating = selected_product.get("rating")
                if rating:
                    st.metric("⭐ Rating", f"{rating}/5")
                else:
                    st.metric("⭐ Rating", "N/A")
            
            with col3:
                reviews = selected_product.get("reviews_count")
                if reviews:
                    st.metric("💬 Reviews", f"{reviews:,}")
                else:
                    st.metric("💬 Reviews", "N/A")
            
            # Specifications
            specs = selected_product.get("specs", {})
            if specs:
                st.subheader("📋 Key Specifications")
                spec_cols = st.columns(min(4, len(specs)))
                for i, (key, value) in enumerate(specs.items()):
                    with spec_cols[i % 4]:
                        st.write(f"**{key.upper()}:** {value}")
            
            # Product URL
            url = selected_product.get("url")
            if url:
                st.markdown(f"🔗 [View Product]({url})")
    
    # Product Comparison
    comparison = results.get("product_comparison")
    if comparison and comparison.get("winner"):
        with st.expander("📊 Product Comparison Analysis"):
            winner = comparison.get("winner", {})
            st.write(f"**🏆 Winner:** {winner.get('title', 'Unknown')}")
            st.write(f"**Score:** {winner.get('score', 0):.2f}")
            
            if comparison.get("recommendation"):
                st.write(f"**Recommendation:** {comparison.get('recommendation')}")
            
            if comparison.get("alternatives"):
                st.write("**Alternatives:**")
                for alt in comparison.get("alternatives", []):
                    if isinstance(alt, dict):
                        st.write(f"• {alt.get('title', alt)}")
                    else:
                        st.write(f"• {alt}")
    
    # Add to cart result
    cart_result = results.get("add_to_cart_result")
    if cart_result:
        if cart_result.get("success"):
            st.success(f"🛒 {cart_result.get('message', 'Added to cart successfully!')}")
            st.balloons()  # Celebrate successful cart addition!
        else:
            st.warning(f"⚠️ {cart_result.get('message', 'Could not add to cart')}")
            if cart_result.get("error"):
                st.error(f"Error: {cart_result['error']}")
    
    # Add to wishlist result
    wishlist_result = results.get("add_to_wishlist_result")
    if wishlist_result:
        if wishlist_result.get("success"):
            st.success(f"💜 {wishlist_result.get('message', 'Added to wishlist!')}")
        else:
            st.warning(f"⚠️ {wishlist_result.get('message', 'Could not add to wishlist')}")
    
    # Site breakdown
    st.subheader("🌐 Results by Site")
    site_counts = results.get("per_site_counts", {})
    
    if site_counts:
        for site, count in site_counts.items():
            st.write(f"• **{site}**: {count} products")
    else:
        st.write("No site breakdown available")
    
    # Selected sites
    selected_sites = results.get("selected_sites", [])
    if selected_sites:
        st.write(f"**Sites targeted:** {', '.join(selected_sites)}")
    
    # Action History (show intelligent agent steps)
    with st.expander("🔄 Intelligent Agent Steps"):
        for action in action_history:
            step = action.get("step", "?")
            action_type = action.get("type", "unknown")
            status = action.get("status", "pending")
            
            status_icon = "✅" if status == "ok" else "⚠️" if status == "warning" else "❌"
            st.write(f"{status_icon} **Step {step}:** {action_type}")
            
            # Show LLM reasoning if available
            reasoning = action.get("llm_reasoning")
            if reasoning:
                st.caption(f"   💭 {reasoning}")
    
    # Raw results for debugging
    with st.expander("🔧 Full Results (JSON)"):
        st.json(results)

if __name__ == "__main__":
    main()
