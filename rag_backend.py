from youtube_transcript_api import YouTubeTranscriptApi
from langchain_openai import ChatOpenAI
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_core.runnables import (
    RunnableParallel,
    RunnablePassthrough,
    RunnableLambda
)
from langchain.retrievers.multi_query import MultiQueryRetriever

from functools import lru_cache
from dotenv import load_dotenv

import os

# =====================================================
# Load ENV
# =====================================================
load_dotenv()

# =====================================================
# Global Cache
# =====================================================
vector_store_cache = {}

# =====================================================
# Load LLM ONCE
# =====================================================

model = ChatOpenAI(
    model="baidu/cobuddy:free",
    openai_api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
    temperature=0
)
# =====================================================
# Load Embeddings ONCE
# =====================================================
# embedding2 = HuggingFaceEmbeddings(
#     model_name="sentence-transformers/all-MiniLM-L6-v2",
#     model_kwargs={
#         "device": "cpu"   # change to cuda if GPU available
#     },
#     encode_kwargs={
#         "batch_size": 64
#     }
# )
embedding = HuggingFaceEmbeddings(
    model_name="intfloat/multilingual-e5-large",
    model_kwargs={
        "device": "cpu"
    },
    encode_kwargs={
        "normalize_embeddings": True,
        "batch_size": 32
    }
)
parser = StrOutputParser()

# =====================================================
# Prompt
# =====================================================
prompt = PromptTemplate(
    template="""
    You are an expert multilingual assistant analyzing a YouTube transcript.

    Instructions:
    - Answer ONLY using the provided context
    - Respond in the SAME LANGUAGE as the user's question
    - Understand Hindi, Hinglish, and English
    - If answer is unavailable, say:
    "The video doesn't cover this."
    - Keep answers concise but useful

    Context:
    {context}

    Question:
    {question}

    Answer:
    """, input_variables=["context", "question"]
)

# =====================================================
# Summary Prompt
# =====================================================
summary_prompt = PromptTemplate(
    template="""
    You are a multilingual YouTube summarizer.

    Instructions:
    - Detect the user's language automatically
    - Respond in the same language
    - Understand Hindi, Hinglish, and English

    Provide:
    1. Main topic
    2. Key points
    3. Important insights
    4. Final takeaway

    Transcript:
    {transcript}
    """,
        input_variables=["transcript"]
)

# =====================================================
# Intent Router Keywords
# =====================================================
SUMMARIZE_KEYWORDS = [
    "summary",
    "summarize",
    "overview",
    "tldr",
    "what is this video about",

    # Hindi
    "summary do",
    "summarize karo",
    "video kis bare me hai",
    "saransh",
    "samjhao",
    "explain karo",

    # Hinglish
    "video explain",
    "short summary",
    "brief batao"
]

# =====================================================
# Video ID Extractor
# =====================================================
def get_video_id(url: str) -> str:

    if "watch?v=" in url:
        return url.split("watch?v=")[-1].split("&")[0]

    elif "youtu.be/" in url:
        return url.split("youtu.be/")[-1].split("?")[0]

    return url


# =====================================================
# Transcript Cache@lru_cache(maxsize=50)
@lru_cache(maxsize=50)
def fetch_transcript(video_url: str) -> str:

    video_id = get_video_id(video_url)

    ytt_api = YouTubeTranscriptApi()

    transcript_list = ytt_api.list(video_id)

    transcript = None

    # 1. Try English
    try:
        transcript = transcript_list.find_transcript(['en'])
    except:
        pass

    # 2. Try Hindi
    if transcript is None:
        try:
            transcript = transcript_list.find_transcript(['hi'])
        except:
            pass

    # 3. Use any available transcript
    if transcript is None:
        for t in transcript_list:
            transcript = t
            break

    if transcript is None:
        return "Transcript not available."

    fetched = transcript.fetch()

    transcript_text = " ".join(
        [entry.text for entry in fetched]
    )

    return transcript_text
# =====================================================
# =====================================================
# Better Chunking
# =====================================================
def split_transcript(transcript: str):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
        separators=[
            "\n\n",
            "\n",
            ". ",
            "? ",
            "! ",
            " "
        ]
    )

    return splitter.create_documents([transcript])


# =====================================================
# Vector Store Cache
# =====================================================
def get_vector_store(transcript: str, video_id: str):

    if video_id not in vector_store_cache:
        
        chunks = split_transcript(transcript)

        for chunk in chunks:
            chunk.page_content = (
                "passage: " + chunk.page_content
            )

        vector_store_cache[video_id] = FAISS.from_documents(
            chunks,
            embedding
        )

    return vector_store_cache[video_id]


# =====================================================
# Format Retrieved Docs
# =====================================================
def format_docs(retrieved_docs):

    return "\n\n".join(
        doc.page_content
        for doc in retrieved_docs
    )


# =====================================================
# Summarization Function
# =====================================================
def summarize_full_transcript(transcript: str):

    chain = (
        summary_prompt
        | model
        | parser
    )

    return chain.invoke({
        "transcript": transcript
    })


# =====================================================
# RAG Function
# =====================================================
def rag_answer(
    transcript: str,
    question: str,
    video_url: str
):

    video_id = get_video_id(video_url)

    # Cached Vector Store
    vector_store = get_vector_store(
        transcript,
        video_id
    )

    # Multi Query Retriever
    retriever = MultiQueryRetriever.from_llm(
        retriever=vector_store.as_retriever(
            search_type="similarity",
            search_kwargs={"k": 4}
        ),
        llm=model
    )

    # Parallel RAG Chain
    parallel_chain = RunnableParallel({
        "context": retriever | RunnableLambda(format_docs),
        "question": RunnablePassthrough()
    })

    chain = (
        parallel_chain
        | prompt
        | model
        | parser
    )

    return chain.invoke(f"query: {question}")


# =====================================================
# Main Function
# =====================================================
def ask_youtube(
    video_url: str,
    question: str
):

    # Step 1: Fetch Transcript
    transcript = fetch_transcript(video_url)

    # Step 2: Intent Routing
    if any(
        kw in question.lower()
        for kw in SUMMARIZE_KEYWORDS
    ):

        return summarize_full_transcript(
            transcript
        )

    # Step 3: RAG Answer
    return rag_answer(
        transcript,
        question,
        video_url
    )


# =====================================================
# Example Usage
# =====================================================
if __name__ == "__main__":

    video_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    question = "Summarize this video"

    answer = ask_youtube(
        video_url,
        question
    )

    print("\nANSWER:\n")
    print(answer)