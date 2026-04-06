from fastapi import FastAPI
from dotenv import load_dotenv
from app.api.routes import router

load_dotenv()

app = FastAPI(title="Skyveil Order Backend Demo")
app.include_router(router, prefix="/api")