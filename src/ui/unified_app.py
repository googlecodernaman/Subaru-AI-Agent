"""Unified Orchestrator Streamlit UI

Directly invokes `UnifiedOrchestrator` (Playwright-based) without going through
the FastAPI layer, useful for rapid local experimentation.
"""
import asyncio
import uuid
import streamlit as st
from typing import Dict, Any

from src.agents.unified_orchestrator import UnifiedOrchestrator

st.set_page_config(page_title="Unified Browsing Agent", page_icon="🧭", layout="wide")

@st.cache_resource(show_spinner=False)
def get_orchestrator():
    return UnifiedOrchestrator()

def _badge(text: str, color: str = "blue"):
    st.markdown(f"<span style='background:{color};padding:2px 6px;border-radius:4px;color:white;font-size:12px'>{text}</span>", unsafe_allow_html=True)

def render_product(product: Dict[str, Any]):
    if not product:
        return
    st.subheader("🎯 Selected Product")
    cols = st.columns([2,1])
    with cols[0]:
        st.markdown(f"**{product.get('title','N/A')}**")
        if product.get('price'): st.write(f"Price: {product['price']}")
        if product.get('rating'): st.write(f"Rating: {product['rating']} ⭐")
        if product.get('score'): _badge(f"Score {product['score']}", "#7B1FA2")
        if product.get('url'): st.write(f"[Open Link]({product['url']})")
    with cols[1]:
        st.metric("Products Discovered", product.get('total_candidates','-'))

def render_products_preview(products: list):
    if not products:
        return
    st.subheader("🔎 Top Candidates Preview")
    for p in products:
        with st.expander(p.get('title','(no title)')[:80]):
            line = []
            if p.get('price_raw'): line.append(f"💰 {p['price_raw']}")
            if p.get('rating'): line.append(f"⭐ {p['rating']}")
            if p.get('score'): line.append(f"Score {p['score']}")
            st.write(" | ".join(line))
            if p.get('url'): st.write(p['url'])

def render_action_history(history: list):
    if not history:
        return
    st.subheader("📋 Action History")
    for act in history:
        status = act.get('status')
        emoji = '✅' if status == 'ok' else '❌' if status == 'failed' else '⏳'
        with st.expander(f"{emoji} Step {act.get('step')}: {act.get('type')}"):
            st.json({k:v for k,v in act.items() if k not in {'step'}})

def main():
    st.title("🧭 Unified Browsing Agent (Direct Mode)")
    st.markdown("Uses the Playwright unified orchestrator directly inside Streamlit.")

    orch = get_orchestrator()

    with st.sidebar:
        st.header("Configuration")
        demo = st.checkbox("Headed Browser (demo)", value=True)
        st.caption("Disable for faster headless runs.")
        max_wait = st.slider("Artificial wait after search (ms)", 0, 3000, 0, 100)
        st.markdown("---")
        st.caption("Provide GROQ_API_KEY env before launch to allow LLM plan enhancement.")

    examples = [
        "Find best budget smartphone under 20000 on Amazon",
        "Show me trendy graphic t shirts under 1200 on thesouledstore and bewkoof",
        "Find wireless headphones with good battery backup under 3000",
        "Discover affordable running shoes with good reviews"
    ]
    ex_choice = st.selectbox("Examples", [""] + examples)
    command = st.text_area("Command", value=ex_choice, height=100)

    run = st.button("🚀 Run Agent", type="primary", disabled=not command.strip())
    if run:
        placeholder = st.empty()
        with st.spinner("Agent executing..."):
            # Use asyncio.run instead of manual event loop management
            try:
                result = asyncio.run(
                    orch.execute_agentic_command(
                        command=command,
                        options={"demo": demo},
                        request_id=str(uuid.uuid4()),
                        user_id="streamlit-user"
                    )
                )
            except Exception as e:
                st.error(f"Agent execution failed: {e}")
                result = {"success": False, "error": str(e)}

        if result.get('success'):
            st.success(f"Success in {result.get('elapsed_sec')}s")
        else:
            st.error("Execution failed")
            if result.get('error'): st.error(result['error'])

        per_site = result.get('per_site_counts', {})
        if per_site:
            st.subheader("📈 Per-Site Product Counts")
            st.write(per_site)

        render_product(result.get('selected_product') or {})
        render_products_preview(result.get('products_preview', []))
        render_action_history(result.get('action_history', []))

        with st.expander("Raw Result"):
            st.json(result)

if __name__ == "__main__":
    main()
