"""Langkah 1: panggilan pertama ke Gemini.

Jalankan dari folder ai-service:
    python eksperimen/langkah1_halo.py
"""
import os
import time

from dotenv import load_dotenv
from google import genai

load_dotenv()  # membaca ai-service/.env (LLM_API_KEY, LLM_MODEL)

# Client = "telepon" ke Gemini. Kunci dibaca dari .env, tidak pernah ditulis di kode.
client = genai.Client(api_key=os.environ["LLM_API_KEY"])

mulai = time.perf_counter()
respons = client.models.generate_content(
    model=os.environ["LLM_MODEL"],
    contents="Perkenalkan dirimu dalam satu kalimat bahasa Indonesia.",
)
durasi = time.perf_counter() - mulai

print("Jawaban :", respons.text)
print(f"Waktu   : {durasi:.2f} detik")

# usage_metadata = berapa token yang dipakai. Inilah yang dihitung untuk kuota dan biaya.
u = respons.usage_metadata
print(f"Token   : masuk {u.prompt_token_count} | keluar {u.candidates_token_count} "
      f"| berpikir {u.thoughts_token_count or 0}")
