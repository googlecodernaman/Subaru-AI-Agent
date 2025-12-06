<p align="center">
  <img src="https://img.shields.io/badge/Agentic_AI-E--Commerce-blueviolet?style=for-the-badge&logo=robot&logoColor=white" alt="Agentic AI"/>
  <img src="https://img.shields.io/badge/Python-3.10+-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/Playwright-Browser_Automation-green?style=for-the-badge&logo=playwright&logoColor=white" alt="Playwright"/>
  <img src="https://img.shields.io/badge/LLM-Gemini_%7C_Groq-orange?style=for-the-badge&logo=google&logoColor=white" alt="LLM"/>
</p>

<h1 align="center">🤖 Subaru AI — Autonomous E-Commerce Agent</h1>

<p align="center">
  <strong>An Agentic AI system that autonomously browses, searches, compares, and purchases products on e-commerce websites using natural language commands.</strong>
</p>

<p align="center">
  <a href="#-what-is-agentic-ai">What is Agentic AI?</a> •
  <a href="#-key-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-usage">Usage</a> •
  <a href="#-demo">Demo</a>
</p>

---

## 🧠 What is Agentic AI?

**Agentic AI** represents the next evolution in artificial intelligence—systems that don't just respond to queries but **autonomously take actions** to achieve goals. Unlike traditional chatbots that only provide information, Agentic AI systems:

| Traditional AI | Agentic AI (This Project) |
|----------------|---------------------------|
| Answers questions | **Executes tasks autonomously** |
| Requires step-by-step instructions | **Decomposes goals into sub-tasks** |
| Single-turn interactions | **Multi-step planning & execution** |
| Passive responses | **Active browser manipulation** |
| No environmental interaction | **Real-time DOM interaction & verification** |

### 🎯 This Project Demonstrates:

```
User: "Find me a gaming laptop with RTX 4060, i7 processor under 1 lakh on Amazon and add to wishlist"
```

**The Agent Autonomously:**
1. 🔍 **Reasons** about the request using LLM (Gemini/Groq)
2. 📋 **Plans** a multi-step execution strategy
3. 🌐 **Navigates** to Amazon.in
4. 🔎 **Searches** with optimized queries ("gaming laptop RTX 4060 i7")
5. 💰 **Filters** products by price range
6. 📊 **Analyzes** product listings using NLU
7. ✅ **Verifies** specs match requirements (RTX 4060, i7, under ₹1L)
8. ❤️ **Adds to wishlist** with confirmation
9. 📝 **Reports** results back to user

---

## ✨ Key Features

### 🤖 Autonomous Agent Capabilities

- **Natural Language Understanding**: Understands complex, multi-part shopping requests
- **Dynamic Intent Extraction**: Extracts product type, specs, budget, and actions from any query
- **Intelligent Site Selection**: Automatically chooses best e-commerce site for product category
- **Adaptive Execution**: Handles popups, CAPTCHAs, and dynamic page content
- **Self-Verification**: Confirms actions were successful before proceeding

### 🧪 Robust & Production-Ready

- **Typo Tolerance**: Handles "gameing lapotp" → "gaming laptop"
- **Multi-Site Support**: Amazon, Flipkart, Myntra, Ajio, TheSouledStore, Bewakoof
- **Persistent Login**: Maintains authenticated sessions across runs
- **Adversarial Testing**: 100% pass rate on 29+ edge case tests
- **Fallback Reasoning**: Works even without LLM (rule-based fallback)

### 🔧 Technical Highlights

