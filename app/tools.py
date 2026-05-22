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
import wave
from pathlib import Path

import yaml
from google import genai
from google.genai import types

if os.getenv("INTEGRATION_TEST") == "TRUE" or os.getenv("MOCK_LLM") == "TRUE":
    class MockPart:
        def __init__(self, data):
            self.inline_data = MockInlineData(data)

    class MockInlineData:
        def __init__(self, data):
            self.mime_type = "audio/wav"
            self.data = data

    class MockContent:
        def __init__(self, data):
            self.parts = [MockPart(data)]

    class MockCandidate:
        def __init__(self, data):
            self.content = MockContent(data)

    class MockResponse:
        def __init__(self, data):
            self.candidates = [MockCandidate(data)]

    class MockModels:
        def generate_content(self, model, contents, config=None):
            return MockResponse(b'\x00' * 48000)

    class MockClient:
        def __init__(self, *args, **kwargs):
            self.models = MockModels()

    genai.Client = MockClient

from moviepy import (
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    TextClip,
    concatenate_videoclips,
)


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
        with open(script_path, encoding="utf-8") as f:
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
            "error": f"Failed to load script: {e!s}"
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

    for idx, (label, text) in enumerate(zip(labels, texts, strict=True)):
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
                    "error": f"Failed to synthesize voiceover for label '{label}' after Gemini TTS and macOS 'say' fallback. Gemini error: {error_msg}. Fallback error: {fallback_err!s}"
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
                    "error": f"Failed to write WAV file for '{label}': {e!s}"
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

