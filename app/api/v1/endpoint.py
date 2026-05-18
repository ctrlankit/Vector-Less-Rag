from fastapi import FastAPI,APIRouter
from app.services.pipeline import pipeline
from fastapi.responses import JSONResponse
from app.core.logger import logger



router = APIRouter()

@router.post("/query")
async def query_endpoint(query: str):
    try:
        result = await pipeline(query)
        return JSONResponse(content={"success": True, "data": result})
    except Exception as e:
        logger.error(f"Error in query endpoint: {e}")
        return JSONResponse(content={"success": False, "error": str(e)}, status_code=500)