import logging
import logging.handlers
import sys

from pythonjsonlogger import jsonlogger


def setup_logging(log_level: str = "INFO", log_file: str = "logs/app.log"):
    """
    Set up structured logging with JSON format and file rotation.
    """
    # Create logger
    logger = logging.getLogger()
    logger.setLevel(log_level.upper())

    # Clear any existing handlers
    logger.handlers.clear()

    # Create JSON formatter
    class CustomJsonFormatter(jsonlogger.JsonFormatter):
        def add_fields(self, log_record, record, message_dict):
            super().add_fields(log_record, record, message_dict)
            if not log_record.get('timestamp'):
                # Use UTC time in ISO format
                log_record['timestamp'] = record.created
            if log_record.get('level'):
                log_record['level'] = record.levelname
            else:
                log_record['level'] = record.levelname

    json_formatter = CustomJsonFormatter(
        '%(timestamp)s %(level)s %(name)s %(message)s'
    )

    # Console handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(json_formatter)
    logger.addHandler(console_handler)

    # File handler with rotation
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=5*1024*1024,  # 5 MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(json_formatter)
    logger.addHandler(file_handler)

    # Prevent double logging if root logger is configured elsewhere
    logger.propagate = False

    return logger
