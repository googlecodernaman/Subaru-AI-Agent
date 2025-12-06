"""
Chrome Profile Manager for Persistent Login Sessions

This module provides utilities for managing browser login sessions.
Users can run this script directly to login to sites manually.

Usage:
    python -m src.executors.chromeprofile
    python -m src.executors.chromeprofile --site amazon.in
    python -m src.executors.chromeprofile --list
"""

import os
import sys
import asyncio
import argparse
from pathlib import Path
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.executors.playwright_runner import PlaywrightRunner
from src.utils.logging import get_logger

logger = get_logger(__name__)


# Supported sites for login - use main site URL (cookies are domain-wide)
# The user can navigate to login from the main page
SUPPORTED_SITES = {
    "amazon.in": "https://www.amazon.in",
    "amazon.com": "https://www.amazon.com",
    "flipkart.com": "https://www.flipkart.com",
    "myntra.com": "https://www.myntra.com",
    "ajio.com": "https://www.ajio.com",
    "thesouledstore.com": "https://www.thesouledstore.com",
    "bewakoof.com": "https://www.bewakoof.com",
}


def get_auth_state_dir() -> Path:
    """Get the authentication state directory"""
    return Path.home() / ".subaru_ai" / "auth_states"


def get_browser_profile_dir() -> Path:
    """Get the browser profile directory"""
    return Path.home() / ".subaru_ai" / "browser_profile"


def list_saved_sessions():
    """List all saved login sessions"""
    auth_dir = get_auth_state_dir()
    profile_dir = get_browser_profile_dir()
    
    print("\n" + "=" * 60)
    print("🔐 Saved Login Sessions")
    print("=" * 60)
    
    if profile_dir.exists():
        print(f"\n📁 Browser Profile: {profile_dir}")
        print("   (This maintains login sessions automatically)")
    
    if not auth_dir.exists():
        print("\n❌ No saved authentication states found.")
        print(f"   Directory: {auth_dir}")
        return
    
    auth_files = list(auth_dir.glob("*_auth.json"))
    
    if not auth_files:
        print("\n❌ No saved authentication states found.")
        return
    
    print(f"\n📋 Found {len(auth_files)} saved session(s):")
    print("-" * 40)
    
    for auth_file in sorted(auth_files):
        site = auth_file.stem.replace("_auth", "")
        modified = datetime.fromtimestamp(auth_file.stat().st_mtime)
        size = auth_file.stat().st_size
        
        print(f"  ✅ {site}")
        print(f"     Last saved: {modified.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"     Size: {size:,} bytes")
        print()


async def login_to_site(site: str, timeout: int = 180):
    """
    Open browser for manual login to a site.
    
    Args:
        site: Site domain (e.g., 'amazon.in')
        timeout: Maximum seconds to wait for login
    """
    print("\n" + "=" * 60)
    print(f"🔐 Manual Login: {site}")
    print("=" * 60)
    
    runner = PlaywrightRunner(headless=False, use_persistent_context=True)
    
    try:
        await runner.start(headed=True)
        
        # Get login URL
        login_url = SUPPORTED_SITES.get(site)
        if not login_url:
            login_url = f"https://www.{site}"
        
        print(f"\n📍 Opening: {login_url}")
        print(f"⏰ You have {timeout} seconds to complete login")
        print("\n" + "-" * 40)
        print("Instructions:")
        print("1. Complete the login in the browser window")
        print("2. The script will auto-detect when you're logged in")
        print("3. Your session will be saved automatically")
        print("-" * 40 + "\n")
        
        await runner.open_url(login_url)
        
        # Wait for login to complete
        start_time = asyncio.get_event_loop().time()
        check_interval = 3
        
        while (asyncio.get_event_loop().time() - start_time) < timeout:
            elapsed = int(asyncio.get_event_loop().time() - start_time)
            remaining = timeout - elapsed
            
            print(f"\r⏳ Waiting for login... ({remaining}s remaining)", end="", flush=True)
            
            if await runner.is_logged_in(site):
                print(f"\n\n✅ Login detected!")
                await runner.save_auth_state(site)
                print(f"✅ Session saved for {site}")
                print("\n🎉 You can now use the agent with this site!")
                return True
            
            await asyncio.sleep(check_interval)
        
        print(f"\n\n⚠️ Login timeout after {timeout} seconds")
        
        # Ask if user wants to save anyway
        response = input("\nDo you want to save the current session anyway? (y/n): ")
        if response.lower() == 'y':
            await runner.save_auth_state(site)
            print(f"✅ Session saved for {site}")
            return True
        
        return False
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Login cancelled by user")
        return False
        
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        return False
        
    finally:
        await runner.stop()


async def login_interactive():
    """Interactive login flow - let user choose which site"""
    print("\n" + "=" * 60)
    print("🔐 Interactive Login Setup")
    print("=" * 60)
    
    print("\nAvailable sites:")
    sites = list(SUPPORTED_SITES.keys())
    for i, site in enumerate(sites, 1):
        print(f"  {i}. {site}")
    print(f"  {len(sites) + 1}. Enter custom site")
    print(f"  0. Cancel")
    
    try:
        choice = input("\nSelect a site (number): ").strip()
        
        if choice == "0":
            print("Cancelled.")
            return
        
        choice_num = int(choice)
        
        if choice_num == len(sites) + 1:
            site = input("Enter site domain (e.g., 'example.com'): ").strip()
        elif 1 <= choice_num <= len(sites):
            site = sites[choice_num - 1]
        else:
            print("Invalid choice.")
            return
        
        await login_to_site(site)
        
    except (ValueError, KeyboardInterrupt):
        print("\nCancelled.")


async def check_login_status(site: str):
    """Check if user is logged in to a site"""
    print(f"\n🔍 Checking login status for {site}...")
    
    runner = PlaywrightRunner(headless=False, use_persistent_context=True)
    
    try:
        await runner.start(headed=True)
        
        url = f"https://www.{site}"
        await runner.open_url(url)
        
        await asyncio.sleep(3)  # Wait for page to load
        
        if await runner.is_logged_in(site):
            print(f"✅ You ARE logged in to {site}")
        else:
            print(f"❌ You are NOT logged in to {site}")
        
    finally:
        await runner.stop()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Manage browser login sessions for the agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.executors.chromeprofile
      Interactive login mode - choose a site
      
  python -m src.executors.chromeprofile --site amazon.in
      Login to a specific site
      
  python -m src.executors.chromeprofile --list
      List all saved login sessions
      
  python -m src.executors.chromeprofile --check amazon.in
      Check if logged in to a site
"""
    )
    
    parser.add_argument(
        "--site", "-s",
        type=str,
        help="Site to login to (e.g., 'amazon.in')"
    )
    
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="List all saved login sessions"
    )
    
    parser.add_argument(
        "--check", "-c",
        type=str,
        metavar="SITE",
        help="Check login status for a site"
    )
    
    parser.add_argument(
        "--timeout", "-t",
        type=int,
        default=180,
        help="Login timeout in seconds (default: 180)"
    )
    
    args = parser.parse_args()
    
    if args.list:
        list_saved_sessions()
        
    elif args.check:
        asyncio.run(check_login_status(args.check))
        
    elif args.site:
        asyncio.run(login_to_site(args.site, timeout=args.timeout))
        
    else:
        asyncio.run(login_interactive())


if __name__ == "__main__":
    main()