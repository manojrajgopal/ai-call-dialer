from fastapi import FastAPI, Form, Request
from fastapi.responses import Response
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
import openai
import os
import logging
from dotenv import load_dotenv
import urllib.parse
from datetime import datetime
import requests

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

load_dotenv()

app = FastAPI()

# Twilio credentials
TWILIO_SID = os.getenv("TWILIO_SID")
TWILIO_AUTH = os.getenv("TWILIO_AUTH")
TWILIO_NUMBER = os.getenv("TWILIO_NUMBER")
client = Client(TWILIO_SID, TWILIO_AUTH)

# OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")

# Get ngrok public URL automatically
def get_ngrok_url():
    try:
        response = requests.get("http://127.0.0.1:4040/api/tunnels")
        tunnels = response.json()["tunnels"]
        for tunnel in tunnels:
            if tunnel["proto"] == "https":
                return tunnel["public_url"]
        return os.getenv("BASE_URL", "http://your-ngrok-url.ngrok.io")
    except:
        return os.getenv("BASE_URL", "http://your-ngrok-url.ngrok.io")

# Store conversation contexts (in production, use Redis or database)
conversations = {}

def get_conversation_context(call_sid):
    """Get or create conversation context for a call"""
    if call_sid not in conversations:
        conversations[call_sid] = {
            "messages": [
                {"role": "system", "content": "You are a friendly AI assistant having a phone conversation. Keep responses concise (20-30 words max) and natural for speech."}
            ],
            "start_time": datetime.now(),
            "last_activity": datetime.now()
        }
    return conversations[call_sid]["messages"]

def update_conversation_context(call_sid, role, content):
    """Update conversation context with new message"""
    if call_sid not in conversations:
        conversations[call_sid] = {
            "messages": [
                {"role": "system", "content": "You are a friendly AI assistant having a phone conversation. Keep responses concise (20-30 words max) and natural for speech."}
            ],
            "start_time": datetime.now(),
            "last_activity": datetime.now()
        }
    
    conversations[call_sid]["messages"].append({"role": role, "content": content})
    conversations[call_sid]["last_activity"] = datetime.now()
    
    # Keep only last 6 messages to avoid context overflow
    if len(conversations[call_sid]["messages"]) > 6:
        conversations[call_sid]["messages"] = conversations[call_sid]["messages"][-6:]

@app.post("/call")
def make_call(to_number: str = Form(...), message: str = Form(...)):
    """
    Make a call to the 'to_number' and start continuous conversation
    """
    try:
        logger.info(f"📞 Initiating call to: {to_number}")
        logger.info(f"💬 Initial message: {message}")
        
        # Generate initial AI response
        initial_messages = [
            {"role": "system", "content": "You are a friendly AI assistant having a phone conversation. Keep responses concise (20-30 words max) and natural for speech."},
            {"role": "user", "content": message}
        ]
        
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=initial_messages,
            max_tokens=100
        )
        ai_text = response.choices[0].message.content
        logger.info(f"🤖 AI Response: {ai_text}")

        # Get the current ngrok URL
        base_url = get_ngrok_url()
        logger.info(f"🌐 Using base URL: {base_url}")

        # Create TwiML for continuous conversation
        encoded_text = urllib.parse.quote(ai_text)
        twiml_url = f"{base_url}/twiml?text={encoded_text}&call_sid=init_{datetime.now().timestamp()}"

        # Make Twilio call with conversation endpoint
        call = client.calls.create(
            to=to_number,
            from_=TWILIO_NUMBER,
            url=twiml_url,
            method="GET"
        )

        logger.info(f"✅ Call initiated successfully - SID: {call.sid}")
        return {"status": "call initiated", "call_sid": call.sid, "ai_text": ai_text}

    except Exception as e:
        logger.error(f"❌ Error initiating call: {str(e)}")
        return {"status": "error", "message": str(e)}

