from fastapi import FastAPI
from dotenv import load_dotenv
from app.api.v1.endpoint import router

load_dotenv()

app = FastAPI()
app.include_router(router)


@app.get("/")
def read_root():
    return {"Hello": "World"}
