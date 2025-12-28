from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
import openai
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

# Load .env
dotenv_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(dotenv_path)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if OPENAI_API_KEY:
    openai.api_key = OPENAI_API_KEY
    print("OPENAI_API_KEY loaded:", openai.api_key[:5], "...")
else:
    print("No OpenAI key found, using MOCK responses for development")

# FastAPI app
app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # allow all domains for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request model
class AIRequest(BaseModel):
    task: str
    language: str
    content: str
    user_email: str = None  # Optional email for user tracking
    plan: str = "free"      # "free" or "pro"

# User request tracking
user_requests = {}
PLAN_LIMITS = {
    "free": 5,
    "pro": 50  # Pro users get 50 requests/day
}

@app.post("/ask")
def ask_ai(req: AIRequest, request: Request):
    # Use email or IP for tracking
    user_id = req.user_email if req.user_email else request.client.host
    plan = req.plan.lower()
    if plan not in PLAN_LIMITS:
        plan = "free"

    limit = PLAN_LIMITS[plan]
    count = user_requests.get(user_id, 0)
    if count >= limit:
        raise HTTPException(status_code=429, detail=f"Daily limit reached for {plan} plan")

    # Use real OpenAI if API key exists
    if OPENAI_API_KEY:
        prompt = f"""
        You are an academic assistant for students worldwide.
        Task: {req.task}
        Content: {req.content}
        Rules:
        - Respond in {req.language}
        - Explain clearly
        - Use bullet points if helpful
        """
        try:
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7
            )
            reply = response.choices[0].message.content
        except Exception as e:
            print("OpenAI error:", e)
            reply = f"[MOCK] Could not reach OpenAI: returning mock answer for task: {req.task}"
    else:
        # MOCK response
        reply = f"[MOCK] This is a mock answer for task: {req.task}, content: {req.content} in {req.language}"

    # Increment request count
    user_requests[user_id] = count + 1

    return {
        "reply": reply,
        "remaining_requests": limit - user_requests[user_id],
        "plan": plan
    }
