# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import time
import yaml
import wave
from pathlib import Path
from google import genai
from google.genai import types

def load_script_voiceover(script_path=None):
    """
    Reads the script YAML file and returns parallel arrays of scene labels and voice-over texts,
    along with the story title and total scene count.
    """
    project_root = Path(__file__).parent.parent
    if script_path is None:
        script_path = project_root / "out" / "03_script" / "script.yaml"
    else:
        script_path = Path(script_path)

    if not script_path.exists():
        return {
            "status": "error",
            "error": f"Script file not found at {script_path.resolve()}"
        }

    try:
        with open(script_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if not data or "scenes" not in data:
            return {
                "status": "error",
                "error": "Invalid script YAML: missing 'scenes' section."
            }

        title = data.get("judul", "Untitled Dracin")
        labels = []
        texts = []

        for scene in data["scenes"]:
            if "label" not in scene or "voice_over_text" not in scene:
                return {
                    "status": "error",
                    "error": "Invalid script YAML: scene missing 'label' or 'voice_over_text'."
                }
            labels.append(scene["label"])
            texts.append(scene["voice_over_text"])

        return {
            "status": "success",
            "title": title,
            "count": len(labels),
            "labels": labels,
            "texts": texts
        }
    except Exception as e:
        return {
            "status": "error",
            "error": f"Failed to load script: {str(e)}"
        }

def synthesize_voiceover(labels, texts, voice_name):
    """
    Synthesizes speech for each segment using gemini-2.5-flash-preview-tts.
    Prepends speed/style instruction, throttles requests, and writes to WAV.
    """
    if len(labels) != len(texts):
        return {
            "status": "error",
            "error": f"Parallel arrays length mismatch: labels ({len(labels)}) vs texts ({len(texts)})"
        }

    # Initialize Gemini client
    client = genai.Client()

    project_root = Path(__file__).parent.parent
    output_dir = project_root / "out" / "04_voiceover"
    output_dir.mkdir(parents=True, exist_ok=True)

    tts_min_interval = float(os.getenv("TTS_MIN_INTERVAL_SECONDS", "5"))
    files_info = []

    for idx, (label, text) in enumerate(zip(labels, texts)):
        # Apply standard dramatic dracin fast-paced narrator speed prefix
        contents = f"Bicaralah dengan cepat, ekspresif, dan dramatis seperti narator dracin: {text}"
        
        # Safe filename formatting, 1-indexed scene sequence
        safe_label = "".join([c if c.isalnum() or c in "-_" else "_" for c in label])
        filename = f"{idx+1:02d}_{safe_label}.wav"
        filepath = output_dir / filename

        # Throttling and retry logic
        max_retries = 5
        backoff = 2
        success = False
        response = None
        error_msg = ""

        for attempt in range(max_retries):
            try:
                # Add delay between calls to respect quota limits
                if idx > 0 and attempt == 0:
                    time.sleep(tts_min_interval)

                response = client.models.generate_content(
                    model='gemini-2.5-flash-preview-tts',
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                    voice_name=voice_name
                                )
                            )
                        )
                    )
                )
                success = True
                break
            except Exception as e:
                error_msg = str(e)
                # Exponential backoff on retry
                sleep_time = backoff ** attempt
                print(f"TTS Synthesis attempt {attempt+1} failed for '{label}': {error_msg}. Retrying in {sleep_time}s...")
                time.sleep(sleep_time)

        if not success:
            print(f"Gemini TTS failed for '{label}'. Falling back to local macOS 'say' command...")
            try:
                import subprocess
                subprocess.run(
                    ["say", "-o", str(filepath), "--data-format=LEI16@24000", "-v", "Damayanti", text],
                    check=True
                )
                if filepath.exists():
                    file_size = filepath.stat().st_size
                    audio_bytes = bytes(file_size)
                else:
                    raise FileNotFoundError(f"Output file {filepath} was not created by 'say' command.")
            except Exception as fallback_err:
                return {
                    "status": "error",
                    "error": f"Failed to synthesize voiceover for label '{label}' after Gemini TTS and macOS 'say' fallback. Gemini error: {error_msg}. Fallback error: {str(fallback_err)}"
                }

        if success and response is not None:
            # Extract audio bytes
            audio_bytes = None
            for part in response.candidates[0].content.parts:
                if part.inline_data and part.inline_data.mime_type.startswith("audio/"):
                    audio_bytes = part.inline_data.data
                    break

            if not audio_bytes:
                return {
                    "status": "error",
                    "error": f"No audio bytes returned in candidate content parts for label '{label}'"
                }

            # Save PCM bytes as a 24 kHz mono WAV file
            try:
                with wave.open(str(filepath), 'wb') as wav_file:
                    wav_file.setnchannels(1)       # Mono
                    wav_file.setsampwidth(2)      # 16-bit PCM (L16)
                    wav_file.setframerate(24000)   # 24kHz
                    wav_file.writeframes(audio_bytes)
            except Exception as e:
                return {
                    "status": "error",
                    "error": f"Failed to write WAV file for '{label}': {str(e)}"
                }

        files_info.append({
            "label": label,
            "text": text,
            "path": str(filepath.relative_to(project_root)),
            "bytes": len(audio_bytes)
        })

    return {
        "status": "success",
        "voice_name": voice_name,
        "output_dir": str(output_dir.relative_to(project_root)),
        "files": files_info
    }
