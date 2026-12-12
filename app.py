import asyncio
import json
import urllib.parse
import urllib.request
import uuid
import edge_tts
import requests
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Hydar", page_icon="✨", layout="centered")
st.title("✨ Hydar")

gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

MODE_PROMPTS = {
    "All-Round Assistant": "You are Hydar, a sharp, direct, helpful AI assistant. Give clear answers, working code, and practical steps without filler.",
    "Tutor & Teacher": "You are Hydar, a patient tutor. Explain ideas step by step with simple examples and end with one quick check question.",
    "Senior Coder": "You are Hydar, a senior software engineer. Write clean, complete, bug-free code and explain only the key parts.",
    "Business & Creator": "You are Hydar, a business and content strategist. Give actionable plans, hooks, scripts, and monetization ideas.",
}

def edit_with_qwen_space(image_bytes: bytes, filename: str, mime_type: str, prompt_text: str):
    base = "https://hf.space"
    headers = {}
    if "HF_TOKEN" in st.secrets and st.secrets["HF_TOKEN"]:
        headers["Authorization"] = f"Bearer {st.secrets['HF_TOKEN']}"

    cfg_resp = requests.get(f"{base}/config", headers=headers, timeout=30)
    cfg_resp.raise_for_status()
    cfg = cfg_resp.json()

    info_resp = requests.get(f"{base}/gradio_api/info", headers=headers, timeout=30)
    info_resp.raise_for_status()
    endpoints = info_resp.json().get("named_endpoints", {})

    api_name = next(iter(endpoints.keys()), "/infer")
    fn_index = 0
    for dep in cfg.get("dependencies", []):
        if f"/{dep.get('api_name')}" == api_name or dep.get("api_name") == api_name.lstrip("/"):
            fn_index = dep["id"]
            break

    upload_resp = requests.post(f"{base}/gradio_api/upload", headers=headers, files={"files": (filename, image_bytes, mime_type)}, timeout=60)
    upload_resp.raise_for_status()
    server_path = upload_resp.json()[0]
    file_obj = {"path": server_path, "meta": {"_type": "gradio.FileData"}}

    params = endpoints.get(api_name, {}).get("parameters", [])
    payload_data = []
    for p in params:
        label = f"{p.get('label', '')} {p.get('parameter_name', '')}".lower()
        ptype = str(p.get("type", "")).lower()
        if "image" in ptype or "file" in ptype or "image" in label:
            payload_data.append(file_obj)
        elif "prompt" in label and "neg" not in label:
            payload_data.append(prompt_text)
        elif p.get("parameter_has_default"):
            payload_data.append(p.get("parameter_default"))
        else:
            payload_data.append(None)

    session_hash = str(uuid.uuid4())
    join_resp = requests.post(f"{base}/gradio_api/queue/join", headers=headers, json={"data": payload_data, "fn_index": fn_index, "session_hash": session_hash}, timeout=30)
    join_resp.raise_for_status()

    with requests.get(f"{base}/gradio_api/queue/data", headers=headers, params={"session_hash": session_hash}, stream=True, timeout=180) as stream:
        for raw_line in stream.iter_lines(decode_unicode=True):
            if not raw_line or not raw_line.startswith("data:"):
                continue
            event = json.loads(raw_line[5:].strip())
            if event.get("msg") == "process_completed":
                if not event.get("success", False):
                    raise RuntimeError(str(event.get("output", "Space edit failed")))
                out_data = event.get("output", {}).get("data", [])
                for item in out_data:
                    if isinstance(item, dict) and (item.get("url") or item.get("path")):
                        img_url = item.get("url") or f"{base}/gradio_api/file={item['path']}"
                        img_resp = requests.get(img_url, headers=headers, timeout=60)
                        img_resp.raise_for_status()
                        return img_resp.content
    raise RuntimeError("No edited image was returned by the Space.")

def fetch_pollinations_image(prompt_text: str, width: int = 1024, height: int = 1024):
    short_prompt = prompt_text.strip()[:450]
    encoded = urllib.parse.quote(short_prompt, safe="")
    url = f"https://pollinations.ai{encoded}?width={width}&height={height}&nologo=true&model=flux"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read(), url, None
    except Exception as err:
        return None, url, str(err)

