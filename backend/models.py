"""Request and response schemas."""
from typing import Any
from pydantic import BaseModel, Field, field_validator
from backend.transcript_service import is_valid_youtube_url

class YouTubeRequest(BaseModel):
    youtube_url: str = Field(min_length=1, max_length=2048)
    @field_validator("youtube_url")
    @classmethod
    def validate_youtube_url(cls, value: str) -> str:
        value = value.strip()
        if not is_valid_youtube_url(value):
            raise ValueError("Please provide a valid YouTube video URL.")
        return value

class AskRequest(YouTubeRequest):
    question: str = Field(min_length=1, max_length=2000)
    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question cannot be empty.")
        return value

class ApiResponse(BaseModel):
    success: bool = True
    data: dict[str, Any]

class ErrorResponse(BaseModel):
    success: bool = False
    message: str
    error: str
