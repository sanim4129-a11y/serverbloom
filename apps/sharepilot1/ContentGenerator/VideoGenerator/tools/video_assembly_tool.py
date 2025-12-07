import os
from typing import List
import moviepy
from moviepy import AudioFileClip, ImageClip, ColorClip, concatenate_videoclips

class VideoAssemblyTool:
    name: str = "Video Assembly Tool"
    description: str = (
        "Assembles video clips from images, audio, and script sections safely with fallbacks."
    )

    def __init__(self):
        # Detect version and capabilities
        self.mp_version = getattr(moviepy, "__version__", None)
        print(f"[DEBUG] Detected MoviePy version: {self.mp_version}")
        # Check for methods
        # E.g., check if ImageClip has with_audio
        self.has_with_audio = hasattr(ImageClip, "with_audio")
        self.has_set_audio = hasattr(ImageClip, "set_audio")
        self.has_set_duration = hasattr(ImageClip, "set_duration") or hasattr(ColorClip, "set_duration")

        print(f"[DEBUG] has_with_audio: {self.has_with_audio}, has_set_audio: {self.has_set_audio}, has_set_duration: {self.has_set_duration}")

    def _run(
        self,
        script_sections: List[str],
        audio_paths: List[str],
        visual_assets: List[str],
        output_path: str
    ) -> str:
        """Combines script text, narration audio, and visuals into a final video."""
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            clips = []

            for i, section in enumerate(script_sections):
                print(f"[INFO] Processing section {i+1}/{len(script_sections)}")

                # 1️⃣ Load or fallback audio
                narration = None
                audio_path = audio_paths[i] if i < len(audio_paths) else None
                if audio_path and os.path.exists(audio_path):
                    try:
                        narration = AudioFileClip(audio_path)
                    except Exception as e:
                        print(f"[WARN] Audio load failed for {audio_path}: {e}")
                else:
                    print(f"[WARN] Missing audio for section {i}. Using silent placeholder.")

                # 2️⃣ Load visual or fallback
                visual_path = visual_assets[i] if i < len(visual_assets) else None
                if visual_path and os.path.exists(visual_path):
                    try:
                        img_clip = ImageClip(visual_path)
                    except Exception as e:
                        print(f"[WARN] Failed to load visual {visual_path}: {e}")
                        img_clip = ColorClip(size=(1280, 720), color=(0, 0, 0), duration=1)
                else:
                    print(f"[WARN] Missing visual for section {i}. Using blank background.")
                    img_clip = ColorClip(size=(1280, 720), color=(0, 0, 0), duration=1)

                # 3️⃣ Match durations safely
                duration = narration.duration if narration else 4
                # Determine approach depending on capabilities
                if isinstance(img_clip, ImageClip):
                    # Try recreate with duration
                    try:
                        if hasattr(img_clip, "filename") and img_clip.filename:
                            img_clip = ImageClip(img_clip.filename, duration=duration)
                        else:
                            # Some builds store .img (numpy array)
                            img_clip = ImageClip(img_clip.img, duration=duration)
                    except Exception as e:
                        print(f"[WARN] Could not recreate ImageClip with duration: {e}")
                        img_clip = ImageClip(img_clip.img, duration=duration)
                elif isinstance(img_clip, ColorClip):
                    # Recreate ColorClip with duration
                    img_clip = ColorClip(size=(1280, 720), color=(0,0,0), duration=duration)
                else:
                    # fallback for other types
                    if self.has_set_duration:
                        try:
                            img_clip = img_clip.set_duration(duration)
                        except Exception as e:
                            print(f"[WARN] Could not set duration via set_duration(): {e}")
                    else:
                        print(f"[WARN] No method to set duration for section {i}")

                print(f"[DEBUG] Section {i+1} duration set to {duration:.2f}s")

                # 4️⃣ Attach audio if available
                if narration:
                    try:
                        if self.has_set_audio:
                            img_clip = img_clip.set_audio(narration)
                        elif self.has_with_audio:
                            img_clip = img_clip.with_audio(narration)
                        else:
                            print(f"[WARN] No audio attach method for section {i}")
                    except Exception as e:
                        print(f"[WARN] Could not attach audio to section {i}: {e}")

                clips.append(img_clip)

            # 5️⃣ Concatenate & export
            if not clips:
                raise RuntimeError("No clips to assemble — all sections failed.")

            print("[INFO] Concatenating video clips...")
            final = concatenate_videoclips(clips, method="compose")

            print(f"[INFO] Writing final video to: {output_path}")
            final.write_videofile(
                output_path,
                fps=24,
                codec="libx264",
                audio_codec="aac",
                threads=4
            )

            print(f"[VIDEO] ✅ Final video saved successfully: {output_path}")
            return output_path

        except Exception as e:
            print(f"[VIDEO] ❌ Video assembly failed: {e}")
            raise RuntimeError(f"Video assembly failed: {e}")
