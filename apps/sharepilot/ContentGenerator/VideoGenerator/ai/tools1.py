# ==============================================================
# crewai_project/tools.py
# Custom tools integrations for CrewAI video content pipeline
# ==============================================================

import os
from typing import List, Dict, Any, Optional, ClassVar
import requests
import json
import re
from pathlib import Path
from pydantic import Field
from crewai.tools import BaseTool
from PIL import Image, UnidentifiedImageError
import io
import struct
import base64

from crewai_tools import (
    WebsiteSearchTool,
    PDFSearchTool,
    CSVSearchTool,
    YoutubeVideoSearchTool,
)

# --------------------------------------------------------------
# 1. Import search tools
# --------------------------------------------------------------
from searchtool import (
    SimpleWebsiteSearchTool,
    SimplePDFSearchTool,
    DuckDuckGoWebSearchTool,
    SimpleGoogleSearchTool
)

from elevenlabs import ElevenLabs

# ✅ MoviePy 2.2+ imports
from moviepy import (
    AudioFileClip,
    ImageClip,
    ColorClip,
    concatenate_videoclips,
)

# --------------------------------------------------------------
# 0. Utility: Safe filename sanitizer
# --------------------------------------------------------------
def safe_filename(name: str) -> str:
    """Sanitize filenames for Windows/macOS/Linux."""
    import re, time
    safe = re.sub(r'[<>:"/\\|?*]', '_', name)
    safe = safe.replace(" ", "_").strip()
    return f"{safe}_{int(time.time())}"

# --------------------------------------------------------------
# 1. General Media & Data Tools
# --------------------------------------------------------------



web_search_tool = SimpleWebsiteSearchTool()
pdf_tool = SimplePDFSearchTool()
duck_tool = DuckDuckGoWebSearchTool()
google_tool = SimpleGoogleSearchTool()


# --------------------------------------------------------------
# 2. Text-to-Speech Tool (ElevenLabs)
# --------------------------------------------------------------

# --- Utility Functions for Google TTS Audio Processing ---
# The Google TTS API returns raw 16-bit PCM audio data which needs to be wrapped in
# a WAV container to be playable by standard media players.

def base64_to_array_buffer(b64_data: str) -> bytes:
    """Converts a base64 string to raw bytes."""
    return base64.b64decode(b64_data)

def pcm_to_wav(pcm_data: bytes, sample_rate: int, num_channels: int = 1, sample_width: int = 2) -> bytes:
    """Converts signed 16-bit PCM bytes to a complete WAV file format."""
    
    # WAV constants
    riff_chunk_id = b'RIFF'
    wav_format = b'WAVE'
    fmt_chunk_id = b'fmt '
    data_chunk_id = b'data'

    buffer = io.BytesIO()

    # --- RIFF Header ---
    buffer.write(riff_chunk_id)
    # ChunkSize (36 + Subchunk2Size) - placeholder, will be updated later
    buffer.write(b'\x00\x00\x00\x00')
    buffer.write(wav_format)

    # --- fmt Sub-chunk ---
    buffer.write(fmt_chunk_id)
    buffer.write(struct.pack('<I', 16))  # Subchunk1Size (16 for PCM)
    buffer.write(struct.pack('<H', 1))   # AudioFormat (1 for PCM)
    buffer.write(struct.pack('<H', num_channels))
    buffer.write(struct.pack('<I', sample_rate))
    
    # ByteRate (SampleRate * NumChannels * BitsPerSample/8)
    byte_rate = sample_rate * num_channels * sample_width
    buffer.write(struct.pack('<I', byte_rate))
    
    # BlockAlign (NumChannels * BitsPerSample/8)
    block_align = num_channels * sample_width
    buffer.write(struct.pack('<H', block_align))
    
    bits_per_sample = sample_width * 8
    buffer.write(struct.pack('<H', bits_per_sample)) # BitsPerSample

    # --- data Sub-chunk ---
    buffer.write(data_chunk_id)
    subchunk2_size = len(pcm_data)
    buffer.write(struct.pack('<I', subchunk2_size)) # Subchunk2Size
    buffer.write(pcm_data) # Data

    # --- Finalize RIFF Header ---
    wav_data = buffer.getvalue()
    # Update ChunkSize (Total file size - 8 bytes for 'RIFF' and ChunkSize itself)
    riff_chunk_size = len(wav_data) - 8 
    wav_data = riff_chunk_id + struct.pack('<I', riff_chunk_size) + wav_data[8:]

    return wav_data

