import PyPDF2
import os
import json
from gtts import gTTS

os.environ["TRANSFORMERS_NO_TF"] = "1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

from flask import Flask, render_template, request, jsonify, redirect, url_for
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
from deep_translator import GoogleTranslator
from langdetect import detect

app = Flask(__name__)

# ============================================================
# MODEL
# ============================================================

embed_model = SentenceTransformer('all-MiniLM-L6-v2')

# ============================================================
# DATA
# ============================================================

with open("govt_knowledge.json", encoding="utf-8") as f:
    knowledge = json.load(f)

docs = []

for item in knowledge:
    text = item["title"] + " " + item["text"]

    if "steps" in item:
        text += " " + " ".join(item["steps"])

    if "documents" in item:
        text += " " + " ".join(item["documents"])

    if "eligibility" in item:
        text += " " + item["eligibility"]

    docs.append(text)

# ============================================================
# FAISS
# ============================================================

embeddings = embed_model.encode(docs)

dimension = embeddings.shape[1]
index = faiss.IndexFlatL2(dimension)
index.add(np.array(embeddings))

# ============================================================
# MEMORY
# ============================================================

last_topic = ""

# ============================================================
# PDF MEMORY (🔥 NEW)
# ============================================================

pdf_full_text = ""

# ============================================================
# LANGUAGE
# ============================================================

def detect_lang(text):
    try:
        lang = detect(text)
        if lang not in ["en", "hi", "mr"]:
            return "en"
        return lang
    except:
        return "en"

# ============================================================
# NORMALIZE
# ============================================================

def normalize_query(text):

    text = text.lower()

    fixes = {
        "adhar": "aadhaar",
        "aadhar": "aadhaar",
        "pan card": "pan"
    }

    for k, v in fixes.items():
        text = text.replace(k, v)

    return text

# ============================================================
# SEARCH
# ============================================================

def search_docs(query):

    q_emb = embed_model.encode([query])
    distances, indices = index.search(np.array(q_emb), k=3)

    return indices[0], distances[0]

# ============================================================
# INTENT
# ============================================================

def detect_intent(q):

    q = q.lower()

    if any(x in q for x in ["how", "apply", "steps", "kaise"]):
        return "steps"

    if any(x in q for x in ["document", "papers"]):
        return "documents"

    if any(x in q for x in ["eligibility", "who"]):
        return "eligibility"

    return "general"

# ============================================================
# 🔥 SMART PDF HANDLER
# ============================================================

def handle_pdf_query(query):

    global pdf_full_text

    if not pdf_full_text.strip():
        return None

    q = query.lower()

    if "about" in q or "summary" in q:
        return "Summary of uploaded document:\n\n" + pdf_full_text[:800] + "..."

    if "which act" in q or "act" in q:
        return "This document appears to be related to a government act or legal regulation."

    if "explain" in q:
        return "Explanation:\n\n" + pdf_full_text[:500] + "..."

    return "Relevant content:\n\n" + pdf_full_text[:500] + "..."

# ============================================================
# CHAT
# ============================================================

@app.route("/chat", methods=["POST"])
def chat():

    global last_topic

    user_msg = request.json["message"]

    lang = detect_lang(user_msg)

    translated = user_msg

    if lang != "en":
        try:
            translated = GoogleTranslator(source=lang, target='en').translate(user_msg)
        except:
            pass

    translated = normalize_query(translated)

    intent = detect_intent(translated)

    # 🔥 PDF FIRST (IMPORTANT)
    pdf_answer = handle_pdf_query(translated)

    if pdf_answer:
        final_reply = pdf_answer

        if lang != "en":
            try:
                final_reply = GoogleTranslator(source='en', target=lang).translate(pdf_answer)
            except:
                pass

        return jsonify({
            "reply": final_reply,
            "audio": None
        })

    # 🔥 MEMORY
    if len(translated.split()) <= 2 and last_topic:
        translated = last_topic + " " + translated

    indices, distances = search_docs(translated)

    best_index = int(indices[0])
    data = knowledge[best_index]

    last_topic = data["title"]

    # RESPONSE
    reply = f"Here is information about {data['title']}:\n\n"
    reply += f"{data['text']}\n\n"

    if intent == "steps" and "steps" in data:
        reply += "Application Steps:\n"
        for i, s in enumerate(data["steps"], 1):
            reply += f"{i}. {s}\n"

    elif intent == "documents" and "documents" in data:
        reply += "Required Documents:\n"
        for d in data["documents"]:
            reply += f"- {d}\n"

    elif intent == "eligibility" and "eligibility" in data:
        reply += f"Eligibility:\n{data['eligibility']}\n"

    reply += f"\nSource:\n{data['source']}"

    final_reply = reply

    if lang != "en":
        try:
            final_reply = GoogleTranslator(source='en', target=lang).translate(reply)
        except:
            pass

    # VOICE
    tts = gTTS(text=final_reply, lang=lang)
    audio_path = "static/output.mp3"
    tts.save(audio_path)

    return jsonify({
        "reply": final_reply,
        "audio": audio_path
    })

# ============================================================
# PDF UPLOAD
# ============================================================

@app.route("/upload", methods=["POST"])
def upload():

    global pdf_full_text

    file = request.files.get("file")

    if not file:
        return "No file uploaded"

    os.makedirs("uploads", exist_ok=True)

    file_path = os.path.join("uploads", file.filename)
    file.save(file_path)

    pdf_full_text = ""

    with open(file_path, "rb") as f:
        reader = PyPDF2.PdfReader(f)

        for page in reader.pages:
            if page.extract_text():
                pdf_full_text += page.extract_text() + " "

    return redirect(url_for("home"))


@app.route("/")
def home():
    return render_template("index.html")



if __name__ == "__main__":
    app.run(debug=True)