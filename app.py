import asyncio
import urllib.parse
import urllib.request
import edge_tts
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Hydar", page_icon="✨", layout="centered")
st.title("✨ Hydar")

gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])


def fetch_pollinations_image(prompt_text: str, width: int = 1024, height: int = 1024):
    short_prompt = prompt_text.strip()[:450]
    encoded = urllib.parse.quote(short_prompt, safe="")
    host = "image.pollinations.ai"
    url = (
        f"https://{host}/prompt/{encoded}"
        f"?width={width}&height={height}&nologo=true&model=flux"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read(), url, None
    except Exception as err:
        return None, url, str(err)


with st.sidebar:
    st.header("Hydar Controls")
    if st.button("Clear chat history", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    st.caption("Tip: Keep uploaded videos under 20 MB for fast analysis.")

tab1, tab2, tab3, tab4 = st.tabs([
    "💬 Chat & Tutor",
    "🎨 Image Generator",
    "🎬 Video Script & Prompt",
    "🎧 Audio & Music",
])

with tab1:
    st.subheader("Chat with Hydar")

    uploaded_file = st.file_uploader(
        "Upload a photo or short video (optional)",
        type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "webm"],
    )
    action = st.radio(
        "What should Hydar do?",
        ["Analyze photo or video", "Edit uploaded photo"],
        horizontal=True,
    )
    media_command = st.text_input(
        "Command for the uploaded photo or video",
        placeholder="e.g., Place an HP Elite x2 on the table in front of him",
    )

    if uploaded_file is not None and st.button("Run command on upload"):
        file_bytes = uploaded_file.getvalue()
        is_image = uploaded_file.type.startswith("image/")

        if not media_command.strip():
            st.warning("Type a command first.")
        elif not is_image and len(file_bytes) > 20 * 1024 * 1024:
            st.warning("Video is larger than 20 MB. Upload a shorter clip.")
        else:
            media_part = types.Part.from_bytes(
                data=file_bytes,
                mime_type=uploaded_file.type,
            )
            with st.spinner("Hydar is working on your upload..."):
                try:
                    if action == "Edit uploaded photo" and is_image:
                        prompt_reply = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[
                                media_part,
                                (
                                    "Write one concise image-generation prompt (under 55 words) "
                                    "describing the person, outfit, lighting, and background in "
                                    f"this photo with this edit applied: {media_command}. "
                                    "Return only the prompt."
                                ),
                            ],
                        )
                        final_prompt = prompt_reply.text.strip()
                        edited_bytes, edited_url, fetch_err = fetch_pollinations_image(
                            final_prompt, width=1024, height=1024
                        )
                        col1, col2 = st.columns(2)
                        with col1:
                            st.image(file_bytes, caption="Original")
                        with col2:
                            if edited_bytes:
                                st.image(edited_bytes, caption="Recreated by Hydar (Free)")
                                st.download_button(
                                    "Download image",
                                    data=edited_bytes,
                                    file_name="hydar-edited.png",
                                    mime="image/png",
                                )
                            else:
                                st.warning(f"Image server returned an error: {fetch_err}")
                        st.caption(f"Prompt used: {final_prompt}")
                        st.link_button("Open full-size image link", edited_url)
                    else:
                        if is_image:
                            st.image(file_bytes, width=300)
                        else:
                            st.video(file_bytes)
                        reply = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=[media_part, media_command],
                        )
                        st.write(reply.text)
                except Exception as err:
                    st.error(f"Request failed: {err}")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    prompt = st.chat_input("Ask anything, brainstorm, or write code...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    history = [
                        types.Content(
                            role="model" if m["role"] == "assistant" else "user",
                            parts=[types.Part.from_text(text=m["content"])],
                        )
                        for m in st.session_state.messages
                    ]
                    response = gemini_client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=history,
                    )
                    answer = response.text
                except Exception as err:
                    answer = f"Request failed: {err}"
                st.write(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})

with tab2:
    st.subheader("Image Generator")
    img_prompt = st.text_input("Describe the image you want to create")
    aspect = st.selectbox("Size", ["1024x1024", "1280x720", "720x1280"])
    width, height = [int(x) for x in aspect.split("x")]
    if st.button("Generate Image") and img_prompt.strip():
        with st.spinner("Generating image..."):
            img_bytes, img_url, img_err = fetch_pollinations_image(
                img_prompt, width=width, height=height
            )
            if img_bytes:
                st.image(img_bytes, caption=img_prompt)
                st.download_button(
                    "Download image",
                    data=img_bytes,
                    file_name="hydar-image.png",
                    mime="image/png",
                )
            else:
                st.warning(f"Image server returned an error: {img_err}")
            st.link_button("Open full-size image link", img_url)

with tab3:
    st.subheader("Video Script & Prompt")
    video_idea = st.text_area("Describe your video topic, scene, or edit plan")
    if st.button("Write Video Script") and video_idea.strip():
        with st.spinner("Writing script..."):
            try:
                script_reply = gemini_client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=(
                        "Write a concise scene-by-scene video script, camera prompts, "
                        f"and editing notes for: {video_idea}"
                    ),
                )
                st.write(script_reply.text)
                st.download_button(
                    "Download script (.txt)",
                    data=script_reply.text.encode("utf-8"),
                    file_name="hydar-video-script.txt",
                    mime="text/plain",
                )
            except Exception as err:
                st.error(f"Request failed: {err}")

with tab4:
    st.subheader("Audio & Music")
    voice_col, music_col = st.columns(2)

    with voice_col:
        st.markdown("**Voiceover (Text to Speech)**")
        voice = st.selectbox(
            "Voice",
            [
                "en-US-AriaNeural",
                "en-US-GuyNeural",
                "en-KE-AsiliaNeural",
                "sw-KE-ZuriNeural",
            ],
        )
        voice_text = st.text_area("Text to turn into voiceover")
        if st.button("Generate Voiceover") and voice_text.strip():
            with st.spinner("Generating voiceover..."):
                try:
                    async def _make_audio(text: str, chosen_voice: str) -> bytes:
                        chunks = []
                        communicate = edge_tts.Communicate(text, chosen_voice)
                        async for chunk in communicate.stream():
                            if chunk["type"] == "audio":
                                chunks.append(chunk["data"])
                        return b"".join(chunks)

                    audio_bytes = asyncio.run(_make_audio(voice_text.strip(), voice))
                    st.audio(audio_bytes, format="audio/mp3")
                    st.download_button(
                        "Download MP3",
                        data=audio_bytes,
                        file_name="hydar-voice.mp3",
                        mime="audio/mp3",
                    )
                except Exception as err:
                    st.error(f"Request failed: {err}")

    with music_col:
        st.markdown("**Music Track (Lyria)**")
        music_prompt = st.text_area(
            "Describe the mood, instruments, or genre",
            placeholder="e.g., Upbeat Afrobeats instrumental with warm guitar",
        )
        if st.button("Generate Music") and music_prompt.strip():
            with st.spinner("Composing 30-second track..."):
                try:
                    interaction = gemini_client.interactions.create(
                        model="lyria-3-clip-preview",
                        input=music_prompt.strip(),
                    )
                    st.write(interaction)
                except Exception as err:
                    st.error(f"Music generation failed: {err}")
