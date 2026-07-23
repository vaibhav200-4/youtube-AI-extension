"""YouTube URL parsing and bounded, cached transcript retrieval."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from functools import lru_cache
from time import perf_counter
from urllib.parse import parse_qs, urlparse
from backend.config import settings
from backend.exceptions import InvalidYouTubeUrlError, TranscriptUnavailableError, UpstreamServiceError, UpstreamTimeoutError
from backend.logger import get_logger

logger = get_logger(__name__)
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
YOUTUBE_PATH_PREFIXES = {"embed", "live", "shorts"}


def get_video_id(url: str) -> str:
    """Extract a video ID from a supported YouTube URL or bare ID.

    Args:
        url: User-provided YouTube URL.

    Returns:
        The video ID, or an empty string for unsupported paths.
    """
    candidate = url.strip()
    parsed = urlparse(candidate if "://" in candidate else f"https://{candidate}")
    host = parsed.netloc.lower().split(":")[0]
    if host in {"youtu.be", "www.youtu.be"}:
        return parsed.path.strip("/").split("/")[0]
    if host in YOUTUBE_HOSTS:
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [""])[0]
        parts = parsed.path.strip("/").split("/")
        if len(parts) >= 2 and parts[0] in YOUTUBE_PATH_PREFIXES:
            return parts[1]
    return candidate if "/" not in candidate and "?" not in candidate else ""


def is_valid_youtube_url(url: str) -> bool:
    """Determine whether a URL is a supported YouTube video URL.

    Args:
        url: Candidate URL.

    Returns:
        ``True`` when the URL has a supported host and video ID.
    """
    parsed = urlparse(url if "://" in url else f"https://{url}")
    host = parsed.netloc.lower().split(":")[0]
    return host in (YOUTUBE_HOSTS | {"youtu.be", "www.youtu.be"}) and bool(get_video_id(url))


def _retrieve_transcript(video_id: str) -> str:
    """Download and normalize a transcript from YouTube.

    Args:
        video_id: YouTube video identifier.

    Returns:
        Normalized transcript text.

    Raises:
        TranscriptUnavailableError: If no usable transcript exists.
    """
    from youtube_transcript_api import YouTubeTranscriptApi
    transcript_list = YouTubeTranscriptApi().list(video_id)
    try:
        transcript = transcript_list.find_transcript(["en", "hi"])
    except Exception:
        transcript = next(iter(transcript_list), None)
    if transcript is None:
        raise TranscriptUnavailableError()
    content = " ".join(item.text for item in transcript.fetch()).strip()
    if not content:
        raise TranscriptUnavailableError("The video transcript is empty.")
    return content


@lru_cache(maxsize=settings.transcript_cache_size)
def _fetch_transcript_by_video_id(video_id: str) -> str:
    """Fetch one transcript with a configurable external-call timeout."""
    started_at = perf_counter()
    logger.info("Fetching transcript for video_id=%s", video_id)
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(_retrieve_transcript, video_id)
    try:
        transcript = future.result(timeout=settings.request_timeout_seconds)
        logger.info("Transcript fetched in %.2f sec video_id=%s", perf_counter() - started_at, video_id)
        return transcript
    except FuturesTimeoutError as exc:
        future.cancel()
        logger.warning("Transcript request timed out for video_id=%s", video_id)
        raise UpstreamTimeoutError() from exc
    except TranscriptUnavailableError:
        raise
    except Exception as exc:
        logger.exception("Transcript request failed for video_id=%s", video_id)
        raise UpstreamServiceError() from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def fetch_transcript(video_url: str) -> str:
    """Return a cached transcript using the canonical video ID as key.

    Args:
        video_url: Valid YouTube video URL.

    Returns:
        Transcript text.

    Raises:
        InvalidYouTubeUrlError: If the URL is unsupported.
        UpstreamServiceError: If YouTube cannot be reached.
        UpstreamTimeoutError: If YouTube exceeds the configured timeout.
    """
    video_id = get_video_id(video_url)
    if not video_id or not is_valid_youtube_url(video_url):
        raise InvalidYouTubeUrlError()
    return _fetch_transcript_by_video_id(video_id)