def generate_scene_images(script_path=None):
    """
    Validates if the scene images exist in out/05_images/ or attempts to generate them.
    Writes out/05_images/manifest.md summarizing the output.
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
        with open(script_path, encoding="utf-8") as f:
            script_data = yaml.safe_load(f)

        if not script_data or "scenes" not in script_data:
            return {
                "status": "error",
                "error": "Invalid script YAML: missing 'scenes' section."
            }

        output_dir = project_root / "out" / "05_images"
        output_dir.mkdir(parents=True, exist_ok=True)

        manifest_path = output_dir / "manifest.md"

        scenes = script_data["scenes"]
        images_info = []

        for idx, scene in enumerate(scenes):
            label = scene["label"]
            image_prompt = scene.get("image_prompt", "")
            safe_label = "".join([c if c.isalnum() or c in "-_" else "_" for c in label])
            filename = f"{idx+1:02d}_{safe_label}.png"
            filepath = output_dir / filename

            if not filepath.exists():
                return {
                    "status": "error",
                    "error": f"Required image file {filename} is missing from {output_dir.resolve()}. Please pre-generate it."
                }

            images_info.append({
                "index": f"{idx+1:02d}",
                "label": label,
                "path": str(filepath.relative_to(project_root)),
                "prompt": image_prompt,
                "dimensions": "1080x1920"
            })

        # Write manifest.md
        manifest_lines = [
            "# Image Generation Manifest\n",
            "| Scene Number | Scene Label | Image File Path | Image Prompt | Dimensions |",
            "|---|---|---|---|---|",
        ]
        for info in images_info:
            manifest_lines.append(
                f"| {info['index']} | {info['label']} | {info['path']} | {info['prompt']} | {info['dimensions']} |"
            )

        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write("\n".join(manifest_lines) + "\n")

        return {
            "status": "success",
            "output_dir": str(output_dir.relative_to(project_root)),
            "manifest": str(manifest_path.relative_to(project_root)),
            "images": images_info
        }

    except Exception as e:
        return {
            "status": "error",
            "error": f"Failed to generate/validate images: {e!s}"
        }

def build_video(script_path=None, fps=30, subtitles=True, subtitle_font_size=32, subtitle_words_per_chunk=8):
    """
    Composite per-scene (image, voice-over WAV) pairs into a single MP4 with burned-in subtitles.
    Outputs to out/06_video/final.mp4.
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
        with open(script_path, encoding="utf-8") as f:
            script_data = yaml.safe_load(f)

        if not script_data or "scenes" not in script_data:
            return {
                "status": "error",
                "error": "Invalid script YAML: missing 'scenes' section."
            }

        output_dir = project_root / "out" / "06_video"
        output_dir.mkdir(parents=True, exist_ok=True)

        voiceover_dir = project_root / "out" / "04_voiceover"
        images_dir = project_root / "out" / "05_images"
        final_mp4_path = output_dir / "final.mp4"
        manifest_path = output_dir / "manifest.md"

        font = os.getenv("SUBTITLE_FONT", "Arial")

        scenes = script_data["scenes"]
        clips = []
        scene_details = []

        for idx, scene in enumerate(scenes):
            label = scene["label"]
            voice_over_text = scene.get("voice_over_text", "")
            safe_label = "".join([c if c.isalnum() or c in "-_" else "_" for c in label])

            # Find matching WAV and PNG files
            wav_filename = f"{idx+1:02d}_{safe_label}.wav"
            wav_path = voiceover_dir / wav_filename
            png_filename = f"{idx+1:02d}_{safe_label}.png"
            png_path = images_dir / png_filename

            if not wav_path.exists():
                return {
                    "status": "error",
                    "error": f"Voice-over audio file not found: {wav_path.resolve()}"
                }
            if not png_path.exists():
                return {
                    "status": "error",
                    "error": f"Scene image file not found: {png_path.resolve()}"
                }

            # Load audio file to determine duration
            audio_clip = AudioFileClip(str(wav_path))
            duration = audio_clip.duration

            # Create base ImageClip (resized to fit width 1080, centered on 1080x1920)
            img_clip = ImageClip(str(png_path)).resized(width=1080).with_position(("center", "center")).with_duration(duration)

            scene_elements = [img_clip]

            # Generate subtitles if requested
            if subtitles and voice_over_text:
                words = voice_over_text.split()
                if words:
                    # Split into sentences based on punctuation, then chunk by subtitle_words_per_chunk
                    sentences = []
                    current = []
                    for w in words:
                        current.append(w)
                        if w.endswith(('.', '!', '?', ',')):
                            sentences.append(" ".join(current))
                            current = []
                    if current:
                        sentences.append(" ".join(current))

                    chunks = []
                    for sentence in sentences:
                        s_words = sentence.split()
                        if not s_words:
                            continue
                        for i in range(0, len(s_words), subtitle_words_per_chunk):
                            chunks.append(" ".join(s_words[i:i+subtitle_words_per_chunk]))

                    if chunks:
                        total_chars = sum(len(c) for c in chunks)
                        if total_chars == 0:
                            total_chars = 1

                        durations = [duration * (len(c) / total_chars) for c in chunks]
                        # Normalize last duration so sum matches scene duration exactly
                        durations[-1] = duration - sum(durations[:-1])

                        current_time = 0.0
                        for c_idx, chunk in enumerate(chunks):
                            chunk_dur = durations[c_idx]

                            shadow = (TextClip(
                                text=chunk,
                                font=font,
                                font_size=subtitle_font_size,
                                color="black",
                                method="caption",
                                size=(900, None),
                                text_align="center"
                            )
                            .with_start(current_time)
                            .with_duration(chunk_dur)
                            .with_position((92, 1602)))

                            main = (TextClip(
                                text=chunk,
                                font=font,
                                font_size=subtitle_font_size,
                                color="white",
                                stroke_color="black",
                                stroke_width=2,
                                method="caption",
                                size=(900, None),
                                text_align="center"
                            )
                            .with_start(current_time)
                            .with_duration(chunk_dur)
                            .with_position((90, 1600)))

                            scene_elements.extend([shadow, main])
                            current_time += chunk_dur

            # Combine elements for the scene
            scene_clip = CompositeVideoClip(scene_elements, size=(1080, 1920)).with_audio(audio_clip)
            clips.append(scene_clip)

            scene_details.append({
                "index": f"{idx+1:02d}",
                "label": label,
                "duration": f"{duration:.2f}s",
                "image": str(png_path.relative_to(project_root)),
                "audio": str(wav_path.relative_to(project_root)),
                "text": voice_over_text
            })

        # Concatenate all scenes
        final_clip = concatenate_videoclips(clips, method="compose")
        total_duration = final_clip.duration

        # Write final MP4
        final_clip.write_videofile(
            str(final_mp4_path),
            fps=fps,
            codec="libx264",
            audio_codec="aac",
            temp_audiofile=str(output_dir / "temp-audio.m4a"),
            remove_temp=True
        )

        # Close all clips
        final_clip.close()
        for c in clips:
            c.close()

        # Write manifest.md
        manifest_lines = [
            "# Render Manifest\n",
            f"- **Output Path:** {final_mp4_path.relative_to(project_root)}",
            f"- **Total Duration:** {total_duration:.2f}s",
            f"- **FPS:** {fps}",
            f"- **Subtitles:** {'Enabled' if subtitles else 'Disabled'}\n",
            "| Scene Number | Scene Label | Duration | Image Path | Audio Path | Subtitle Text |",
            "|---|---|---|---|---|---|",
        ]
        for detail in scene_details:
            manifest_lines.append(
                f"| {detail['index']} | {detail['label']} | {detail['duration']} | {detail['image']} | {detail['audio']} | {detail['text']} |"
            )

        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write("\n".join(manifest_lines) + "\n")

        return {
            "status": "success",
            "output_path": str(final_mp4_path.relative_to(project_root)),
            "manifest_path": str(manifest_path.relative_to(project_root)),
            "duration_seconds": total_duration,
            "fps": fps,
            "subtitles_enabled": subtitles,
            "scenes": scene_details
        }

    except Exception as e:
        return {
            "status": "error",
            "error": f"Failed to build video: {e!s}"
        }
