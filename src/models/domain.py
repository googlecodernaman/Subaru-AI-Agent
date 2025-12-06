# dataclasses: Product, Task, Result
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from enum import Enum

class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class TaskType(Enum):
    NAVIGATION = "navigation"
    INTERACTION = "interaction"
    EXTRACTION = "extraction"
    VALIDATION = "validation"

@dataclass
class Product:
    """Product information extracted from web pages"""
    name: str
    price: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    availability: Optional[str] = None
    specifications: Dict[str, Any] = field(default_factory=dict)
    reviews: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "price": self.price,
            "description": self.description,
            "image_url": self.image_url,
            "availability": self.availability,
            "specifications": self.specifications,
            "reviews": self.reviews,
            "metadata": self.metadata
        }

@dataclass
class Task:
    """Task definition for web automation"""
    id: str
    type: TaskType
    description: str
    url: Optional[str] = None
    commands: List[Dict[str, Any]] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    
    def update_status(self, status: TaskStatus, error_message: Optional[str] = None):
        """Update task status and timestamp"""
        self.status = status
        self.updated_at = datetime.now()
        
        if status == TaskStatus.IN_PROGRESS and not self.started_at:
            self.started_at = datetime.now()
        elif status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            self.completed_at = datetime.now()
        
        if error_message:
            self.error_message = error_message
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "type": self.type.value,
            "description": self.description,
            "url": self.url,
            "commands": self.commands,
            "parameters": self.parameters,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "error_message": self.error_message,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries
        }

@dataclass
class Result:
    """Result of task execution"""
    task_id: str
    success: bool
    data: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None
    execution_time: Optional[float] = None
    screenshot_path: Optional[str] = None
    extracted_products: List[Product] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    
    def add_product(self, product: Product):
        """Add extracted product to results"""
        self.extracted_products.append(product)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "task_id": self.task_id,
            "success": self.success,
            "data": self.data,
            "error_message": self.error_message,
            "execution_time": self.execution_time,
            "screenshot_path": self.screenshot_path,
            "extracted_products": [product.to_dict() for product in self.extracted_products],
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat()
        }

@dataclass
class SiteConfig:
    """Site-specific configuration"""
    domain: str
    name: str
    selectors: Dict[str, str] = field(default_factory=dict)
    wait_selectors: List[str] = field(default_factory=list)
    anti_bot_measures: List[str] = field(default_factory=list)
    rate_limits: Dict[str, int] = field(default_factory=dict)
    custom_headers: Dict[str, str] = field(default_factory=dict)
    
    def get_selector(self, element_type: str) -> Optional[str]:
        """Get selector for element type"""
        return self.selectors.get(element_type)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "domain": self.domain,
            "name": self.name,
            "selectors": self.selectors,
            "wait_selectors": self.wait_selectors,
            "anti_bot_measures": self.anti_bot_measures,
            "rate_limits": self.rate_limits,
            "custom_headers": self.custom_headers
        }
