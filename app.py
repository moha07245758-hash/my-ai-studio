import streamlit as st
from google import genai
from huggingface_hub import InferenceClient

st.set_page_config(page_title="My AI Studio", page_icon="✨", layout="centered")
st.title("✨ My Personal AI Studio")

gemini_client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
hf_client = InferenceClient(token=st.secrets["HF_TOKEN"])

tab1, tab2, tab3 = st.tabs(["💬 Chat & Tutor", "🎨 Image Generator", "🎬 Video Script & Prompt"])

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
                model="gemini-3.5-flash",
                contents=prompt
            )
            st.markdown(response.text)
            st.session_state.messages.append({"role": "assistant", "content": response.text})

with tab2:
    st.subheader("Generate AI Images")
    img_prompt = st.text_input("Describe the image you want to create:", placeholder="A futuristic city in Mombasa at sunset, cyberpunk style")
    if st.button("Generate Image"):
        if img_prompt:
            with st.spinner("Painting your image..."):
    from PIL import Image
    import io
    res = gemini_client.models.generate_content(
        model="gemini-2.5-flash-image",
        contents=img_prompt,
    )
    for part in res.candidates[0].content.parts:
        if part.inline_data:
            img = Image.open(io.BytesIO(part.inline_data.data))
            st.image(img, caption=img_prompt, use_container_width=True)
        else:
            st.warning("Please enter an image description first.")

with tab3:
    st.subheader("AI Video Director")
    video_idea = st.text_area("What is your video idea?", placeholder="A 30-second promo video for a Kenyan coffee brand")
    if st.button("Generate Video Script & Prompts"):
        if video_idea:
            with st.spinner("Writing storyboard and AI video prompts..."):
                director_prompt = f"""Create a short, detailed video production plan for: {video_idea}.
                Include:
                1. A scene-by-scene script with voiceover.
                2. Exact visual prompts ready to paste into AI video generators (like Sora, Runway, or Kling)."""
                res = gemini_client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=director_prompt
                )
                st.markdown(res.text)
        else:
            st.warning("Please enter a video idea first.")
