# Command classes (OpenUrl, Click, etc.)
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from dataclasses import dataclass

@dataclass
class Command(ABC):
    """Base command class"""
    command_id: str
    timestamp: Optional[str] = None
    
    @abstractmethod
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the command and return result"""
        pass

@dataclass
class OpenUrl(Command):
    """Command to open a URL"""
    url: str
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "command": "open_url",
            "url": self.url,
            "status": "executed"
        }

@dataclass
class Click(Command):
    """Command to click an element"""
    selector: str
    xpath: Optional[str] = None
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "command": "click",
            "selector": self.selector,
            "xpath": self.xpath,
            "status": "executed"
        }

@dataclass
class Type(Command):
    """Command to type text"""
    text: str
    selector: str
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "command": "type",
            "text": self.text,
            "selector": self.selector,
            "status": "executed"
        }

@dataclass
class Wait(Command):
    """Command to wait for element or time"""
    duration: Optional[int] = None
    selector: Optional[str] = None
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "command": "wait",
            "duration": self.duration,
            "selector": self.selector,
            "status": "executed"
        }
