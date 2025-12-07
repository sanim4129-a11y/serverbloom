# ==============================================================
# crewai_project/tools.py
# Custom tools integrations for CrewAI video content pipeline
# ==============================================================

from __future__ import annotations
import os
import time
from typing import List, Dict, Any, Optional, ClassVar, Tuple, Union
import requests
import json
import re
from pathlib import Path
from pydantic import Field
from crewai.tools import BaseTool
from PIL import Image, UnidentifiedImageError
import hashlib
import mimetypes
import tempfile
import shutil
import io
import struct
import base64
import logging
from pathlib import Path
from PIL import Image, UnidentifiedImageError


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


"""
MediaAssetCollectorTool — v2.1.0 (hardened parsing & safe asset handling)

Features:
- Robust JSON sanitization + tolerant parsing (regex, ast.literal_eval fallback)
- Schema normalization (accepts multiple shapes: `script`, `scenes`, top-level array)
- Defensive field normalization (visuals can be string or list; duration_seconds ↔ estimated_duration)
- Safe HTTP downloads with retries, timeouts, Content-Length checks, MIME checks
- Image validation/resizing with PIL (temp files, atomic writes)
- Filename sanitization & directory guards (no path traversal)
- Optional domain whitelist/blacklist hooks (easy to extend)
- Clear logging and per-scene error summaries
- Lightweight dependency on `pydantic` only for optional schema validations (tool works without it)
"""

# Optional: if pydantic is available we can create strict models (not required)
try:
    from pydantic import BaseModel, Field, ValidationError
except Exception:
    BaseModel = None
    Field = None
    ValidationError = Exception

# Optional: youtube downloader
try:
    from yt_dlp import YoutubeDL
except Exception:
    YoutubeDL = None

# -------------------- Configuration & Constants --------------------

DEFAULT_ASSETS_ROOT = "assets"
DEFAULT_IMAGE_SIZE = (1920, 1080)
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024  # 25 MB default cap per file
HTTP_TIMEOUT = 20  # seconds
HTTP_MAX_RETRIES = 2
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
ALLOWED_VIDEO_MIMES = {"video/mp4", "video/webm", "video/quicktime", "video/x-matroska"}
ALLOWED_PDF_MIMES = {"application/pdf"}

# Domain whitelist/blacklist hooks (empty = allow all)
DOMAIN_WHITELIST = set()  # e.g., {"i.imgur.com", "example.com"}
DOMAIN_BLACKLIST = set()  # e.g., {"malicious.example"}

# logging
logger = logging.getLogger("MediaAssetCollectorTool")
logger.setLevel(logging.INFO)
_handler = logging.StreamHandler()
_handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
if not logger.handlers:
    logger.addHandler(_handler)


# -------------------- Utility functions --------------------

def sanitize_filename(name: str, fallback_prefix: str = "file") -> str:
    """
    Return a safe filename (no traversal, normalized).
    """
    if not name:
        name = fallback_prefix
    # remove query strings
    name = name.split("?")[0]
    name = name.split("#")[0]
    # keep only safe characters
    name = re.sub(r"[^A-Za-z0-9._\-() ]+", "_", name)
    # reduce consecutive underscores
    name = re.sub(r"_+", "_", name).strip(" _.-")
    if not name:
        name = f"{fallback_prefix}_{int(time.time())}"
    return name


def guess_ext_from_mime(mime: str) -> str:
    return mimetypes.guess_extension(mime.split(";")[0]) or ""


def safe_write_bytes(target_path: Path, data_iter, mode: str = "wb"):
    """
    Write to a temp file then move atomically.
    data_iter yields bytes chunks.
    """
    target_path = Path(target_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=str(target_path.parent))
    os.close(fd)
    try:
        with open(tmp_path, mode) as f:
            for chunk in data_iter:
                f.write(chunk)
        shutil.move(tmp_path, str(target_path))
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def domain_from_url(url: str) -> Optional[str]:
    m = re.search(r"https?://([^/:]+)", url)
    if not m:
        return None
    return m.group(1).lower()


