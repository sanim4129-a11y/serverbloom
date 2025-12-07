from ContentGenerator.VideoGenerator.tools.video_assembly_tool import VideoAssemblyTool

def create_video(script_sections, audio_paths, visual_assets, output_path, progress_callback=None):
    """
    Creates a video by combining scripts, audios, and visuals.
    Optionally reports progress through progress_callback(percent).
    """
    tool = VideoAssemblyTool()

    total_sections = len(script_sections)
    if total_sections == 0:
        return {"status": "error", "message": "No script sections provided"}

    try:
        for i, section in enumerate(script_sections):
            # Simulate processing each section (you can expand this as needed)
            # For now, we’ll just update progress before final assembly
            percent = int(((i + 1) / total_sections) * 100)
            if progress_callback:
                progress_callback(percent)

        # Final assembly (actual heavy task)
        result = tool._run(
            script_sections=script_sections,
            audio_paths=audio_paths,
            visual_assets=visual_assets,
            output_path=output_path
        )

        if progress_callback:
            progress_callback(100)

        return {"status": "success", "output_path": output_path}

    except Exception as e:
        if progress_callback:
            progress_callback(-1)  # indicate failure
        return {"status": "error", "message": str(e)}
