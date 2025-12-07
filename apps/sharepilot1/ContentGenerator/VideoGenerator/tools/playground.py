"""
🎓 CREWAI + GEMINI LEARNING SANDBOX
----------------------------------
This is a beginner-friendly playground to *learn* CrewAI and Agents.

You’ll explore:
✅ How to define Tools
✅ How Agents use Tools to solve Tasks
✅ How Crew coordinates Agents
✅ How to integrate Gemini API

Run:  python playground_learn.py
"""

import os
from dotenv import load_dotenv
from crewai import Agent, Task, Crew
from crewai.tools import BaseTool
from google import genai

# -------------------------------------------------------------------
# 🔑 1. Setup Gemini API client
# -------------------------------------------------------------------
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

def gemini(prompt: str) -> str:
    """Simple helper function to call Gemini API."""
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text


# -------------------------------------------------------------------
# 🧰 2. Define Tools — building blocks for your agents
# -------------------------------------------------------------------
# Each tool inherits from BaseTool and implements a `_run()` method.
# Tools encapsulate a *specific skill* your agent can use.

class WebsiteSearchTool(BaseTool):
    """Simulate a web search tool (replace with real API later)."""
    name = "WebsiteSearchTool"
    description = "Search websites and return summarized info."

    def _run(self, query: str) -> str:
        prompt = f"Search the web and summarize the top information about: {query}"
        return gemini(prompt)

class PDFSearchTool(BaseTool):
    """Pretend to read PDF content (in real projects, use PyMuPDF or pdfminer)."""
    name = "PDFSearchTool"
    description = "Search inside PDF content for a given topic."

    def _run(self, pdf_text: str, query: str) -> str:
        prompt = f"Given this PDF text:\n{pdf_text[:800]}\n\nFind info about: {query}"
        return gemini(prompt)

class YouTubeSearchTool(BaseTool):
    """Simulate searching YouTube videos."""
    name = "YouTubeSearchTool"
    description = "Find and summarize YouTube videos."

    def _run(self, topic: str) -> str:
        prompt = f"Find and summarize 2-3 YouTube videos about '{topic}'."
        return gemini(prompt)

class RAGTool(BaseTool):
    """Perform Retrieval-Augmented Generation with given context."""
    name = "RAGTool"
    description = "Combine given context and Gemini reasoning."

    def _run(self, context: str, query: str) -> str:
        prompt = f"Use this context:\n{context}\n\nAnswer: {query}"
        return gemini(prompt)


# -------------------------------------------------------------------
# 🧠 3. Define Agents — each has tools and a decision pattern
# -------------------------------------------------------------------
# Agents are like specialized workers who know which tool to pick.

class SearchAgent(Agent):
    def __init__(self):
        super().__init__(name="Searcher", tools=[WebsiteSearchTool(), YouTubeSearchTool()])

    def step(self, task: Task):
        desc = task.description.lower()
        if "youtube" in desc:
            return self.tools["YouTubeSearchTool"].run(task.description)
        else:
            return self.tools["WebsiteSearchTool"].run(task.description)

class ReaderAgent(Agent):
    def __init__(self):
        super().__init__(name="Reader", tools=[PDFSearchTool(), RAGTool()])

    def step(self, task: Task):
        if "pdf" in task.description:
            fake_pdf_text = "This is an example PDF about CrewAI and Gemini for demonstration."
            return self.tools["PDFSearchTool"].run(fake_pdf_text, task.description)
        else:
            context = "CrewAI allows modular multi-agent collaboration with defined tools."
            return self.tools["RAGTool"].run(context, task.description)


# -------------------------------------------------------------------
# 🚀 4. Playground Loop — interactive learning interface
# -------------------------------------------------------------------

def play():
    print("🎮 CREWAI + GEMINI LEARNING LAB")
    print("Type 'exit' anytime to quit.\n")

    # Initialize agents
    searcher = SearchAgent()
    reader = ReaderAgent()

    # Main loop for testing
    while True:
        user_input = input("🧠 What do you want to explore? ").strip()
        if user_input.lower() in ["exit", "quit"]:
            print("👋 Exiting the learning lab. Keep experimenting!")
            break

        # Simple routing logic: pick agent based on keywords
        if any(word in user_input.lower() for word in ["search", "youtube", "find"]):
            agent = searcher
        else:
            agent = reader

        # Build and execute the task
        task = Task(description=user_input, agent=agent)
        crew = Crew(agents=[searcher, reader], tasks=[task])
        result = crew.kickoff()

        print("\n💡 Agent Result:\n", result, "\n")
        print("-" * 60)


# -------------------------------------------------------------------
# 🧩 5. Run
# -------------------------------------------------------------------
if __name__ == "__main__":
    play()
