# YouTube AI Extension

FastAPI backend for a Chrome extension that summarizes YouTube videos and answers questions from their transcripts.

## Installation

Requires Python 3.10+. Create and activate a virtual environment, then install dependencies:

```bash
pip install -r requirements.txt
```

Create `.env` in the project root. Never commit it:

```env
OPENROUTER_API_KEY=your_api_key
OPENROUTER_MODEL=google/gemma-4-26b-a4b-it:free
ALLOWED_ORIGINS=*
LOG_LEVEL=INFO
REQUEST_TIMEOUT_SECONDS=60
```

`ALLOWED_ORIGINS` accepts a comma-separated list. Use explicit trusted origins outside local Chrome-extension development.

## Local development

```bash
uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
python -m unittest discover -s tests
```

The backend exposes `GET /`, `GET /health`, `POST /summarize`, and `POST /ask`. API responses use a `success` flag and `data` object; failures return safe `message` and `error` fields. Request IDs are returned in `X-Request-ID`.

Load the `extension` folder through `chrome://extensions` with Developer mode enabled. The extension currently targets `http://127.0.0.1:8000`.

## Docker

```bash
docker build -t youtube-ai-backend .
docker run --rm -p 8000:8000 --env-file .env youtube-ai-backend
```

## AWS App Runner

1. Build and push this image to Amazon ECR.
2. Create an App Runner service from that image.
3. Set `OPENROUTER_API_KEY` as a secret environment variable, and configure the optional settings as environment variables.
4. App Runner supplies `PORT`; the Docker command respects it automatically.
5. Use `/health` as the health-check endpoint.

Do not log or commit API keys.