| Component | Technology |
|-----------|------------|
| **Browser Automation** | Playwright (async, anti-detection) |
| **LLM Integration** | Google Gemini (primary), Groq Llama (fallback) |
| **NLU/NER** | Custom intent parser + DistilBERT extraction |
| **UI** | Streamlit (real-time status updates) |
| **API** | FastAPI (REST endpoints) |
| **Storage** | SQLite (session logs, task history) |
| **Testing** | Pytest (unit + integration + adversarial) |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER INTERFACE                               │
│                    (Streamlit UI / CLI / API)                        │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    INTELLIGENT REASONING ENGINE                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                  │
│  │   Intent    │  │   Dynamic   │  │    Site     │                  │
│  │  Analysis   │──│   Product   │──│  Selection  │                  │
│  │   (LLM)     │  │ Extraction  │  │   Logic     │                  │
│  └─────────────┘  └─────────────┘  └─────────────┘                  │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   ENHANCED UNIFIED ORCHESTRATOR                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                  │
│  │    Task     │  │   Action    │  │   State     │                  │
│  │  Planning   │──│  Executor   │──│  Manager    │                  │
│  │             │  │             │  │             │                  │
│  └─────────────┘  └─────────────┘  └─────────────┘                  │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      PLAYWRIGHT RUNNER                               │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                  │
│  │ Persistent  │  │    Anti-    │  │   Action    │                  │
│  │   Context   │──│  Detection  │──│ Verification│                  │
│  │   (Login)   │  │   Scripts   │  │             │                  │
│  └─────────────┘  └─────────────┘  └─────────────┘                  │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    E-COMMERCE WEBSITES                               │
│     Amazon.in  │  Flipkart  │  Myntra  │  Ajio  │  + More           │
└─────────────────────────────────────────────────────────────────────┘
```

### Agent Decision Flow

```mermaid
graph TD
    A[User Query] --> B{Intent Analysis}
    B --> C[Extract Product Type]
    B --> D[Extract Specs/Budget]
    B --> E[Detect Actions]
    
    C --> F{Known Category?}
    F -->|Yes| G[Use Category Rules]
    F -->|No| H[Dynamic NLU Extraction]
    
    G --> I[Select Best Sites]
    H --> I
    
    I --> J[Generate Search Query]
    J --> K[Execute Browser Actions]
    
    K --> L{Action Success?}
    L -->|Yes| M[Continue to Next Step]
    L -->|No| N[Retry with Fallback]
    
    M --> O{More Actions?}
    O -->|Yes| K
    O -->|No| P[Return Results]
    
    N --> L
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+ (for Playwright)
- API Key: Gemini or Groq

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/subaru-ai.git
cd subaru-ai

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

### Configuration

Create a `.env` file in the project root:

```env
# LLM API Keys (at least one required)
GEMINI_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here

# Optional: Site Credentials for authenticated actions
AMAZON_EMAIL=your_email@example.com
AMAZON_PASSWORD=your_password
```

### Run the Agent

```bash
# Start Streamlit UI
streamlit run src/ui/app.py

# Or run via CLI
python run_unified_agent.py "Find gaming laptop under 80000 on Amazon"
```

---

## 📖 Usage

### Natural Language Commands

The agent understands a wide variety of natural language commands:

```python
# Simple product search
"Find me wireless headphones under 5000"

# Multi-constraint search
"Search for Samsung phone with 8GB RAM under 25000 on Flipkart"

# Action commands
"Add the first iPhone 15 to my Amazon wishlist"

# Complex queries with typos (handled automatically!)
"gameing lapotp with rtx 4060 i7 16gb under 1 lakh"

# Comparison queries
"Compare iPhone 15 vs Samsung S24"

# Fashion searches
"Anime hoodie for winter on Souled Store"
```

### Supported Actions

| Action | Example Command |
|--------|-----------------|
| **Search** | "Find RTX 4070 laptops" |
| **Filter by Price** | "Under 50000", "Below 1 lakh" |
| **Filter by Rating** | "4+ stars", "Highly rated" |
| **Add to Cart** | "Add to cart", "Buy this" |
| **Add to Wishlist** | "Save for later", "Add to wishlist" |
| **Login** | "Login to Amazon" (uses saved credentials) |
| **Compare** | "Compare products" |

### Supported Sites

