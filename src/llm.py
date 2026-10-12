import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv() # reads OPENROUITER_API_KEY from .env

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

# send one prompt to a model via OpenRouter and return the text reply
def ask(prompt: str, model: str = DEFAULT_MODEL, temperature: float = 0.7) -> str:
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
    )
    return response.choices[0].message.content or ""

if __name__ == "__main__":
    print(ask("What does a cow say?"))