# -------------------- Parsing & Normalization --------------------

class InputNormalizer:
    """
    Normalize inconsistent JSON/text inputs into a predictable dict:
    {
      "title": str,
      "summary": str,
      "duration_minutes": Union[int,str],
      "script": [ {scene dict}, ... ]
    }
    """

    @staticmethod
    def sanitize_text(raw: str) -> str:
        if raw is None:
            return ""
        text = raw.strip()
        # remove common markdown fences and codeblocks
        text = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE)
        # remove backticks and stray bullets that commonly break JSON
        text = re.sub(r"^[>\-\*\s]+", "", text, flags=re.MULTILINE)
        # remove JavaScript comments
        text = re.sub(r"//.*", "", text)
        # repair trailing commas before ] or }
        text = re.sub(r",\s*([\]}])", r"\1", text)
        return text

    @staticmethod
    def tolerant_json_load(text: str) -> Union[dict, list, None]:
        """
        More robust JSON loader:
        - Strips BOMs and common wrappers
        - Attempts direct json.loads when text begins with { or [
        - Tries to extract the first JSON object/array with regex
        - Falls back to replacing single-quotes with double-quotes
        - Final fallback to ast.literal_eval
        """
        if not text:
            return None

        # basic sanitize first
        text = InputNormalizer.sanitize_text(text)

        # strip BOM and leading non-printable chars
        text = text.lstrip("\ufeff\x00\x1a")

        # attempt direct parse if it *looks* like JSON (starts with { or [)
        trimmed = text.lstrip()
        if trimmed.startswith("{") or trimmed.startswith("["):
            try:
                return json.loads(trimmed)
            except Exception:
                # fall through to other strategies
                pass

        # if text contains a wrapper like {"content": "..."} try to extract that quickly
        try:
            maybe_outer = json.loads(trimmed)
            if isinstance(maybe_outer, dict) and "content" in maybe_outer:
                inner = maybe_outer["content"]
                # attempt to parse inner content
                if isinstance(inner, str):
                    inner_parsed = InputNormalizer.tolerant_json_load(inner)
                    if inner_parsed is not None:
                        return inner_parsed
        except Exception:
            pass

        # extract first {...} or [...] block (greedy but limited)
        match = re.search(r"(\{(?:[^{}]|(?R))*\}|\[(?:[^\[\]]|(?R))*\])", text, flags=re.DOTALL)
        if match:
            candidate = match.group(1)
            try:
                return json.loads(candidate)
            except Exception:
                # try replacing single quotes -> double quotes for a forgiving parse
                candidate2 = candidate.replace("'", '"')
                try:
                    return json.loads(candidate2)
                except Exception:
                    pass

        # final fallback: ast.literal_eval (handles Python dict/list)
        try:
            import ast
            return ast.literal_eval(text)
        except Exception:
            return None
    
    @staticmethod
    def normalize_structure(parsed: Any) -> Dict[str, Any]:
        """
        Normalize the parsed object into canonical shape with `script` as list of scenes.
        Accepts:
         - root dict with keys: script / scenes / script_title / title
         - root list (assume it's scene list)
        """
        if parsed is None:
            return {}

        result: Dict[str, Any] = {
            "title": "",
            "summary": "",
            "duration_minutes": "",
            "script": []
        }

        if isinstance(parsed, list):
            # top-level array — treat as scenes
            result["script"] = parsed
            return result

        if not isinstance(parsed, dict):
            return result

        # possible top-level title keys
        result["title"] = parsed.get("script_title") or parsed.get("title") or parsed.get("name") or result["title"]
        result["summary"] = parsed.get("summary") or parsed.get("description") or result["summary"]
        result["duration_minutes"] = parsed.get("duration_minutes") or parsed.get("total_duration_minutes") or parsed.get("duration_minutes") or result["duration_minutes"]

        # find scenes
        if "script" in parsed and isinstance(parsed["script"], (list,)):
            result["script"] = parsed["script"]
        elif "scenes" in parsed and isinstance(parsed["scenes"], (list,)):
            result["script"] = parsed["scenes"]
        else:
            # maybe it's an object where top-level keys are section arrays like "content" etc.
            # fallback: look for any list-of-dicts value
            for v in parsed.values():
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    result["script"] = v
                    break

        return result

    @staticmethod
    def normalize_scene_fields(scene: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ensure scene dict includes canonical keys:
           - id / scene_id
           - section_title / title
           - narration / text
           - visuals -> list
           - references -> list
           - duration_seconds / estimated_duration -> estimated_duration (seconds)
        """
        s = dict(scene)  # copy

        # id
        s_id = s.get("id") or s.get("scene_id") or s.get("section_id") or None
        if s_id is None:
            # create deterministic id from title + hash
            title = s.get("title") or s.get("section_title") or ""
            s_id = sanitize_filename(title or f"scene_{hashlib.md5(json.dumps(s, sort_keys=True).encode()).hexdigest()[:6]}")
        s["scene_id"] = str(s_id)

        # title
        s["title"] = s.get("section_title") or s.get("title") or s.get("scene_title") or ""

        # narration / text
        s["narration"] = s.get("narration") or s.get("text") or s.get("body") or ""

        # duration
        dur = s.get("duration_seconds") or s.get("estimated_duration") or s.get("duration") or None
        # normalize to seconds int if possible
        try:
            if isinstance(dur, str) and dur.isdigit():
                dur = int(dur)
            elif isinstance(dur, (int, float)):
                dur = int(dur)
        except Exception:
            dur = None
        s["estimated_duration"] = dur or 5

        # references
        refs = s.get("references") or s.get("refs") or s.get("supporting_content", {}).get("references") if isinstance(s.get("supporting_content"), dict) else None
        if refs is None:
            refs = []
        if isinstance(refs, str):
            refs = [refs]
        s["references"] = refs

        # visuals: can be string or list. If string, attempt to split by newlines or parse embedded JSON
        visuals = s.get("visuals") or s.get("suggested_visuals") or s.get("supporting_content", {}).get("suggested_media") if isinstance(s.get("supporting_content"), dict) else None
        if visuals is None:
            visuals = []
        if isinstance(visuals, str):
            # If visuals is a large string of "time: description" lines, split
            lines = [ln.strip() for ln in visuals.splitlines() if ln.strip()]
            # try to parse lines prefixed like "0-3s:" or "0:00" or "time_cue"
            parsed_lines = []
            for ln in lines:
                parsed_lines.append({"description": ln})
            visuals = parsed_lines
        elif isinstance(visuals, list):
            # ensure each element is a dict or string
            normalized_list = []
            for v in visuals:
                if isinstance(v, str):
                    normalized_list.append({"description": v})
                elif isinstance(v, dict):
                    # keep common keys
                    normalized_list.append(v)
                else:
                    normalized_list.append({"description": str(v)})
            visuals = normalized_list
        else:
            visuals = [{"description": str(visuals)}]

        s["visuals"] = visuals

        # supporting_content.facts -> facts
        facts = []
        sc = s.get("supporting_content", {})
        if isinstance(sc, dict):
            facts = sc.get("facts") or []
        if isinstance(facts, str):
            facts = [facts]
        s["facts"] = facts

        return s


# -------------------- Main Tool --------------------

class MediaAssetCollectorTool:
    name: str = "Media Asset Collector (Hardened)"
    description: str = "Downloads and normalizes visual assets for scenes. Safe-by-default behavior."

    def __init__(
        self,
        assets_root: Union[str, Path] = DEFAULT_ASSETS_ROOT,
        image_target_size: Tuple[int, int] = DEFAULT_IMAGE_SIZE,
        max_download_bytes: int = MAX_DOWNLOAD_BYTES,
    ):
        self.assets_root = Path(assets_root)
        self.image_target_size = image_target_size
        self.max_download_bytes = max_download_bytes
        # requests session w/ retries
        self._session = requests.Session()
        adapter = requests.adapters.HTTPAdapter(max_retries=HTTP_MAX_RETRIES)
        self._session.mount("http://", adapter)
        self._session.mount("https://", adapter)

    def _safe_parse_input(self, research_output: str) -> Dict[str, Any]:
        parsed = InputNormalizer.tolerant_json_load(research_output)
        if parsed is None:
            # If the user passed a wrapper like {"content": " ... "} try to extract "content"
            try:
                outer = json.loads(research_output)
                if isinstance(outer, dict) and "content" in outer:
                    parsed = InputNormalizer.tolerant_json_load(outer["content"])
            except Exception:
                parsed = None
        normalized = InputNormalizer.normalize_structure(parsed)
        # normalize each scene
        normalized_script = []
        for scene in normalized.get("script", []):
            try:
                normalized_script.append(InputNormalizer.normalize_scene_fields(scene))
            except Exception as e:
                logger.warning("Failed to normalize scene: %s", e)
        normalized["script"] = normalized_script
        return normalized

    def _is_domain_allowed(self, url: str) -> bool:
        dom = domain_from_url(url)
        if not dom:
            return False
        if DOMAIN_WHITELIST and dom not in DOMAIN_WHITELIST:
            return False
        if dom in DOMAIN_BLACKLIST:
            return False
        return True

    # -------------------- Download helpers --------------------

    def _streamed_get(self, url: str):
        """
        Stream GET with size cap and timeout. Yields byte chunks.
        Raises requests.RequestException on HTTP failure, ValueError on size over cap.
        """
        headers = {"User-Agent": "MediaAssetCollector/1.0 (+https://example.org)"}
        r = self._session.get(url, timeout=HTTP_TIMEOUT, stream=True, headers=headers)
        r.raise_for_status()
        # content-length check
        content_length = r.headers.get("Content-Length")
        if content_length:
            try:
                if int(content_length) > self.max_download_bytes:
                    raise ValueError(f"Content too large: {content_length} bytes")
            except Exception:
                pass
        total_read = 0
        for chunk in r.iter_content(chunk_size=8192):
            if not chunk:
                continue
            total_read += len(chunk)
            if total_read > self.max_download_bytes:
                r.close()
                raise ValueError("Download exceeded max allowed bytes")
            yield chunk, r.headers.get("Content-Type", "")
        return

    def _download_generic(self, url: str, section_dir: Path, asset_type_hint: str) -> Dict[str, Any]:
        """
        Download a generic asset with safety checks. Returns metadata dict.
        """
        meta = {"url": url, "type": asset_type_hint, "path": None, "filename": None, "error": None}
        if not self._is_domain_allowed(url):
            meta["error"] = "domain_blocked_or_not_allowed"
            logger.warning("Blocked domain for URL: %s", url)
            return meta

        # sanitize filename
        raw_name = url.split("/")[-1].split("?")[0]
        safe_name = sanitize_filename(raw_name or None, fallback_prefix="download")
        target_path = section_dir / safe_name
        meta["filename"] = safe_name

        try:
            # stream and write
            data_iter = (chunk for chunk, _ in self._streamed_get(url))
            # write to temp then move
            safe_write_bytes(target_path, data_iter)
            meta["path"] = str(target_path)
            logger.info("Downloaded %s → %s", url, target_path)
            return meta
        except requests.RequestException as e:
            meta["error"] = f"http_error:{e}"
            logger.warning("HTTP error downloading %s: %s", url, e)
        except ValueError as e:
            meta["error"] = f"size_error:{e}"
            logger.warning("Size error for %s: %s", url, e)
        except Exception as e:
            meta["error"] = f"other_error:{e}"
            logger.warning("Other error for %s: %s", url, e)
        return meta

    def _download_and_resize_image(self, url: str, section_dir: Path) -> Dict[str, Any]:
        meta = {"url": url, "type": "image", "path": None, "filename": None, "error": None}
        if not self._is_domain_allowed(url):
            meta["error"] = "domain_blocked_or_not_allowed"
            logger.warning("Blocked domain for URL: %s", url)
            return meta

        # prepare filename
        raw_name = url.split("/")[-1].split("?")[0]
        safe_name = sanitize_filename(raw_name or None, fallback_prefix="image") 
        original_path = section_dir / safe_name
        resized_name = f"resized_{Path(safe_name).stem}.jpg"
        resized_path = section_dir / resized_name
        meta["filename"] = safe_name

        try:
            # stream and save bytes
            # we need to also capture the content-type from headers; our streamed_get yields it per chunk but we can't rely on that easily
            headers = {"User-Agent": "MediaAssetCollector/1.0 (+https://example.org)"}
            r = self._session.get(url, timeout=HTTP_TIMEOUT, stream=True, headers=headers)
            r.raise_for_status()
            content_type = r.headers.get("Content-Type", "").split(";")[0]
            # If Content-Length header too big, abort early
            cl = r.headers.get("Content-Length")
            if cl and int(cl) > self.max_download_bytes:
                raise ValueError("Content-length too large")

            # Read into temp file while enforcing max bytes
            total_read = 0
            fd, tmp_path = tempfile.mkstemp(dir=str(section_dir))
            os.close(fd)
            with open(tmp_path, "wb") as tmpf:
                for chunk in r.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    total_read += len(chunk)
                    if total_read > self.max_download_bytes:
                        raise ValueError("Exceeded max download bytes")
                    tmpf.write(chunk)
            # Validate image with PIL
            try:
                with Image.open(tmp_path) as img:
                    img.verify()  # verify integrity (may mark file as unusable for reopen)
                # reopen and convert/resize
                with Image.open(tmp_path) as img:
                    img = img.convert("RGB")
                    img = img.resize(self.image_target_size, Image.LANCZOS)
                    img.save(resized_path, "JPEG", quality=95)
            except UnidentifiedImageError as e:
                raise UnidentifiedImageError(f"Image unreadable: {e}")
            finally:
                # remove temp
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

            meta["path"] = str(resized_path)
            logger.info("Downloaded & resized image: %s → %s", url, resized_path)
            return meta
        except requests.RequestException as e:
            meta["error"] = f"http_error:{e}"
            logger.warning("HTTP error downloading image %s: %s", url, e)
        except ValueError as e:
            meta["error"] = f"size_error:{e}"
            logger.warning("Size/validation error for image %s: %s", url, e)
        except UnidentifiedImageError as e:
            meta["error"] = f"image_error:{e}"
            logger.warning("PIL could not identify image %s: %s", url, e)
        except Exception as e:
            meta["error"] = f"other_error:{e}"
            logger.warning("Unexpected error downloading/resizing %s: %s", url, e)

        return meta

    def _download_youtube(self, url: str, section_dir: Path) -> Dict[str, Any]:
        meta = {"url": url, "type": "youtube", "path": None, "filename": None, "error": None}
        if not YoutubeDL:
            meta["error"] = "yt_dlp_not_installed"
            logger.warning("yt_dlp not installed; skipping YouTube.")
            return meta
        if not self._is_domain_allowed(url):
            meta["error"] = "domain_blocked_or_not_allowed"
            return meta

        ydl_opts = {
            "quiet": True,
            "outtmpl": str(section_dir / "%(title)s.%(ext)s"),
            "format": "best[ext=mp4]/best",
            "noplaylist": True,
            "writethumbnail": True,
        }
        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                filepath = ydl.prepare_filename(info)
                meta["path"] = str(filepath)
                meta["filename"] = os.path.basename(filepath)
                logger.info("Downloaded YouTube: %s -> %s", url, filepath)
                return meta
        except Exception as e:
            meta["error"] = f"youtube_error:{e}"
            logger.warning("YouTube download failed: %s", e)
            return meta

    def _handle_url(self, url: str, section_dir: Path) -> Dict[str, Any]:
        """
        Central dispatch for URLs. Determines type and calls appropriate downloader.
        """
        if not url or not isinstance(url, str):
            return {"url": url, "type": "invalid", "path": None, "error": "invalid_url"}

        url = url.strip()
        # quick domain check
        if not self._is_domain_allowed(url):
            return {"url": url, "type": "link", "path": None, "error": "domain_not_allowed"}

        lower = url.lower()
        if "youtube.com" in lower or "youtu.be" in lower:
            return self._download_youtube(url, section_dir)
        # extension-based checks
        path_lower = Path(url.split("?")[0]).suffix.lower()
        if path_lower in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff"}:
            return self._download_and_resize_image(url, section_dir)
        if path_lower in {".pdf"}:
            return self._download_generic(url, section_dir, "pdf")
        if path_lower in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
            return self._download_generic(url, section_dir, "video")
        # fallback: try HEAD to determine content-type, else return link
        try:
            head = self._session.head(url, timeout=HTTP_TIMEOUT, allow_redirects=True)
            ctype = head.headers.get("Content-Type", "")
            if any(m in ctype for m in ("image/",)):
                return self._download_and_resize_image(url, section_dir)
            if any(m in ctype for m in ("video/",)):
                return self._download_generic(url, section_dir, "video")
            if "pdf" in ctype:
                return self._download_generic(url, section_dir, "pdf")
        except Exception:
            # ignore HEAD errors, continue as link
            pass
        # default: return as link (no download)
        return {"url": url, "type": "link", "path": None}

    # -------------------- Public run method --------------------

    def _run(self, research_output: str) -> Dict[str, Any]:
        """
        Main entry point — parse the research_output, normalize scenes, download assets,
        write per-scene metadata, and write a manifest.
        Returns the manifest dict.
        """
        parsed = self._safe_parse_input(research_output)
        if not parsed or not parsed.get("script"):
            raise ValueError("Invalid or empty media research output.")

        self.assets_root.mkdir(parents=True, exist_ok=True)
        organized_scenes = []
        url_pattern = re.compile(r"(https?://[^\s)\"'>]+)", re.IGNORECASE)

        for idx, scene in enumerate(parsed["script"], start=1):
            scene_id = scene.get("scene_id") or f"scene_{idx:02d}"
            section_dir = self.assets_root / sanitize_filename(scene_id)
            section_dir.mkdir(parents=True, exist_ok=True)

            # collect candidate urls from visuals + references + narration (rare)
            visuals_field = scene.get("visuals", []) or []
            refs_field = scene.get("references", []) or []
            candidates_text = json.dumps(visuals_field + refs_field + [scene.get("narration", "")])
            urls = list(dict.fromkeys(url_pattern.findall(candidates_text)))  # unique, preserve order

            downloaded_assets = []
            errors = []

            for url in urls:
                try:
                    asset_info = self._handle_url(url, section_dir)
                    downloaded_assets.append(asset_info)
                    if asset_info.get("error"):
                        errors.append({"url": url, "error": asset_info.get("error")})
                except Exception as e:
                    logger.warning("Failed to process url %s: %s", url, e)
                    errors.append({"url": url, "error": str(e)})

            # Save scene metadata safely
            metadata = {
                "scene_id": scene_id,
                "title": scene.get("title", ""),
                "narration_text": scene.get("narration", ""),
                "duration_estimate_seconds": scene.get("estimated_duration", 5),
                "assets": downloaded_assets,
                "original_visuals_field": visuals_field,
                "references": refs_field,
                "facts": scene.get("facts", []),
                "errors": errors,
            }
            metadata_path = section_dir / "metadata.json"
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)

            organized_scenes.append({
                "scene_id": scene_id,
                "title": scene.get("title", ""),
                "metadata_path": str(metadata_path),
                "assets": downloaded_assets,
            })

        manifest = {
            "project_title": parsed.get("title") or "Untitled Project",
            "summary": parsed.get("summary", ""),
            "duration_minutes": parsed.get("duration_minutes", ""),
            "total_scenes": len(organized_scenes),
            "scenes": organized_scenes,
        }
        manifest_path = self.assets_root / "assets_manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)

        logger.info("Asset collection complete. Manifest saved at %s", manifest_path)
        return manifest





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

    api_base_url: str = "13000"  # Change to your server domain/IP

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

        for scene in scenes:http://83.229.84.204:13000:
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