def safe_filename(title: str) -> str:
    """Converts a string title into a safe filename."""
    import re
    title = title.lower().replace(" ", "_")
    return re.sub(r'[^a-z0-9_.-]', '', title)


# --------------------------------------------------------------
# --- Mock Classes for Context ---
# These are included so the provided class snippet is runnable.
# --------------------------------------------------------------


# --------------------------------------------------------------
# 2. Updated Text-to-Speech Tool with Fallback
# --------------------------------------------------------------
class TextToSpeechTool(BaseTool):
    """
    Text-to-Speech tool: attempt ElevenLabs first; on failure, fall back to
    Google generative TTS (Gemini) only if GOOGLE_API_KEY is set in the environment.
    """

    name: str = "Text to Speech Tool"
    description: str = "Converts text to speech and saves it as an audio file."
    voice_id: str = "21m00Tcm4TlvDq8ikWAM"

    # ElevenLabs client instance created via default_factory (keeps Pydantic happy)
    client: Any = Field(default_factory=lambda: ElevenLabs(api_key=os.getenv("ELEVENLABS_API_KEY")))

    # Google fallback configuration: annotate as ClassVar so Pydantic doesn't treat them as model fields.
    GOOGLE_API_KEY: ClassVar[str] = os.environ.get("GOOGLE_API_KEY", "")
    GOOGLE_API_URL: ClassVar[str] = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent"
    GOOGLE_VOICE_NAME: ClassVar[str] = "Kore"

    def _run_google_tts(self, text: str, output_path: str) -> str:
        """
        Call Google's generative TTS endpoint and save a WAV file.
        Returns the output_path (with .wav extension).
        """
        if not self.GOOGLE_API_KEY:
            raise RuntimeError("GOOGLE_API_KEY not set — cannot use Google TTS fallback.")

        payload = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.GOOGLE_VOICE_NAME}}
                },
            },
            "model": "gemini-2.5-flash-preview-tts",
        }

        resp = requests.post(
            f"{self.GOOGLE_API_URL}?key={self.GOOGLE_API_KEY}",
            headers={"Content-Type": "application/json"},
            data=json.dumps(payload),
            timeout=90,
        )
        resp.raise_for_status()
        result = resp.json()

        # Safe navigation of the response
        candidate = (result.get("candidates") or [{}])[0]
        content = candidate.get("content") or {}
        part = (content.get("parts") or [{}])[0]
        inline = part.get("inlineData") or {}
        audio_data_b64 = inline.get("data")
        mime_type = inline.get("mimeType")

        if not audio_data_b64 or not mime_type:
            raise RuntimeError("Google TTS response missing audio data or mime type.")

        # Extract sample rate from mimeType like "audio/L16;rate=24000"
        import re
        rate_match = re.search(r"rate=(\d+)", mime_type)
        sample_rate = int(rate_match.group(1)) if rate_match else 24000

        pcm_data = base64_to_array_buffer(audio_data_b64)
        wav_data = pcm_to_wav(pcm_data, sample_rate)

        # Save as WAV (replace .mp3 with .wav)
        output_path_wav = output_path.replace(".mp3", ".wav")
        with open(output_path_wav, "wb") as f:
            f.write(wav_data)

        print(f"[AUDIO] ✅ Saved via Google TTS (WAV): {output_path_wav}")
        return output_path_wav

    def _run(self, text: str, section_title: str = "output", output_dir: str = "outputs/audio") -> str:
        """
        Try ElevenLabs first. If it fails, and GOOGLE_API_KEY is set, call Google fallback.
        Returns the path to the saved audio file.
        """
        os.makedirs(output_dir, exist_ok=True)
        filename = safe_filename(section_title) + ".mp3"
        output_path = os.path.join(output_dir, filename)

        # Attempt ElevenLabs
        try:
            print("[AUDIO] ➡️ Attempting ElevenLabs...")
            audio = self.client.text_to_speech.convert(
                voice_id=self.voice_id,
                model_id="eleven_multilingual_v2",
                text=text,
            )

            with open(output_path, "wb") as f:
                if hasattr(audio, "__iter__") and not isinstance(audio, (bytes, bytearray)):
                    for chunk in audio:
                        f.write(chunk)
                else:
                    f.write(audio)

            print(f"[AUDIO] ✅ Saved via ElevenLabs (MP3): {output_path}")
            return output_path

        except Exception as eleven_err:
            # Log the ElevenLabs error and only try Google if configured.
            print(f"[AUDIO] ❌ ElevenLabs failed: {eleven_err}")

            if not self.GOOGLE_API_KEY:
                # No fallback configured — re-raise the original ElevenLabs error wrapped for clarity.
                raise RuntimeError(f"ElevenLabs TTS failed and no Google API key configured. Original error: {eleven_err}") from eleven_err

            # Attempt Google fallback
            try:
                print("[AUDIO] 🔄 Attempting Google TTS fallback...")
                return self._run_google_tts(text, output_path)
            except Exception as google_err:
                # Both services failed — raise a combined error so caller has full context.
                print(f"[AUDIO] ❌ Google TTS fallback also failed: {google_err}")
                raise RuntimeError(f"TTS generation failed on both ElevenLabs and Google TTS. ElevenLabs error: {eleven_err}; Google error: {google_err}") from google_err


