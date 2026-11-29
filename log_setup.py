"""
Logging setup shared by the sMRI pipeline scripts.

Each script calls setup_logging() when it is run, so importing a script does
not create directories or log files.
"""

import logging
import os
import sys
from datetime import datetime


def setup_logging(log_dir, log_name, level, fmt, file_first=False):
    """Create log_dir and log to the console and to <log_dir>/<log_name>_<timestamp>.log.

    file_first puts the file handler before the console handler, matching the
    handler order each script used before this helper existed.
    Returns the path of the log file. If log_dir cannot be created or written,
    exits with status 1 and a message saying which setting to change.
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    log_file = os.path.join(log_dir, f'{log_name}_{timestamp}.log')
    try:
        os.makedirs(log_dir, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
    except OSError as e:
        msg = f"ERROR: cannot write log files to LOG_DIR = {log_dir!r}: {e}\n"
        if str(log_dir).startswith('/path/to/'):
            msg += "LOG_DIR still uses the placeholder path from config.py.\n"
        msg += ("Set OUTPUT_DIR in config.py (LOG_DIR defaults to OUTPUT_DIR/logs), "
                "or set LOG_DIR, to a directory you can write to.")
        sys.exit(msg)
    stream_handler = logging.StreamHandler()
    handlers = [file_handler, stream_handler] if file_first else [stream_handler, file_handler]
    logging.basicConfig(level=level, format=fmt, handlers=handlers)
    return log_file