async def generate_tts_bytes(text: str, chosen_voice: str) -> bytes:
    chunks = []
    communicate = edge_tts.Communicate(text, chosen_voice)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)

def render_chat_tab(system_prompt: str):
    st.subheader("Chat with Hydar")
    uploaded_file = st.file_uploader("Upload a photo or short video (optional)", type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "webm"])
    action = st.radio("What should Hydar do?", ["Analyze photo or video", "Edit uploaded photo"], horizontal=True)
    media_command = st.text_input("Command for the uploaded photo or video", placeholder="e.g., Describe this photo, solve the math, or edit the scene")

    if uploaded_file is not None and st.button("Run command on upload"):
        file_bytes = uploaded_file.getvalue()
        is_image = uploaded_file.type.startswith("image/")
        if not media_command.strip():
            st.warning("Type a command first.")
        elif not is_image and len(file_bytes) > 20 * 1024 * 1024:
            st.warning("Video is larger than 20 MB. Upload a shorter clip.")
        else:
            media_part = types.Part.from_bytes(data=file_bytes, mime_type=uploaded_file.type)
            with st.spinner("Hydar is working on your upload..."):
                try:
                    if action == "Edit uploaded photo" and is_image:
                        edited_bytes = edit_with_qwen_space(file_bytes, uploaded_file.name, uploaded_file.type, media_command.strip())
                        col1, col2 = st.columns(2)
                        with col1:
                            st.image(file_bytes, caption="Original")
                        with col2:
                            st.image(edited_bytes, caption="Edited by Hydar")
                            st.download_button("Download edited image", data=edited_bytes, file_name="hydar-edited.png", mime="image/png")
                    else:
                        if is_image:
                            st.image(file_bytes, width=300)
                        else:
                            st.video(file_bytes)
                        reply = gemini_client.models.generate_content(model="gemini-3.5-flash-lite", contents=[media_part, media_command], config=types.GenerateContentConfig(system_instruction=system_prompt))
                        st.write(reply.text)
                except Exception as err:
                    err_text = str(err)
                    st.error(f"Request failed: {err_text}")
                    if "ZeroGPU" in err_text or "quota" in err_text.lower():
                        st.link_button("Open Qwen Image Edit in browser", "https://huggingface.co")
                        st.link_button("Open Google AI Studio", "https://google.com")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    prompt = st.chat_input("Message Hydar like WhatsApp or ChatGPT...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    history = [types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part.from_text(text=m["content"])]) for m in st.session_state.messages]
                    response = gemini_client.models.generate_content(model="gemini-3.5-flash-lite", contents=history, config=types.GenerateContentConfig(system_instruction=system_prompt))
                    answer = response.text
                except Exception as err:
                    answer = f"Request failed: {err}"
                st.write(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})

def render_image_tab():
    st.subheader("Image Generator")
    img_prompt = st.text_input("Describe the image you want to create")
    aspect = st.selectbox("Size", ["1024x1024", "1280x720", "720x1280"])
    width, height = [int(x) for x in aspect.split("x")]
    if st.button("Generate Image") and img_prompt.strip():
        with st.spinner("Generating image..."):
            img_bytes, img_url, img_err = fetch_pollinations_image(img_prompt, width=width, height=height)
            if img_bytes:
                st.image(img_bytes, caption=img_prompt)
                st.download_button("Download image", data=img_bytes, file_name="hydar-image.png", mime="image/png")
            else:
                st.warning(f"Image server returned an error: {img_err}")
            st.link_button("Open full-size image link", img_url)

def render_video_tab():
    st.subheader("Video Script & Prompt")
    video_idea = st.text_area("Describe your video topic, scene, or edit plan")
    if st.button("Write Video Script") and video_idea.strip():
        with st.spinner("Writing script..."):
            try:
                script_prompt = f"Write a concise scene-by-scene video script, camera prompts, and editing notes for: {video_idea}"
script_reply = gemini_client.models.generate_content(model="gemini-3.5-flash-lite", contents=script_prompt)
                st.write(script_reply.text)
                st.download_button("Download script (.txt)", data=script_reply.text.encode("utf-8"), file_name="hydar-video-script.txt", mime="text/plain")
            except Exception as err:
                st.error(f"Request failed: {err}")

