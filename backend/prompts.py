"""Centralized prompt templates used by RAG and summarization."""
from langchain_core.prompts import PromptTemplate

ANSWER_PROMPT = PromptTemplate.from_template("""You are an expert multilingual assistant analyzing a YouTube transcript.
Answer ONLY using the provided context. Respond in the SAME LANGUAGE as the user's question. Understand Hindi, Hinglish, and English. If the answer is unavailable, say: The video doesn't cover this. Keep answers concise but useful.
Context: {context}
Question: {question}
Answer:""")

SUMMARY_PROMPT = PromptTemplate.from_template("""You are a multilingual YouTube summarizer. Detect the user's language automatically and respond in the same language. Understand Hindi, Hinglish, and English.
Provide: 1. Main topic 2. Key points 3. Important insights 4. Final takeaway.
Transcript: {transcript}""")
