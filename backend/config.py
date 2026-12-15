import os

DATABASE_PATH = os.environ.get("DATABASE_PATH", "sistema.db")
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
APP_VERSION = os.environ.get("APP_VERSION", "dev")
