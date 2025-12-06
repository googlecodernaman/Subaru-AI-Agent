"""
Site credentials and login configuration
"""
import json
import os
from typing import Dict, Optional

# Default credentials template
DEFAULT_CREDENTIALS = {
    "amazon.com": {
        "username": "",
        "password": "",
        "login_url": "https://www.amazon.com/ap/signin",
        "username_selector": "#ap_email",
        "password_selector": "#ap_password", 
        "submit_selector": "#signInSubmit",
        "continue_selector": "#continue"
    },
    "flipkart.com": {
        "username": "",
        "password": "",
        "login_url": "https://www.flipkart.com/account/login",
        "username_selector": "input[class*='_2IX_2-']",
        "password_selector": "input[type='password']",
        "submit_selector": "button[type='submit']",
        "login_trigger": "a[title='Login']"
    },
    "thesouledstore.com": {
        "username": "",
        "password": "",
        "login_url": "https://www.thesouledstore.com/customer/account/login/",
        "username_selector": "#email",
        "password_selector": "#pass",
        "submit_selector": "button[type='submit']",
        "login_trigger": "a[href*='login']"
    },
    "bewakoof.com": {
        "username": "",
        "password": "",
        "login_url": "https://www.bewakoof.com/login",
        "username_selector": "input[name='username']",
        "password_selector": "input[name='password']", 
        "submit_selector": "button[type='submit']",
        "login_trigger": ".login-link"
    },
    "blinkit.com": {
        "username": "",
        "password": "",
        "login_url": "https://blinkit.com/auth",
        "username_selector": "input[type='tel']",
        "password_selector": "input[type='password']",
        "submit_selector": "button[type='submit']",
        "login_trigger": "button:has-text('Login')"
    }
}

CREDENTIALS_FILE = "site_credentials.json"

def _load_credentials() -> Dict:
    """Load credentials from file"""
    if os.path.exists(CREDENTIALS_FILE):
        try:
            with open(CREDENTIALS_FILE, 'r') as f:
                saved_creds = json.load(f)
                # Merge with defaults to ensure all fields exist
                result = DEFAULT_CREDENTIALS.copy()
                for domain, creds in saved_creds.items():
                    if domain in result:
                        result[domain].update(creds)
                    else:
                        result[domain] = creds
                return result
        except Exception as e:
            print(f"Error loading credentials: {e}")
    
    return DEFAULT_CREDENTIALS.copy()

def _save_credentials(credentials: Dict):
    """Save credentials to file"""
    try:
        with open(CREDENTIALS_FILE, 'w') as f:
            json.dump(credentials, f, indent=2)
    except Exception as e:
        print(f"Error saving credentials: {e}")

def get_credentials(domain: str) -> dict:
    """Get login credentials for a domain"""
    credentials = _load_credentials()
    domain_lower = domain.lower().strip()
    
    # Direct match first
    if domain_lower in credentials:
        return credentials[domain_lower]
    
    # Handle amazon.in/amazon.com variants
    if 'amazon' in domain_lower:
        # Try amazon.in first (for Indian site), then amazon.com
        if 'amazon.in' in credentials:
            return credentials['amazon.in']
        if 'amazon.com' in credentials:
            return credentials['amazon.com']
    
    # Partial matches - check if domain base matches
    domain_base = domain_lower.split('.')[0]  # e.g., 'amazon' from 'amazon.in'
    for key in credentials.keys():
        key_base = key.split('.')[0]
        if key_base == domain_base:
            return credentials[key]
        if key in domain_lower or domain_lower in key:
            return credentials[key]
    
    return {}

def update_credentials(domain: str, username: str, password: str) -> bool:
    """Update credentials for a domain"""
    credentials = _load_credentials()
    domain_lower = domain.lower()
    
    # Find matching domain
    target_domain = None
    if domain_lower in credentials:
        target_domain = domain_lower
    else:
        for key in credentials.keys():
            if key in domain_lower or domain_lower in key:
                target_domain = key
                break
    
    if target_domain:
        credentials[target_domain]["username"] = username
        credentials[target_domain]["password"] = password
        _save_credentials(credentials)
        return True
    
    return False
