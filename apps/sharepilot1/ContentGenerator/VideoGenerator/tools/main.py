
from crewai import Agent, Crew
from tools.video_assembly_tool import VideoAssemblyTool

video_tool = VideoAssemblyTool()

video_agent = Agent(
    name="Video Producer",
    role="Produces final videos from narration and visuals",
    tools=[video_tool],
    description="Combines generated media into cohesive video output."
)

crew = Crew(agents=[video_agent])
crew.run("Assemble a sample video using the existing assets.")
