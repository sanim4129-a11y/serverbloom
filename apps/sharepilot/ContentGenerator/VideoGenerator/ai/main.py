# main.py - simple entrypoint
# Add project root (sharepilot) to Python path

from crew import run_crewai_video_crew

if __name__ == '__main__':
    user_input = {
        'topic': 'Breast Cancer Awareness',
        'style': 'educational documentary',
        'duration_minutes': 2,
    }
    result = run_crewai_video_crew(user_input)
    print('✅ Video generated successfully:')
    print(result)
