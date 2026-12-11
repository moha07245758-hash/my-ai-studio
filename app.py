import streamlit as st
from google import genai
import urllib.parse
import edge_tts
import requests
import numpy as np
from scipy.io import wavfile
import io

st.set_page_config(page_title="My AI Studio", page_icon="✨", layout="centered")
st.title("✨ My Personal AI Studio")

gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

def generate_afrobeat_instrumental(bpm=108, duration_sec=20):
    sr = 22050
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    beat_len = 60.0 / bpm
    beat_pos = (t % (beat_len * 4)) / beat_len

    # Kick drum on beats 0, 1.5, 2, 3.5 (Afrobeat bounce)
    kick = np.zeros_like(t)
    for b in [0.0, 1.5, 2.0, 3.5]:
        dt = (beat_pos - b) * beat_len
        mask = (dt >= 0) & (dt < 0.25)
        freq = 130 * np.exp(-18 * dt[mask]) + 45
        kick[mask] += 0.7 * np.sin(2 * np.pi * freq * dt[mask]) * np.exp(-10 * dt[mask])

    # Snare / Rimshot on 0.75, 1.75, 2.75, 3.5
    snare = np.zeros_like(t)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, len(t))
    for b in [0.75, 1.75, 2.75, 3.5]:
        dt = (beat_pos - b) * beat_len
        mask = (dt >= 0) & (dt < 0.12)
        snare[mask] += 0.35 * noise[mask] * np.exp(-35 * dt[mask])

    # Melodic chord progression (Am - F - C - G)
    chords = [
        [220.00, 261.63, 329.63],  # Am
        [174.61, 220.00, 261.63],  # F
        [261.63, 329.63, 392.00],  # C
        [196.00, 246.94, 293.66],  # G
    ]
    bar_idx = ((t / (beat_len * 4)).astype(int)) % 4
    melody = np.zeros_like(t)
    pluck_env = np.exp(-6 * ((t % beat_len) / beat_len))
    for i in range(4):
        m = (bar_idx == i)
        for f in chords[i]:
            melody[m] += 0.12 * np.sin(2 * np.pi * f * t[m]) * pluck_env[m]

    # Deep Bassline
    bass_notes = [110.0, 87.31, 130.81, 98.00]
    bass = np.zeros_like(t)
    for i in range(4):
        m = (bar_idx == i)
        bass[m] = 0.35 * np.sin(2 * np.pi * bass_notes[i] * t[m]) * np.exp(-3 * ((t[m] % (beat_len * 2))))

    mix = kick + snare + melody + bass
    mix = mix / np.max(np.abs(mix) + 1e-6)
    pcm = (mix * 32767).astype(np.int16)
    buf = io.BytesIO()
    wavfile.write(buf, sr, pcm)
    return buf.getvalue()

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
        "🎵 Song Maker (Beat + Lyrics + Vocals)",
        "🎙️ Spoken Voiceover (Ads & Narration)"
    ])

    if studio_mode == "🎵 Song Maker (Beat + Lyrics + Vocals)":
        song_prompt = st.text_area(
            "Describe your song (genre, mood, and topic):",
            placeholder="e.g., Upbeat Afrobeat praise song for the name Hydar"
        )
        tempo = st.slider("Beat Tempo (BPM):", min_value=80, max_value=140, value=110)

        if st.button("Generate Song & Beat"):
            if song_prompt:
                with st.spinner("Composing your beat and lyrics..."):
                    lyrics_res = gemini_client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=f"Write short, catchy Afrobeat/pop song lyrics (clean words only, no stage directions) for: {song_prompt}"
                    )
                    lyrics_text = lyrics_res.text
                    st.markdown(f"**🎵 Song Lyrics:**\n\n{lyrics_text}")

                    # 1. Try Hugging Face MusicGen first, otherwise generate real Afrobeat instrumental
                    beat_bytes = None
                    hf_token = st.secrets.get("HF_TOKEN", "")
                    if hf_token:
                        try:
                            api_url = "https://huggingface.co"
                            headers = {"Authorization": f"Bearer {hf_token}"}
                            resp = requests.post(api_url, headers=headers, json={"inputs": song_prompt}, timeout=45)
                            if resp.status_code == 200 and "audio" in resp.headers.get("content-type", ""):
                                beat_bytes = resp.content
                        except Exception:
                            pass

                    st.subheader("🥁 1. Instrumental Music Beat")
                    if beat_bytes:
                        st.audio(beat_bytes)
                        st.download_button("⬇️ Download AI Music Beat", beat_bytes, file_name="ai_music_beat.flac", mime="audio/flac")
                    else:
                        wav_beat = generate_afrobeat_instrumental(bpm=tempo, duration_sec=20)
                        st.audio(wav_beat, format="audio/wav")
                        st.download_button("⬇️ Download Afrobeat Instrumental (WAV)", wav_beat, file_name="afrobeat_instrumental.wav", mime="audio/wav")

                    # 2. Generate Vocal Track
                    st.subheader("🎤 2. Vocal Track")
                    communicate = edge_tts.Communicate(lyrics_text, "en-KE-AsiliaNeural", rate="+5%", pitch="+6Hz")
                    communicate.save_sync("song_vocals.mp3")
                    st.audio("song_vocals.mp3", format="audio/mp3")
                    with open("song_vocals.mp3", "rb") as f:
                        st.download_button("⬇️ Download Vocal Track (MP3)", f, file_name="song_vocals.mp3", mime="audio/mp3")

                    st.info("💡 **Want studio AI singing vocals + instruments merged in one click?** Copy your lyrics above and paste them into **[Suno.com](https://suno.com)** (free daily songs with full singing!).")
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
