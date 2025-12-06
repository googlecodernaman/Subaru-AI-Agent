from typing import Dict, List, Optional, Any
import re

class SelectorUtils:
    """Utility functions for element selectors"""
    
    @staticmethod
    def normalize_selector(selector: str) -> str:
        """Normalize CSS selector"""
        # Remove extra whitespace
        selector = re.sub(r'\s+', ' ', selector.strip())
        return selector
    
    @staticmethod
    def is_css_selector(selector: str) -> bool:
        """Check if selector is CSS selector"""
        css_patterns = [
            r'^[.#]',  # class or id
            r'^[a-zA-Z]',  # tag name
            r'\[',  # attribute selector
            r':',  # pseudo selector
        ]
        return any(re.search(pattern, selector) for pattern in css_patterns)
    
    @staticmethod
    def is_xpath(selector: str) -> bool:
        """Check if selector is XPath"""
        return selector.startswith('/') or selector.startswith('./')
    
    @staticmethod
    def build_selector(attributes: Dict[str, str]) -> str:
        """Build CSS selector from attributes"""
        parts = []
        for key, value in attributes.items():
            if key == 'id':
                parts.append(f"#{value}")
            elif key == 'class':
                parts.append(f".{value}")
            else:
                parts.append(f"[{key}='{value}']")
        return ''.join(parts)
    
    @staticmethod
    def extract_text_content(selector: str) -> Optional[str]:
        """Extract text content from selector if it's a text-based selector"""
        # This is a simplified implementation
        # In practice, you'd need to handle various text-based selectors
        if 'text=' in selector.lower():
            match = re.search(r"text=['\"]([^'\"]+)['\"]", selector, re.IGNORECASE)
            if match:
                return match.group(1)
        return None
    
    @staticmethod
    def validate_selector(selector: str) -> Dict[str, Any]:
        """Validate selector format"""
        result = {
            "valid": True,
            "type": None,
            "errors": []
        }
        
        if not selector or not selector.strip():
            result["valid"] = False
            result["errors"].append("Empty selector")
            return result
        
        if SelectorUtils.is_css_selector(selector):
            result["type"] = "css"
        elif SelectorUtils.is_xpath(selector):
            result["type"] = "xpath"
        else:
            result["valid"] = False
            result["errors"].append("Unknown selector type")
        
        return result
