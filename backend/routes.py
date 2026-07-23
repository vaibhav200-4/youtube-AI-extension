"""HTTP routes for the Chrome extension."""
from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from backend.logger import get_logger
from backend.models import ApiResponse, AskRequest, YouTubeRequest
from backend.rag_service import ask_youtube, summarize_youtube
logger = get_logger(__name__)
router = APIRouter()

@router.post("/summarize", response_model=ApiResponse)
async def summarize_video(data: YouTubeRequest) -> ApiResponse:
    summary = await run_in_threadpool(summarize_youtube, data.youtube_url)
    logger.info("Summary request completed")
    return ApiResponse(data={"summary": summary})

@router.post("/ask", response_model=ApiResponse)
async def ask_question(data: AskRequest) -> ApiResponse:
    answer = await run_in_threadpool(ask_youtube, data.youtube_url, data.question)
    logger.info("Question request completed")
    return ApiResponse(data={"answer": answer})