# --------------------------------------------------------------
# 3. MediaAssetCollectorTool — v2.0.0 (with automatic image normalization)
# --------------------------------------------------------------


try:
    from yt_dlp import YoutubeDL
except ImportError:
    YoutubeDL = None

class MediaAssetCollectorTool(BaseTool):
    """
    Collects and organizes visual assets from media research output.
    Cleans inconsistent JSON, downloads assets, and resizes all images
    to a consistent HD format for downstream video assembly.
    """

    name: str = "Media Asset Collector"
    description: str = (
        "Downloads and normalizes visual assets for scenes. "
        "Ensures consistent 1920x1080 HD resolution for all images."
    )

    assets_root: str = "assets"
    image_target_size: tuple = (1920, 1080)  # Standard HD resolution

    def _run(self, research_output: str) -> Dict[str, Any]:
        clean_json = self._sanitize_json(research_output)
        data = self._safe_json_parse(clean_json)
        if not data or "script" not in data:
            raise ValueError("Invalid or incomplete media research output.")

        script_sections = data.get("script", [])
        assets_root = Path(self.assets_root)
        assets_root.mkdir(parents=True, exist_ok=True)

        url_pattern = re.compile(r"(https?://[^\s)\"'>]+)", re.IGNORECASE)
        organized_scenes = []

        for section in script_sections:
            section_id = section.get("id") or f"scene_{len(organized_scenes)+1:02d}"
            title = section.get("section_title", "")
            narration = section.get("narration", "") or section.get("text", "")
            visuals = section.get("visuals", [])
            refs = section.get("references", [])
            duration = section.get("estimated_duration", 5)

            section_dir = assets_root / section_id
            section_dir.mkdir(parents=True, exist_ok=True)

            urls = list(set(url_pattern.findall(json.dumps(visuals + refs))))
            downloaded_assets = []

            for url in urls:
                try:
                    asset_info = self._handle_url(url, section_dir)
                    if asset_info:
                        downloaded_assets.append(asset_info)
                except Exception as e:
                    print(f"⚠️ Failed to process {url}: {e}")

            # Save scene metadata
            metadata = {
                "scene_id": section_id,
                "title": title,
                "narration_text": narration,
                "duration_estimate": duration,
                "assets": downloaded_assets,
                "original_visuals_field": visuals,
                "references": refs,
            }
            metadata_path = section_dir / "metadata.json"
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2)

            organized_scenes.append({
                "scene_id": section_id,
                "title": title,
                "metadata_path": str(metadata_path),
                "assets": downloaded_assets,
            })

        # Build global manifest
        manifest = {
            "project_title": data.get("title", "Untitled Project"),
            "summary": data.get("summary", ""),
            "duration_minutes": data.get("duration_minutes", ""),
            "total_scenes": len(organized_scenes),
            "scenes": organized_scenes,
        }
        manifest_path = assets_root / "assets_manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        print(f"\n📦 Asset collection complete. Manifest saved at {manifest_path}")
        return manifest

    # -------------------- Helpers --------------------

    def _sanitize_json(self, raw: str) -> str:
        text = raw.strip()
        text = re.sub(r"```(?:json)?", "", text)
        text = re.sub(r"[*#`]", "", text)
        text = re.sub(r",\s*([\]}])", r"\1", text)
        text = re.sub(r"//.*", "", text)
        return text

    def _safe_json_parse(self, text: str) -> dict:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"(\{.*\})", text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except Exception:
                    pass
        return {}

    # -------------------- URL Handling --------------------

    def _handle_url(self, url: str, section_dir: Path) -> Dict[str, str]:
        if "youtube.com" in url or "youtu.be" in url:
            return self._download_youtube(url, section_dir)
        elif url.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
            return self._download_and_resize_image(url, section_dir)
        elif url.lower().endswith((".pdf",)):
            return self._download_generic(url, section_dir, "pdf")
        elif url.lower().endswith((".mp4", ".mov", ".avi", ".mkv", ".webm")):
            return self._download_generic(url, section_dir, "video")
        else:
            return {"url": url, "type": "link", "path": None}

    def _download_generic(self, url: str, section_dir: Path, asset_type: str) -> Dict[str, str]:
        filename = url.split("/")[-1].split("?")[0] or f"file_{hash(url)}"
        file_path = section_dir / filename
        try:
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            with open(file_path, "wb") as f:
                f.write(r.content)
            print(f"✅ Downloaded {asset_type}: {url} → {file_path}")
            return {"url": url, "type": asset_type, "path": str(file_path)}
        except requests.RequestException as e:
            print(f"⚠️ Failed to download {url}: {e}")
            return {"url": url, "type": asset_type, "path": None}

    # -------------------- Image Handling --------------------

    def _download_and_resize_image(self, url: str, section_dir: Path) -> Dict[str, str]:
        """Downloads an image and resizes it to the configured target size."""
        filename = url.split("/")[-1].split("?")[0] or f"image_{hash(url)}.jpg"
        original_path = section_dir / filename
        try:
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            with open(original_path, "wb") as f:
                f.write(r.content)
            print(f"✅ Downloaded image: {url}")

            resized_path = section_dir / f"resized_{original_path.stem}.jpg"
            with Image.open(original_path) as img:
                img = img.convert("RGB")
                img = img.resize(self.image_target_size, Image.LANCZOS)
                img.save(resized_path, "JPEG", quality=95)
            print(f"🖼️ Resized to {self.image_target_size}: {resized_path}")

            return {"url": url, "type": "image", "path": str(resized_path)}
        except (requests.RequestException, UnidentifiedImageError, OSError) as e:
            print(f"⚠️ Failed to process image {url}: {e}")
            return {"url": url, "type": "image", "path": None}

    # -------------------- YouTube Handling --------------------

    def _download_youtube(self, url: str, section_dir: Path) -> Dict[str, str]:
        if not YoutubeDL:
            print("⚠️ yt_dlp not installed; skipping YouTube.")
            return {"url": url, "type": "youtube", "path": None}

        ydl_opts = {
            "quiet": True,
            "outtmpl": str(section_dir / "%(title)s.%(ext)s"),
            "format": "best[ext=mp4]/best",
            "noplaylist": True,
            "writethumbnail": True,
        }
        with YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(url, download=True)
                file_path = ydl.prepare_filename(info)
                print(f"🎞️ Downloaded YouTube video: {url}")
                return {"url": url, "type": "youtube", "path": str(file_path)}
            except Exception as e:
                print(f"⚠️ YouTube download failed: {e}")
                return {"url": url, "type": "youtube", "path": None}