| Site | Categories |
|------|------------|
| **Amazon.in** | Electronics, Everything |
| **Flipkart.com** | Electronics, Fashion |
| **Myntra.com** | Fashion |
| **Ajio.com** | Fashion |
| **TheSouledStore.com** | Anime/Fandom Merchandise |
| **Bewakoof.com** | Casual Wear |
| **Croma.com** | Electronics, Appliances |

---

## 🎬 Demo

### Example: Gaming Laptop Search

**Input:**
```
Find me a gaming laptop with RTX 4060 and i7 processor under 1 lakh on Amazon
```

**Agent Execution:**
```
🔍 Analyzing intent...
   └─ Product: gaming laptop
   └─ Specs: RTX 4060, i7
   └─ Budget: ₹100,000
   └─ Site: amazon.in

🌐 Opening Amazon.in...
   └─ ✅ Page loaded

🔎 Searching: "gaming laptop RTX 4060 i7"...
   └─ ✅ Search results loaded

💰 Applying price filter: ₹70,000 - ₹100,000...
   └─ ✅ Filter applied

📊 Analyzing 24 products...
   └─ Filtering by specs: RTX 4060, i7
   └─ Found 8 matching products

📋 Top Results:
   1. ASUS TUF Gaming F15 - ₹94,990 ⭐ 4.3
   2. Acer Nitro V Gaming - ₹89,990 ⭐ 4.1
   3. HP Victus Gaming - ₹87,990 ⭐ 4.2

✅ Task completed successfully!
```

---

## 🧪 Testing

```bash
# Run all tests
pytest

# Run adversarial tests (edge cases)
pytest tests/test_adversarial.py -v

# Run with coverage
pytest --cov=src --cov-report=html
```

### Adversarial Test Coverage

The agent is tested against 29+ adversarial scenarios:

- ✅ Typo handling ("headpones" → "headphones")
- ✅ Paraphrase robustness ("Show me" vs "Find" vs "Search for")
- ✅ Budget parsing ("50k", "1 lakh", "₹50000")
- ✅ Site extraction from context
- ✅ Non-product query detection
- ✅ Substring matching bugs ("watching" ≠ "watch")

---

## 📁 Project Structure

```
subaru-ai/
├── src/
│   ├── agents/
│   │   ├── enhanced_unified_orchestrator.py  # Main agent orchestrator
│   │   ├── intelligent_reasoning.py          # NLU & intent analysis
│   │   └── commands.py                       # Action definitions
│   ├── executors/
│   │   ├── playwright_runner.py              # Browser automation
│   │   ├── dynamic_action_executor.py        # Action execution
│   │   └── chromeprofile.py                  # Persistent login manager
│   ├── nlu/
│   │   ├── enhanced_llm_client.py            # Gemini/Groq clients
│   │   └── intent_schema.json                # Intent validation schema
│   ├── perception/
│   │   └── ner.py                            # Named entity recognition
│   ├── ui/
│   │   └── app.py                            # Streamlit interface
│   └── api/
│       └── server.py                         # FastAPI backend
├── configs/
│   └── sites/                                # Site-specific selectors
├── tests/
│   ├── test_adversarial.py                   # Edge case tests
│   └── integration/                          # Integration tests
├── requirements.txt
└── README.md
```

---

## 🔮 Roadmap

- [ ] **Vision Integration**: Screenshot analysis for dynamic sites
- [ ] **Voice Commands**: Speech-to-text input
- [ ] **Multi-Agent**: Parallel site searching
- [ ] **Price Tracking**: Historical price monitoring
- [ ] **Smart Recommendations**: ML-based product suggestions

---

## 🤝 Contributing

Contributions are welcome! Please read our contributing guidelines and submit PRs.

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

<p align="center">
  <strong>Built with ❤️ for the future of Agentic AI</strong>
</p>

<p align="center">
  <sub>⭐ Star this repo if you find it useful!</sub>
</p>
