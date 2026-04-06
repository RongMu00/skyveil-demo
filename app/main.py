from dotenv import load_dotenv
load_dotenv()

import os
print("API KEY LOADED:", os.getenv("ANTHROPIC_API_KEY", "NOT FOUND")[:20])

from fastapi import FastAPI
from app.api.routes import router



app = FastAPI(title="Skyveil Order Backend Demo")
app.include_router(router, prefix="/api")