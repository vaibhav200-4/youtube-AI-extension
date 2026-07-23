"""RAG, summarization, bounded caching, and resilient OpenRouter calls."""
from dataclasses import dataclass
from threading import Lock
from time import perf_counter, sleep
from typing import Any
from langchain.retrievers.multi_query import MultiQueryRetriever
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable, RunnableLambda, RunnableParallel, RunnablePassthrough
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI
from backend.cache import LruCache
from backend.config import settings
from backend.exceptions import UpstreamServiceError, UpstreamTimeoutError, VectorStoreError
from backend.logger import get_logger
from backend.prompts import ANSWER_PROMPT, SUMMARY_PROMPT
from backend.transcript_service import fetch_transcript, get_video_id

logger = get_logger(__name__)
model = ChatOpenAI(model=settings.openrouter_model, api_key=settings.openrouter_api_key, base_url=settings.openrouter_base_url, temperature=settings.llm_temperature, timeout=settings.request_timeout_seconds, max_retries=0)
embedding = HuggingFaceEmbeddings(model_name=settings.embedding_model_name, model_kwargs={"device": "cpu"}, encode_kwargs={"normalize_embeddings": True, "batch_size": 32})
parser = StrOutputParser()
text_splitter = RecursiveCharacterTextSplitter(chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap, separators=["\n\n", "\n", ". ", "? ", "! ", " "])
summary_chain = SUMMARY_PROMPT | model | parser
SUMMARIZE_KEYWORDS = ("summary", "summarize", "overview", "tldr", "what is this video about", "summary do", "summarize karo", "video kis bare me hai", "saransh", "samjhao", "explain karo", "video explain", "short summary", "brief batao")

@dataclass(frozen=True)
class CachedVideoIndex:
    """Reusable FAISS store and RAG chain for one video."""
    vector_store: FAISS
    answer_chain: Runnable[Any, str]

vector_store_cache: LruCache[str, CachedVideoIndex] = LruCache(settings.vector_store_cache_size)
_vector_store_build_lock = Lock()


def _is_transient_error(exc: Exception) -> bool:
    """Check whether an upstream failure can safely be retried."""
    error_text = str(exc).lower()
    return any(code in error_text for code in ("429", "500", "502", "503", "504", "rate limit", "timeout", "timed out"))


def _invoke(chain: Runnable[Any, str], payload: Any) -> str:
    """Invoke an LLM chain with bounded exponential-backoff retries.

    Args:
        chain: Configured LangChain runnable.
        payload: Input accepted by the runnable.

    Returns:
        Parsed LLM response.

    Raises:
        UpstreamServiceError: For non-transient or exhausted upstream failures.
        UpstreamTimeoutError: For exhausted timeout failures.
    """
    for attempt in range(settings.retry_attempts):
        try:
            started_at = perf_counter()
            response = chain.invoke(payload)
            logger.info("LLM responded in %.2f sec", perf_counter() - started_at)
            return response
        except Exception as exc:
            is_final_attempt = attempt == settings.retry_attempts - 1
            if is_final_attempt or not _is_transient_error(exc):
                logger.exception("OpenRouter call failed after attempt=%s", attempt + 1)
                if "timeout" in str(exc).lower():
                    raise UpstreamTimeoutError() from exc
                raise UpstreamServiceError() from exc
            delay = settings.retry_backoff_seconds * (2 ** attempt)
            logger.warning("Transient OpenRouter failure; retrying in %.1f seconds", delay)
            sleep(delay)
    raise UpstreamServiceError()


def split_transcript(transcript: str) -> list[Document]:
    """Split transcript text with the reusable configured splitter.

    Args:
        transcript: Full video transcript.

    Returns:
        Retrieval-ready document chunks.
    """
    started_at = perf_counter()
    chunks = text_splitter.create_documents([transcript])
    logger.info("Created %s chunks in %.2f sec", len(chunks), perf_counter() - started_at)
    return chunks


def _format_docs(documents: list[Document]) -> str:
    """Join retrieved documents for the answer prompt."""
    return "\n\n".join(document.page_content for document in documents)


def _create_video_index(transcript: str, video_id: str) -> CachedVideoIndex:
    """Build a vector store and reusable retrieval chain for one video."""
    chunks = split_transcript(transcript)
    for chunk in chunks:
        chunk.page_content = f"passage: {chunk.page_content}"
    started_at = perf_counter()
    vector_store = FAISS.from_documents(chunks, embedding)
    logger.info("Vector store created in %.2f sec video_id=%s", perf_counter() - started_at, video_id)
    retriever = MultiQueryRetriever.from_llm(retriever=vector_store.as_retriever(search_type="similarity", search_kwargs={"k": settings.retrieval_top_k}), llm=model)
    answer_chain = RunnableParallel({"context": retriever | RunnableLambda(_format_docs), "question": RunnablePassthrough()}) | ANSWER_PROMPT | model | parser
    return CachedVideoIndex(vector_store=vector_store, answer_chain=answer_chain)


def get_vector_store(transcript: str, video_id: str) -> FAISS:
    """Return a cached FAISS index, building it once per active video.

    Args:
        transcript: Transcript used to build a cache miss.
        video_id: Canonical YouTube video ID.

    Returns:
        Reusable FAISS vector store.

    Raises:
        VectorStoreError: If embeddings or FAISS construction fails.
    """
    cached = vector_store_cache.get(video_id)
    if cached is not None:
        logger.info("Vector store cache hit video_id=%s", video_id)
        return cached.vector_store
    with _vector_store_build_lock:
        cached = vector_store_cache.get(video_id)
        if cached is not None:
            return cached.vector_store
        try:
            logger.info("Creating vector database for video_id=%s", video_id)
            cached = _create_video_index(transcript, video_id)
            vector_store_cache.put(video_id, cached)
            return cached.vector_store
        except Exception as exc:
            logger.exception("Vector database creation failed for video_id=%s", video_id)
            raise VectorStoreError() from exc


def summarize_full_transcript(transcript: str) -> str:
    """Generate a transcript summary using the reusable summary chain."""
    return _invoke(summary_chain, {"transcript": transcript})


def summarize_youtube(video_url: str) -> str:
    """Fetch and summarize a YouTube video transcript."""
    return summarize_full_transcript(fetch_transcript(video_url))


def rag_answer(transcript: str, question: str, video_url: str) -> str:
    """Answer a question using a cached RAG chain for the target video."""
    video_id = get_video_id(video_url)
    if vector_store_cache.get(video_id) is None:
        get_vector_store(transcript, video_id)
    cached = vector_store_cache.get(video_id)
    if cached is None:
        raise VectorStoreError()
    started_at = perf_counter()
    response = _invoke(cached.answer_chain, f"query: {question}")
    logger.info("Retriever and answer pipeline completed in %.2f sec", perf_counter() - started_at)
    return response


def ask_youtube(video_url: str, question: str) -> str:
    """Fetch a transcript and route to summary intent or RAG answering."""
    transcript = fetch_transcript(video_url)
    if any(keyword in question.lower() for keyword in SUMMARIZE_KEYWORDS):
        return summarize_full_transcript(transcript)
    return rag_answer(transcript, question, video_url)