# --------------------------------------------------------------# 
# 4. Video Assembly Tool — v1.2.3
# --------------------------------------------------------------


class VideoAssemblyTool(BaseTool):
    """
    Sends scene-based video generation jobs to an external FastAPI service.
    It automatically extracts script sections, audio paths, and visuals
    from the local `assets_manifest.json` and scene metadata.
    """

    name: str = "Video Assembly Tool"
    description: str = (
        "Triggers asynchronous video generation via external FastAPI API. "
        "Automatically builds payload from collected media assets and script metadata."
    )

    api_base_url: str = "http://127.0.0.1:8000"  # Change to your server domain/IP

    def _run(self, assets_manifest_path: str, output_path: str) -> Dict[str, Any]:
        """
        Reads manifest + metadata, prepares payload, and submits job to the API.

        Args:
            assets_manifest_path (str): Path to assets_manifest.json
            output_path (str): Final video output path for API
        Returns:
            dict: API response with task_id and message
        """

        assets_manifest = self._load_json(assets_manifest_path)
        scenes = assets_manifest.get("scenes", [])
        if not scenes:
            raise ValueError("No scenes found in assets manifest.")

        script_sections, audio_paths, visual_assets = [], [], []

        for scene in scenes:
            meta_path = scene.get("metadata_path")
            if not meta_path or not os.path.exists(meta_path):
                continue

            meta = self._load_json(meta_path)

            # Clean / validate fields to handle messy inputs
            script = str(meta.get("narration_text", "")).strip()
            if script:
                # Remove weird artifacts like *, #, etc.
                script = script.replace("*", "").replace("#", "").replace("`", "")
            script_sections.append(script)

            # Try to infer matching audio/visual paths
            audio_guess = meta.get("audio_path")
            if not audio_guess:
                audio_guess = self._guess_audio_path(script, meta)
            audio_paths.append(audio_guess or "")

            # Use first valid visual asset
            visuals = [a.get("path") for a in meta.get("assets", []) if a.get("path")]
            visual_assets.append(visuals[0] if visuals else "")

        payload = {
            "script_sections": script_sections,
            "audio_paths": audio_paths,
            "visual_assets": visual_assets,
            "output_path": output_path,
        }

        print("\n🚀 Sending video generation job to API...")
        print(json.dumps(payload, indent=2))

        try:
            response = requests.post(f"{self.api_base_url}/create-video", json=payload, timeout=10)
            response.raise_for_status()
            data = response.json()
            print(f"✅ Video job submitted. Task ID: {data.get('task_id')}")
            print("ℹ️  The API will send email updates on progress and completion.")
            return data
        except requests.RequestException as e:
            print(f"❌ Failed to send video job: {e}")
            raise RuntimeError(f"API request failed: {e}")

    # ---------------- Internal Helpers ----------------

    def _load_json(self, path: str) -> Dict[str, Any]:
        """Loads and returns a JSON file, safely."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Failed to read {path}: {e}")
            return {}

    def _guess_audio_path(self, script_text: str, meta: Dict[str, Any]) -> Optional[str]:
        """
        Attempts to find an audio file matching this scene.
        e.g. 'scene_01_intro_hook' -> 'outputs/audio/scene_01_intro_hook.mp3'
        """
        scene_id = meta.get("scene_id")
        if not scene_id:
            return None
        audio_guess = Path("outputs/audio") / f"{scene_id}.mp3"
        return str(audio_guess) if audio_guess.exists() else None


# --------------------------------------------------------------
# 4. Initialize global tools (important!)
# --------------------------------------------------------------

tts_tool = TextToSpeechTool()
media_asset_collector_tool = MediaAssetCollectorTool()
video_tool1= VideoAssemblyTool()
video_tool= [video_tool1,media_asset_collector_tool]
media_tools = [web_search_tool, pdf_tool, duck_tool, google_tool,media_asset_collector_tool]
print("[TOOLS] ✅ Custom tools (ElevenLabs + MoviePy) loaded (v1.2.3)")