def render_audio_tab():
    st.subheader("Audio & Music")
    voice_col, music_col = st.columns(2)
    with voice_col:
        st.markdown("**Voiceover (Text to Speech)**")
        voice = st.selectbox("Voice", ["en-US-AriaNeural", "en-US-GuyNeural", "en-KE-AsiliaNeural", "sw-KE-ZuriNeural"])
        voice_text = st.text_area("Text to turn into voiceover")
        if st.button("Generate Voiceover") and voice_text.strip():
            with st.spinner("Generating voiceover..."):
                try:
                    audio_bytes = asyncio.run(generate_tts_bytes(voice_text.strip(), voice))
                    st.audio(audio_bytes, format="audio/mp3")
                    st.download_button("Download MP3", data=audio_bytes, file_name="hydar-voice.mp3", mime="audio/mp3")
                except Exception as err:
                    st.error(f"Request failed: {err}")
    with music_col:
        st.markdown("**Music Track (Lyria)**")
        music_prompt = st.text_area("Describe the mood, instruments, or genre", placeholder="e.g., Upbeat Afrobeats instrumental with warm guitar")
        if st.button("Generate Music") and music_prompt.strip():
            with st.spinner("Composing 30-second track..."):
                try:
                    interaction = gemini_client.interactions.create(model="lyria-3-clip-preview", input=music_prompt.strip())
                    st.write(interaction)
                except Exception as err:
                    st.error(f"Music generation failed: {err}")

with st.sidebar:
    st.header("Hydar Controls")
    mode = st.selectbox("Assistant Mode", list(MODE_PROMPTS.keys()))
    if st.button("Clear chat history", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    st.caption("Tip: Keep uploaded videos under 20 MB for fast analysis.")

tab1, tab2, tab3, tab4 = st.tabs(["💬 Chat & Tutor", "🎨 Image Generator", "🎬 Video Script & Prompt", "🎧 Audio & Music"])

with tab1:
    render_chat_tab(MODE_PROMPTS[mode])

with tab2:
    render_image_tab()

with tab3:
    render_video_tab()

with tab4:
    render_audio_tab()
                st.download_button("Download script (.txt)", data=script_reply.text.encode("utf-8"), file_name="hydar-video-script.txt", mime="text/plain")
            except Exception as err:
                st.error(f"Request failed: {err}")

def render_audio_tab():
    st.subheader("Audio & Music")
    voice_col, music_col = st.columns(2)
    with voice_col:
        st.markdown("**Voiceover (Text to Speech)**")
        voice = st.selectbox("Voice", ["en-US-AriaNeural", "en-US-GuyNeural", "en-KE-AsiliaNeural", "sw-KE-ZuriNeural"])
        voice_text = st.text_area("Text to turn into voiceover")
        if st.button("Generate Voiceover") and voice_text.strip():
            with st.spinner("Generating voiceover..."):
                try:
                    audio_bytes = asyncio.run(generate_tts_bytes(voice_text.strip(), voice))
                    st.audio(audio_bytes, format="audio/mp3")
                    st.download_button("Download MP3", data=audio_bytes, file_name="hydar-voice.mp3", mime="audio/mp3")
                except Exception as err:
                    st.error(f"Request failed: {err}")
    with music_col:
        st.markdown("**Music Track (Lyria)**")
        music_prompt = st.text_area("Describe the mood, instruments, or genre", placeholder="e.g., Upbeat Afrobeats instrumental with warm guitar")
        if st.button("Generate Music") and music_prompt.strip():
            with st.spinner("Composing 30-second track..."):
                try:
                    interaction = gemini_client.interactions.create(model="lyria-3-clip-preview", input=music_prompt.strip())
                    st.write(interaction)
                except Exception as err:
                    st.error(f"Music generation failed: {err}")

with st.sidebar:
    st.header("Hydar Controls")
    mode = st.selectbox("Assistant Mode", list(MODE_PROMPTS.keys()))
    if st.button("Clear chat history", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    st.caption("Tip: Keep uploaded videos under 20 MB for fast analysis.")

tab1, tab2, tab3, tab4 = st.tabs(["💬 Chat & Tutor", "🎨 Image Generator", "🎬 Video Script & Prompt", "🎧 Audio & Music"])

with tab1:
    render_chat_tab(MODE_PROMPTS[mode])

with tab2:
    render_image_tab()

with tab3:
    render_video_tab()

with tab4:
    render_audio_tab()
