import os

import ollama

MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")

def ask_llm(prompt: str):
    response = ollama.chat(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response["message"]["content"]
