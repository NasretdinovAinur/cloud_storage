import os

from dotenv import load_dotenv

IGNORE_FILES = {"desktop.ini", ".DS_Store", "Thumbs.db"}

load_dotenv()

API_URL = os.getenv("API_URL")
API_DOWNLOAD_URL = f"{API_URL}/download"
API_UPLOAD_URL = f"{API_URL}/upload"
API_TOKEN = os.getenv("TOKEN")
CLOUD_STORAGE_DIR_NAME = os.getenv("CLOUD_STORAGE_DIR_NAME")
LOCAL_FILES_PATH = os.getenv("LOCAL_FILES_PATH")
LOG_FILE_PATH = os.getenv("LOG_FILE_PATH")
SYNC_PERIOD = int(os.getenv("SYNC_PERIOD"))

HEADERS = {"Authorization": f"OAuth {API_TOKEN}"}
PARAMS = {"path": CLOUD_STORAGE_DIR_NAME}
FILE_REVISION = os.path.abspath(os.path.join(os.path.curdir, "cur_revision.json"))

