import os
import logging
import sys
from typing import Optional

def setup_logging(level: Optional[str] = None) -> logging.Logger:
    """
    Setup application logging
    """
    # Get log level from environment or use default
    if level is None:
        level = os.getenv("LOG_LEVEL", "INFO")
    
    # Handle case where level might be a string representation of a number
    if isinstance(level, str) and level.isdigit():
        level = int(level)
    
    # Convert to logging constant if it's a string
    if isinstance(level, str):
        log_level = getattr(logging, level.upper(), logging.INFO)
    else:
        # If it's already an integer (like from logging.INFO), use it directly
        log_level = level if level in [logging.DEBUG, logging.INFO, logging.WARNING, logging.ERROR, logging.CRITICAL] else logging.INFO
    
    # Create formatter
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s:%(lineno)d - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    
    # Setup root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Clear existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Add console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Add file handler if log file specified
    log_file = os.getenv("LOG_FILE")
    if log_file:
        try:
            # Ensure log directory exists
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)
        except Exception as e:
            print(f"Failed to setup file logging: {e}")
    
    return root_logger