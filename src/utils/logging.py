import logging
import sys
from typing import Optional
from datetime import datetime
import json

class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record):
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname', 
                          'filename', 'module', 'lineno', 'funcName', 'created', 
                          'msecs', 'relativeCreated', 'thread', 'threadName', 
                          'processName', 'process', 'getMessage', 'exc_info', 
                          'exc_text', 'stack_info']:
                log_entry[key] = value
        
        return json.dumps(log_entry)

class ColoredFormatter(logging.Formatter):
    """Colored formatter for console output"""
    
    COLORS = {
        'DEBUG': '\033[36m',    # Cyan
        'INFO': '\033[32m',     # Green
        'WARNING': '\033[33m',  # Yellow
        'ERROR': '\033[31m',    # Red
        'CRITICAL': '\033[35m', # Magenta
    }
    RESET = '\033[0m'
    
    def format(self, record):
        log_color = self.COLORS.get(record.levelname, self.RESET)
        record.levelname = f"{log_color}{record.levelname}{self.RESET}"
        return super().format(record)

def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    json_format: bool = False,
    console_output: bool = True
) -> logging.Logger:
    """Setup logging configuration"""
    
    # Create logger
    logger = logging.getLogger("subaru_ai")
    logger.setLevel(getattr(logging, level.upper()))
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # Console handler
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, level.upper()))
        
        if json_format:
            console_formatter = JSONFormatter()
        else:
            console_formatter = ColoredFormatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    # File handler
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(getattr(logging, level.upper()))
        
        if json_format:
            file_formatter = JSONFormatter()
        else:
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s'
            )
        
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    return logger

def get_logger(name: str = "subaru_ai") -> logging.Logger:
    """Get logger instance"""
    return logging.getLogger(name)

class TaskLogger:
    """Specialized logger for task execution"""
    
    def __init__(self, task_id: str, logger: Optional[logging.Logger] = None):
        self.task_id = task_id
        self.logger = logger or get_logger()
    
    def log_task_start(self, task_description: str):
        """Log task start"""
        self.logger.info(
            f"Task {self.task_id} started: {task_description}",
            extra={"task_id": self.task_id, "event": "task_start"}
        )
    
    def log_task_progress(self, step: str, details: Optional[dict] = None):
        """Log task progress"""
        extra = {"task_id": self.task_id, "event": "task_progress", "step": step}
        if details:
            extra.update(details)
        
        self.logger.info(
            f"Task {self.task_id} progress: {step}",
            extra=extra
        )
    
    def log_task_completion(self, success: bool, execution_time: Optional[float] = None):
        """Log task completion"""
        status = "completed" if success else "failed"
        message = f"Task {self.task_id} {status}"
        if execution_time:
            message += f" (took {execution_time:.2f}s)"
        
        self.logger.info(
            message,
            extra={
                "task_id": self.task_id,
                "event": "task_completion",
                "success": success,
                "execution_time": execution_time
            }
        )
    
    def log_task_error(self, error: Exception, context: Optional[str] = None):
        """Log task error"""
        message = f"Task {self.task_id} error"
        if context:
            message += f" in {context}"
        message += f": {str(error)}"
        
        self.logger.error(
            message,
            extra={
                "task_id": self.task_id,
                "event": "task_error",
                "error_type": type(error).__name__,
                "context": context
            },
            exc_info=True
        )
