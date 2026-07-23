"""Safe domain errors for the API layer."""
class ApplicationError(Exception):
    status_code = 500
    message = "The request could not be completed."
    error = "internal_error"
    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message

class InvalidYouTubeUrlError(ApplicationError):
    status_code, message, error = 422, "Please provide a valid YouTube video URL.", "invalid_youtube_url"
class TranscriptUnavailableError(ApplicationError):
    status_code, message, error = 422, "A transcript is not available for this video.", "transcript_unavailable"
class UpstreamServiceError(ApplicationError):
    status_code, message, error = 502, "An upstream service is unavailable. Please try again.", "upstream_service_error"
class UpstreamTimeoutError(ApplicationError):
    status_code, message, error = 504, "The upstream service took too long to respond. Please try again.", "upstream_timeout"
class VectorStoreError(ApplicationError):
    status_code, message, error = 500, "Unable to prepare the video for questions.", "vector_store_error"
