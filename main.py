from fastapi import FastAPI
from pydantic import BaseModel

from rag_backend import ask_youtube

app = FastAPI()


class RequestData(BaseModel):
    video_url: str
    question: str


@app.post("/ask")
def ask_question(data: RequestData):

    result = ask_youtube(
        data.video_url,
        data.question
    )

    return {
        "answer": result
    }