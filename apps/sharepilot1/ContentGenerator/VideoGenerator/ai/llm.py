# crewai_project/gemini_llm.py
import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

# Load .env file
load_dotenv()

# Initialize Gemini model
gemini_llm = ChatGoogleGenerativeAI(
    model="gemini/gemini-2.5-flash",
    google_api_key=os.getenv("GOOGLE_API_KEY")
)
