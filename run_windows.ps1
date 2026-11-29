$ErrorActionPreference = "Stop"
if (!(Test-Path .venv)) { py -m venv .venv }
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
