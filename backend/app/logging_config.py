import logging
import sys
from datetime import datetime
import os

#Create logs directory if it doesn't exist
if not os.path.exists("logs"):
    os.makedirs("logs")

#Configure logging format
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

#Create logger
logger = logging.getLogger("taskhub")
logger.setLevel(logging.INFO)

#Console handler (for development)
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
console_handler.setFormatter(console_formatter)

#File handler (for production)
log_filename = f"logs/taskhub_{datetime.now().strftime('%Y%m%d')}.log"
file_handler = logging.FileHandler(log_filename)
file_handler.setLevel(logging.INFO)
file_formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
file_handler.setFormatter(file_formatter)

#Add handlers to logger
logger.addHandler(console_handler)
logger.addHandler(file_handler)

#Prevent duplicate logs
logger.propagate = False


def get_logger(name: str = "taskhub"):
    return logging.getLogger(name)
