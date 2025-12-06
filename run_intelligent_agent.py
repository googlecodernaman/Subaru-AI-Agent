import argparse, asyncio, json, uuid, os
from src.agents.enhanced_unified_orchestrator import IntelligentOrchestrator


def build_parser():
    p = argparse.ArgumentParser(description="Run enhanced intelligent ecommerce agent")
    p.add_argument("command", help="Natural language instruction")
    p.add_argument("--headed", action="store_true", help="Run browser headed (demo mode)")
    p.add_argument("--raw", action="store_true", help="Print full JSON (not truncated)")
    p.add_argument("--gemini-key", help="Gemini API key (or set GEMINI_API_KEY env var)")
    return p

async def main():
    parser = build_parser()
    args = parser.parse_args()
    
    # Set API key if provided
    if args.gemini_key:
        os.environ["GEMINI_API_KEY"] = args.gemini_key
    
    orch = IntelligentOrchestrator()
    result = await orch.execute_agentic_command(
        args.command,
        {"demo": args.headed},
        str(uuid.uuid4()),
        "cli"
    )
    if args.raw:
        print(json.dumps(result, indent=2)[:100000])
    else:
        summary = {
            k: result.get(k) for k in ["success","products_discovered","per_site_counts","selected_product","elapsed_sec","selected_sites"]
        }
        print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
