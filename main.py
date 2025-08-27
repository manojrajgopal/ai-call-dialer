from fastapi import FastAPI, Form, Request
from fastapi.responses import Response
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
import openai
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

# Twilio credentials
TWILIO_SID = os.getenv("TWILIO_SID")
TWILIO_AUTH = os.getenv("TWILIO_AUTH")
TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")
client = Client(TWILIO_SID, TWILIO_AUTH)

# OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")

@app.post("/call")
def make_call(to_number: str = Form(...), message: str = Form(...)):
    """
    Make a call to the 'to_number' and speak the AI-generated message
    """

    # Step 1: Generate AI response using new API
    response = openai.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": message}]
    )
    ai_text = response.choices[0].message.content

    # Step 2: Make Twilio call
    call = client.calls.create(
        to=to_number,
        from_=TWILIO_NUMBER,
        twiml=f'<Response><Say>{ai_text}</Say></Response>'
    )

    return {"status": "call initiated", "call_sid": call.sid, "ai_text": ai_text}