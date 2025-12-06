import asyncio
import time
from typing import Callable, Any, Optional, Type, Union, List
from functools import wraps
import random

class RetryError(Exception):
    """Custom exception for retry failures"""
    pass

class RetryConfig:
    """Configuration for retry behavior"""
    
    def __init__(
        self,
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True,
        backoff_multiplier: float = 1.0
    ):
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
        self.backoff_multiplier = backoff_multiplier

def retry(
    config: Optional[RetryConfig] = None,
    exceptions: Union[Type[Exception], List[Type[Exception]]] = Exception,
    on_failure: Optional[Callable] = None
):
    """Decorator for retrying function calls with exponential backoff"""
    
    if config is None:
        config = RetryConfig()
    
    if not isinstance(exceptions, (list, tuple)):
        exceptions = [exceptions]
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            last_exception = None
            
            for attempt in range(config.max_attempts):
                try:
                    return await func(*args, **kwargs)
                except tuple(exceptions) as e:
                    last_exception = e
                    
                    if attempt == config.max_attempts - 1:
                        # Last attempt failed
                        if on_failure:
                            await on_failure(e, attempt + 1)
                        raise RetryError(f"Function {func.__name__} failed after {config.max_attempts} attempts") from e
                    
                    # Calculate delay with exponential backoff
                    delay = min(
                        config.base_delay * (config.exponential_base ** attempt) * config.backoff_multiplier,
                        config.max_delay
                    )
                    
                    # Add jitter to prevent thundering herd
                    if config.jitter:
                        delay *= (0.5 + random.random() * 0.5)
                    
                    await asyncio.sleep(delay)
            
            raise RetryError(f"Function {func.__name__} failed after {config.max_attempts} attempts") from last_exception
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> Any:
            last_exception = None
            
            for attempt in range(config.max_attempts):
                try:
                    return func(*args, **kwargs)
                except tuple(exceptions) as e:
                    last_exception = e
                    
                    if attempt == config.max_attempts - 1:
                        # Last attempt failed
                        if on_failure:
                            on_failure(e, attempt + 1)
                        raise RetryError(f"Function {func.__name__} failed after {config.max_attempts} attempts") from e
                    
                    # Calculate delay with exponential backoff
                    delay = min(
                        config.base_delay * (config.exponential_base ** attempt) * config.backoff_multiplier,
                        config.max_delay
                    )
                    
                    # Add jitter to prevent thundering herd
                    if config.jitter:
                        delay *= (0.5 + random.random() * 0.5)
                    
                    time.sleep(delay)
            
            raise RetryError(f"Function {func.__name__} failed after {config.max_attempts} attempts") from last_exception
        
        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

class RetryManager:
    """Manager for retry operations with different strategies"""
    
    @staticmethod
    def exponential_backoff(
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0
    ) -> RetryConfig:
        """Create exponential backoff retry config"""
        return RetryConfig(
            max_attempts=max_attempts,
            base_delay=base_delay,
            max_delay=max_delay,
            exponential_base=exponential_base,
            jitter=True
        )
    
    @staticmethod
    def linear_backoff(
        max_attempts: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0
    ) -> RetryConfig:
        """Create linear backoff retry config"""
        return RetryConfig(
            max_attempts=max_attempts,
            base_delay=base_delay,
            max_delay=max_delay,
            exponential_base=1.0,
            jitter=True
        )
    
    @staticmethod
    def fixed_delay(
        max_attempts: int = 3,
        delay: float = 1.0
    ) -> RetryConfig:
        """Create fixed delay retry config"""
        return RetryConfig(
            max_attempts=max_attempts,
            base_delay=delay,
            max_delay=delay,
            exponential_base=1.0,
            jitter=False
        )

async def retry_async(
    func: Callable,
    *args,
    config: Optional[RetryConfig] = None,
    exceptions: Union[Type[Exception], List[Type[Exception]]] = Exception,
    **kwargs
) -> Any:
    """Retry async function with specified configuration"""
    
    if config is None:
        config = RetryConfig()
    
    if not isinstance(exceptions, (list, tuple)):
        exceptions = [exceptions]
    
    last_exception = None
    
    for attempt in range(config.max_attempts):
        try:
            return await func(*args, **kwargs)
        except tuple(exceptions) as e:
            last_exception = e
            
            if attempt == config.max_attempts - 1:
                raise RetryError(f"Function {func.__name__} failed after {config.max_attempts} attempts") from e
            
            # Calculate delay
            delay = min(
                config.base_delay * (config.exponential_base ** attempt) * config.backoff_multiplier,
                config.max_delay
            )
            
            if config.jitter:
                delay *= (0.5 + random.random() * 0.5)
            
            await asyncio.sleep(delay)
    
    raise RetryError(f"Function {func.__name__} failed after {config.max_attempts} attempts") from last_exception
