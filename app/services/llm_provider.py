from langchain_groq import ChatGroq
from dotenv import load_dotenv
import os

load_dotenv()


def get_llm():
    provider = (os.getenv("LLM_PROVIDER") or "groq").strip().lower()
    model = (os.getenv("LLM_MODEL") or "llama-3.3-70b-versatile").strip()

    print(f"LLM_PROVIDER: {provider}")
    print(f"LLM_MODEL: {model}")

    if provider == "groq":
        return ChatGroq(
            model=model,
            temperature=0
        )

    else:
        raise ValueError(f"Unsupported provider: {provider}")