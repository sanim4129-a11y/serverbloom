# crew.py - orchestrator (v1.2.3)
import os, json, time, traceback
from datetime import datetime
from crewai import Crew
from agents import planner_agent, script_writer_agent, media_research_agent, media_collector_agent, narration_agent, video_assembly_agent
from tasks import planning_task, script_task, research_task, media_collector_task, narration_task, assembly_task, FOLDERS, validate_and_store
from pipeline import log_event, load_latest_json

def build_crewai_video_crew():
    log_event('INIT', 'Building CrewAI video generation crew (v3.0.0)...')
    crew = Crew(
        agents=[planner_agent, script_writer_agent, media_research_agent, media_collector_agent, narration_agent, video_assembly_agent],
        tasks=[planning_task, script_task, research_task, media_collector_task, narration_task, assembly_task],
        verbose=True,
        process='sequential'
    )
    metadata = {'version':'3.0.0', 'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'folders': FOLDERS}
    log_event('INIT', '✅ Crew built successfully.')
    return crew, metadata

def run_crewai_video_crew(user_input: dict, retries: int = 2, delay: int = 5):
    crew, metadata = build_crewai_video_crew()
    log_event('RUN', f"Starting Crew kickoff with input: {user_input}")
    attempt = 0
    while attempt <= retries:
        try:
            planning_output = crew.tasks[0].agent.execute_task(crew.tasks[0], user_input)
            validate_and_store(planning_output, 'planning')
            script_output = crew.tasks[1].agent.execute_task(crew.tasks[1], planning_output)
            validate_and_store(script_output, 'script')
            research_output = crew.tasks[2].agent.execute_task(crew.tasks[2], script_output)
            validate_and_store(research_output, 'research')
            media_collector_output = crew.tasks[3].agent.execute_task(crew.tasks[3], research_output)
            validate_and_store(media_collector_output, 'collecting_media')
            narration_output = crew.tasks[4].agent.execute_task(crew.tasks[4], script_output)
            validate_and_store(narration_output, 'narration')
            assembly_output = crew.tasks[5].agent.execute_task(crew.tasks[5], {'script': script_output, 'media': research_output, 'collection': media_collector_output, 'narration': narration_output})
            validate_and_store(assembly_output, 'assembly')
            break
        except Exception as e:
            attempt += 1
            log_event('ERROR', f"Pipeline error (attempt {attempt}): {e}\n{traceback.format_exc()}")
            if attempt > retries:
                raise RuntimeError(f"Pipeline failed after {retries} retries.") from e
            log_event('RETRY', f"Retrying in {delay} seconds...")
            time.sleep(delay)
    summary = {'topic': user_input.get('topic'), 'style': user_input.get('style'), 'duration': user_input.get('duration_minutes'), 'version': metadata['version'], 'timestamp': metadata['timestamp']}
    summary_path = os.path.join(FOLDERS['json'], 'crew_summary.json')
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2)
    log_event('COMPLETE', f"✅ Crew pipeline summary saved to {summary_path}")
    return summary

if __name__ == '__main__':
    user_input = {'topic':'Quantum Computing for Beginners','style':'entertaining','duration_minutes':3}
    try:
        summary = run_crewai_video_crew(user_input)
        print('\n✅ Video generation completed successfully!\n')
        print(json.dumps(summary, indent=2))
    except Exception as e:
        print(f"\n❌ Pipeline failed: {e}\nCheck logs in data/logs/pipeline.log for details.")
