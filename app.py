import streamlit as st
from google import genai
from google.genai import types
import urllib.parse
import edge_tts
import base64

st.set_page_config(page_title="Hydar", page_icon="✨", layout="centered")
st.title("✨ Hydar")

gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
lyria_client = genai.Client(
    api_key=st.secrets["GEMINI_API_KEY"],
    http_options=types.HttpOptions(api_version="v1beta")
)

tab1, tab2, tab3, tab4 = st.tabs([
    "💬 Chat & Tutor",
    "🎨 Image Generator",
    "🎬 Video Script & Prompt",
    "🎙️ Audio & Music"
])

with tab1:
    st.subheader("Chat with hydar")
    uploaded_file = st.file_uploader(
        "Upload a photo or short video (optional)",
        type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "webm"],
    )
    media_command = st.text_input(
        "Command for the uploaded photo or video",
        placeholder="e.g., Describe this photo, solve the math, or summarize this video",
    )

    if uploaded_file is not None and st.button("Run command on upload"):
        file_bytes = uploaded_file.getvalue()
        if uploaded_file.type.startswith("image/"):
            st.image(file_bytes, width=300)
        else:
            st.video(file_bytes)

        if not media_command.strip():
            st.warning("Type a command first.")
        else:
            media_part = types.Part.from_bytes(
                data=file_bytes,
                mime_type=uploaded_file.type,
            )
            with st.spinner("Hydar is analyzing your upload..."):
                reply = gemini_client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=[media_part, media_command],
                )
            st.write(reply.text)
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Ask anything, brainstorm, or write code..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            response = gemini_client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
            )
            st.markdown(response.text)
            st.session_state.messages.append({"role": "assistant", "content": response.text})

with tab2:
    st.subheader("Generate AI Images")
    img_prompt = st.text_input("Describe the image you want to create:", placeholder="A futuristic city in Mombasa at sunset, cyberpunk style")
    if st.button("Generate Image"):
        if img_prompt:
            with st.spinner("Painting your image..."):
                encoded_prompt = urllib.parse.quote(img_prompt)
                image_url = f"https://pollinations.ai{encoded_prompt}?nologo=true"
                st.image(image_url, caption=img_prompt, use_container_width=True)
        else:
            st.warning("Please enter an image description first.")

with tab3:
    st.subheader("Video Script & AI Video Prompt Generator")
    video_idea = st.text_input("What is your video idea?", placeholder="A 30-second promo video for a Kenyan coffee brand")
    if st.button("Generate Video Package"):
        if video_idea:
            with st.spinner("Writing script & visual prompts..."):
                script_prompt = f"Write a short, engaging video script and detailed AI video generation prompts for: {video_idea}"
                vid_res = gemini_client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=script_prompt,
                )
                st.markdown(vid_res.text)
        else:
            st.warning("Please enter a video idea first.")

with tab4:
    st.subheader("AI Song & Voiceover Studio")
    studio_mode = st.radio("What do you want to create?", [
        "🎵 AI Song Generator (Singing + Music)",
        "🎙️ Spoken Voiceover (Ads & Narration)"
    ])

    if studio_mode == "🎵 AI Song Generator (Singing + Music)":
        song_prompt = st.text_area(
            "Describe your song (genre, mood, and lyrics/topic):",
            placeholder="e.g., Uplifting Islamic pop nasheed, warm male R&B singing vocals, acoustic guitar and rhythmic percussion, praising Allah"
        )
        if st.button("Generate Song"):
            if song_prompt:
                with st.spinner("Composing singing vocals & music (~20 seconds)..."):
                    try:
                        interaction = lyria_client.interactions.create(
                            model="lyria-3-clip-preview",
                            input=song_prompt,
                        )
                        if interaction.output_text:
                            st.info(f"**Lyrics & Song Details:**\n\n{interaction.output_text}")
                        if interaction.output_audio:
                            audio_bytes = base64.b64decode(interaction.output_audio.data)
                            with open("generated_song.mp3", "wb") as f:
                                f.write(audio_bytes)
                            st.audio("generated_song.mp3", format="audio/mp3")
                            st.download_button("⬇️ Download Full Song (MP3)", audio_bytes, file_name="ai_song.mp3", mime="audio/mp3")
                    except Exception as e:
                        st.error(f"Error details: {e}")
            else:
                st.warning("Please describe the song you want to create first.")

    else:
        audio_mode = st.radio("Choose voiceover input:", ["Write a script from a topic/description", "Read my exact text aloud"])
        voice_choice = st.selectbox("Select AI Voice:", [
            "en-KE-AsiliaNeural (Kenyan Female)",
            "en-KE-ChilembaNeural (Kenyan Male)",
            "en-US-AriaNeural (US Female)",
            "en-US-GuyNeural (US Male)",
            "sw-KE-ZuriNeural (Swahili Female)",
            "sw-KE-RafikiNeural (Swahili Male)"
        ])
        user_audio_input = st.text_area("Enter your topic description or exact script:", placeholder="e.g., Welcome to Binzube Collection in Mombasa!")

        if st.button("Generate Voiceover"):
            if user_audio_input:
                with st.spinner("Creating AI voiceover..."):
                    if audio_mode == "Write a script from a topic/description":
                        script_res = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=f"Write a short, natural spoken voiceover script (no stage directions, just the exact words to speak) about: {user_audio_input}",
                        )
                        text_to_speak = script_res.text
                        st.info(f"**Generated Script:**\n\n{text_to_speak}")
                    else:
                        text_to_speak = user_audio_input

                    voice_code = voice_choice.split(" ")[0]
                    communicate = edge_tts.Communicate(text_to_speak, voice_code)
                    communicate.save_sync("voiceover.mp3")
                    st.audio("voiceover.mp3", format="audio/mp3")
                    with open("voiceover.mp3", "rb") as f:
                        st.download_button("⬇️ Download MP3 Audio", f, file_name="ai_voiceover.mp3", mime="audio/mp3")
            else:
                st.warning("Please enter a description or text first.")
