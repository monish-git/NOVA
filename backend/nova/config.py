import os
from pathlib import Path
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parents[1];load_dotenv(ROOT/".env")
LLAMA_BASE_URL=os.getenv("LLAMA_BASE_URL","http://127.0.0.1:1234").rstrip("/")
LLAMA_MODEL=os.getenv("LLAMA_MODEL","");NOVA_NAME=os.getenv("NOVA_NAME","NOVA")
DATA_DIR=ROOT/"data";DATA_DIR.mkdir(exist_ok=True);DB_PATH=DATA_DIR/"nova.sqlite3"
