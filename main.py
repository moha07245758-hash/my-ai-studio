import os
from fastapi import FastAPI, Form
from fastapi.responses import PlainTextResponse
from google import genai
from twilio.twiml.messaging_response import MessagingResponse

app = FastAPI()
gemini_client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


@app.post("/whatsapp")
async def whatsapp_reply(Body: str = Form("")):
    reply = gemini_client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=Body.strip() or "Say hello as Hydar.",
    )
    twiml = MessagingResponse()
    twiml.message(reply.text[:1500])
return PlainTextResponse(str(twiml), media_type="application/xml")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
