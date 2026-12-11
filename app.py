import streamlit as st
from google import genai
from google.genai import types
import urllib.parse
import edge_tts
import asyncio
import base64
import requests

st.set_page_config(page_title="My AI Studio", page_icon="✨", layout="centered")
st.title("✨ My Personal AI Studio")

gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
lyria_client = genai.Client(
    api_key=st.secrets["GEMINI_API_KEY"],
    http_options=types.HttpOptions(api_version="v1alpha")
)

tab1, tab2, tab3, tab4 = st.tabs([
    "💬 Chat & Tutor",
    "🎨 Image Generator",
    "🎬 Video Script & Prompt",
    "🎙️ Audio & Music"
])

with tab1:
    st.subheader("Chat with Gemini")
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
        "🎵 AI Song & Music Generator",
        "🎙️ Spoken Voiceover (Ads & Narration)"
    ])

    if studio_mode == "🎵 AI Song & Music Generator":
        song_prompt = st.text_area(
            "Describe your song (genre, mood, and topic/lyrics):",
            placeholder="e.g., Upbeat Afrobeat praise song with energetic drums praising the name Hydar"
        )
        if st.button("Generate Song"):
            if song_prompt:
                with st.spinner("Composing lyrics and audio (takes ~20-30 seconds)..."):
                    try:
                        interaction = lyria_client.interactions.create(
                            model="lyria-3-clip-preview",
                            input=song_prompt,
                        )
                        if interaction.output_text:
                            st.info(f"**Song Lyrics & Structure:**\n\n{interaction.output_text}")
                        if interaction.output_audio:
                            audio_bytes = base64.b64decode(interaction.output_audio.data)
                            with open("generated_song.mp3", "wb") as f:
                                f.write(audio_bytes)
                            st.audio("generated_song.mp3", format="audio/mp3")
                            st.download_button("⬇️ Download Song (MP3)", audio_bytes, file_name="ai_song.mp3", mime="audio/mp3")
                    except Exception:
                        lyrics_res = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=f"Write catchy, rhythmic song lyrics (clean lyrics only, no bracketed stage directions) for: {song_prompt}"
                        )
                        lyrics_text = lyrics_res.text
                        st.markdown(f"**Generated Song Lyrics:**\n\n{lyrics_text}")

                        hf_token = st.secrets.get("HF_TOKEN", "")
                        music_generated = False
                        if hf_token:
                            try:
                                api_url = "https://huggingface.co"
                                headers = {"Authorization": f"Bearer {hf_token}"}
                                resp = requests.post(api_url, headers=headers, json={"inputs": song_prompt}, timeout=60)
                                if resp.status_code == 200 and "audio" in resp.headers.get("content-type", ""):
                                    st.success("🎶 Instrumental Beat Ready:")
                                    st.audio(resp.content)
                                    st.download_button("⬇️ Download Instrumental Beat", resp.content, file_name="ai_beat.flac", mime="audio/flac")
                                    music_generated = True
                            except Exception:
                                pass

                        if not music_generated:
                            st.info("🎙️ Playing AI Vocal Performance of your lyrics (for full singing + studio instruments, paste the lyrics above into Suno.com for free):")
                            async def sing_lyrics():
                                communicate = edge_tts.Communicate(lyrics_text, "en-KE-AsiliaNeural", rate="+5%", pitch="+5Hz")
                                await communicate.save("song_vocals.mp3")
                            asyncio.run(sing_lyrics())
                            st.audio("song_vocals.mp3", format="audio/mp3")
                            with open("song_vocals.mp3", "rb") as f:
                                st.download_button("⬇️ Download Vocal Track (MP3)", f, file_name="ai_song_vocals.mp3", mime="audio/mp3")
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
                    async def make_audio():
                        communicate = edge_tts.Communicate(text_to_speak, voice_code)
                        await communicate.save("voiceover.mp3")

                    asyncio.run(make_audio())
                    st.audio("voiceover.mp3", format="audio/mp3")
                    with open("voiceover.mp3", "rb") as f:
                        st.download_button("⬇️ Download MP3 Audio", f, file_name="ai_voiceover.mp3", mime="audio/mp3")
            else:
                st.warning("Please enter a description or text first.")
