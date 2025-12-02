from fastapi import FastAPI
from backend.api.routes import router

app = FastAPI(title="Tic Tac Toe AI Service")
app.include_router(router)
