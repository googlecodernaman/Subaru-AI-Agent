"""
Simple Streamlit app for testing the intelligent agent
"""
import streamlit as st
import asyncio
import json
import time
from datetime import datetime

# Simple mock data for testing UI
MOCK_RESULTS = {
    "success": True,
    "products_discovered": 12,
    "per_site_counts": {
        "amazon.in": 8,
        "flipkart.com": 4
    },
    "selected_product": {
        "title": "Samsung Galaxy M34 5G (Dark Blue,6GB,128GB)|120Hz sAMOLED Display|50MP Triple Camera|6000 mAh Battery|4 Gen OS Upgrade & 5 Year Security Update|16.55cm(6.5\")",
        "price": "₹16,999",
        "rating": 4.2,
        "url": "https://amazon.in/product/sample",
        "score": 0.85,
        "specs": {
            "ram": "6GB",
            "storage": "128GB", 
            "camera": "50MP",
            "battery": "6000mAh"
        },
        "reviews_count": 8543
    },
    "elapsed_sec": 18.5,
    "selected_sites": ["amazon.in", "flipkart.com"]
}

def main():
    st.set_page_config(
        page_title="Subaru AI - Intelligent E-commerce Agent",
        page_icon="🛒",
        layout="wide"
    )
    
    st.title("🛒 Subaru AI - Intelligent E-commerce Agent")
    st.markdown("### Smart product discovery across multiple e-commerce platforms")
    
    # Sidebar with system info
    with st.sidebar:
        st.header("🤖 System Status")
        st.success("✅ System Online")
        st.info("🔗 Gemini AI Connected")
        st.info("🌐 Multi-site Ready")
        
        st.header("📊 Supported Sites")
        st.write("• Amazon.in")
        st.write("• Flipkart.com") 
        st.write("• Blinkit.com")
        st.write("• TheSouledStore.com")
        st.write("• Bewakoof.com")
    
    # Main search interface
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.header("🔍 Product Search")
        
        # Search input
        search_query = st.text_input(
            "What are you looking for?",
            placeholder="e.g., find best smartphone under 20000",
            help="Be specific about product type, budget, and preferences"
        )
        
        # Search options
        with st.expander("🔧 Advanced Options"):
            demo_mode = st.checkbox("Demo Mode (Show Browser)", value=True)
            max_products = st.slider("Max Products", 5, 25, 15)
            
        # Search button
        if st.button("🚀 Search Products", type="primary", use_container_width=True):
            if search_query:
                search_results = run_search(search_query, demo_mode, max_products)
                display_results(search_results)
            else:
                st.warning("Please enter a search query")
    
    with col2:
        st.header("💡 Example Queries")
        
        example_queries = [
            "find best smartphone under 20000",
            "gaming laptop HP Dell Asus under 50000", 
            "naruto merchandise t-shirt hoodie",
            "fresh vegetables groceries delivery",
            "wireless headphones sony bose"
        ]
        
        for query in example_queries:
            if st.button(f"📱 {query}", key=f"example_{hash(query)}"):
                st.session_state.search_query = query
                st.rerun()

def run_search(query: str, demo_mode: bool, max_products: int):
    """Run the search with progress indicators"""
    
    # Create progress indicators
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # Simulate search process
    steps = [
        ("🎯 Analyzing query and selecting sites...", 0.2),
        ("🧠 Generating intelligent search plan...", 0.4),  
        ("🌐 Navigating to e-commerce sites...", 0.6),
        ("🔍 Searching and extracting products...", 0.8),
        ("⚡ Analyzing and ranking results...", 1.0)
    ]
    
    for step_text, progress in steps:
        status_text.text(step_text)
        progress_bar.progress(progress)
        time.sleep(1.2)  # Simulate processing time
    
    status_text.text("✅ Search completed!")
    progress_bar.progress(1.0)
    
    # Return mock results for now
    return MOCK_RESULTS

def display_results(results):
    """Display search results in a nice format"""
    
    if not results.get("success"):
        st.error(f"❌ Search failed: {results.get('error', 'Unknown error')}")
        return
    
    # Success metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Products Found", results["products_discovered"])
    
    with col2:
        st.metric("Sites Searched", len(results["selected_sites"]))
    
    with col3:
        st.metric("Time Taken", f"{results['elapsed_sec']}s")
    
    with col4:
        selected = results.get("selected_product")
        if selected and selected.get("score"):
            st.metric("Best Match Score", f"{selected['score']:.2f}")
    
    # Selected product
    selected_product = results.get("selected_product")
    if selected_product:
        st.header("🏆 Best Match")
        
        with st.container():
            st.markdown(f"**{selected_product['title']}**")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Price", selected_product.get("price", "N/A"))
            
            with col2:
                rating = selected_product.get("rating")
                if rating:
                    st.metric("Rating", f"{rating}⭐")
            
            with col3:
                reviews = selected_product.get("reviews_count")
                if reviews:
                    st.metric("Reviews", f"{reviews:,}")
            
            # Specifications
            specs = selected_product.get("specs", {})
            if specs:
                st.subheader("📋 Specifications")
                spec_cols = st.columns(len(specs))
                for i, (key, value) in enumerate(specs.items()):
                    with spec_cols[i]:
                        st.write(f"**{key.upper()}**: {value}")
    
    # Site breakdown
    st.header("📊 Results by Site")
    site_counts = results["per_site_counts"]
    
    for site, count in site_counts.items():
        st.write(f"• **{site}**: {count} products")
    
    # Raw JSON for debugging
    with st.expander("🔧 Raw Results (JSON)"):
        st.json(results)

if __name__ == "__main__":
    main()