@app.get("/twiml")
def twiml(text: str, call_sid: str):
    """
    Returns TwiML for the AI response and gathers speech input
    """
    logger.info(f"🎯 Generating TwiML for call: {call_sid}")
    logger.info(f"📢 Speaking: {text}")
    
    # Get the current ngrok URL
    base_url = get_ngrok_url()
    
    vr = VoiceResponse()
    
    # Speak AI response
    vr.say(text, voice="alice", language="en-US")
    
    # Gather speech input from user with longer timeout
    gather = Gather(
        input="speech", 
        action=f"{base_url}/process_speech?call_sid={call_sid}", 
        method="POST",
        timeout=10,
        speechTimeout="auto",
        enhanced=True
    )
    vr.append(gather)
    
    # If no input, redirect to keep the call alive
    vr.redirect(f"{base_url}/twiml?text={urllib.parse.quote('I didnt hear anything. Please speak again.')}&call_sid={call_sid}")
    
    return Response(content=str(vr), media_type="application/xml")

@app.post("/process_speech")
async def process_speech(request: Request, call_sid: str):
    """
    Process user speech and generate AI response
    """
    try:
        # Get the current ngrok URL
        base_url = get_ngrok_url()
        
        form = await request.form()
        speech_result = form.get("SpeechResult", "")
        confidence = form.get("Confidence", "0")
        
        logger.info(f"🎤 User speech received - Call SID: {call_sid}")
        logger.info(f"🗣️  User said: {speech_result}")
        logger.info(f"📊 Confidence: {confidence}")
        
        vr = VoiceResponse()
        
        if speech_result and float(confidence) > 0.3:
            # Get conversation context and update with user message
            messages = get_conversation_context(call_sid)
            update_conversation_context(call_sid, "user", speech_result)
            
            # Generate AI response
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages,
                max_tokens=100,
                temperature=0.7
            )
            ai_text = response.choices[0].message.content
            update_conversation_context(call_sid, "assistant", ai_text)
            
            logger.info(f"🤖 AI responding: {ai_text}")
            
            # Speak AI response
            vr.say(ai_text, voice="alice", language="en-US")
            
            # Gather next speech input
            gather = Gather(
                input="speech", 
                action=f"{base_url}/process_speech?call_sid={call_sid}", 
                method="POST",
                timeout=10,
                speechTimeout="auto",
                enhanced=True
            )
            vr.append(gather)
            
            # Redirect if no input
            vr.redirect(f"{base_url}/twiml?text={urllib.parse.quote('Please continue speaking.')}&call_sid={call_sid}")
            
        else:
            # Low confidence or no speech
            logger.warning("⚠️  Low confidence or no speech detected")
            retry_text = "I didn't quite catch that. Could you please repeat?"
            vr.say(retry_text, voice="alice", language="en-US")
            
            gather = Gather(
                input="speech", 
                action=f"{base_url}/process_speech?call_sid={call_sid}", 
                method="POST",
                timeout=10,
                speechTimeout="auto"
            )
            vr.append(gather)
            vr.redirect(f"{base_url}/twiml?text={urllib.parse.quote(retry_text)}&call_sid={call_sid}")
        
        return Response(content=str(vr), media_type="application/xml")
        
    except Exception as e:
        logger.error(f"❌ Error processing speech: {str(e)}")
        base_url = get_ngrok_url()
        vr = VoiceResponse()
        vr.say("I'm having trouble understanding. Let's try again.", voice="alice")
        vr.redirect(f"{base_url}/twiml?text={urllib.parse.quote('Let us try again.')}&call_sid={call_sid}")
        return Response(content=str(vr), media_type="application/xml")

@app.post("/call_status")
async def call_status(request: Request):
    """
    Handle call status updates (for logging)
    """
    form = await request.form()
    call_sid = form.get("CallSid")
    status = form.get("CallStatus")
    
    logger.info(f"📞 Call Status Update - SID: {call_sid}, Status: {status}")
    
    # Clean up conversation data when call ends
    if status in ["completed", "failed", "busy", "no-answer"]:
        if call_sid in conversations:
            del conversations[call_sid]
            logger.info(f"🧹 Cleaned up conversation data for call: {call_sid}")
    
    return {"status": "ok"}

@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

if __name__ == "__main__":
    import uvicorn
    logger.info("🚀 Starting AI Call Dialer Server...")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")