# ruff: noqa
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

import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

from google.adk.agents import Agent, SequentialAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

import os
from dotenv import load_dotenv

from app.persistence import save_state_to_md
from app.tools import load_script_voiceover, synthesize_voiceover, generate_scene_images, build_video
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

load_dotenv()

# Mock Gemini model for integration tests to bypass API calls and avoid 429 quota errors
if os.getenv("INTEGRATION_TEST") == "TRUE" or os.getenv("MOCK_LLM") == "TRUE":
    from google.adk.models import Gemini as ModelsGemini
    from google.adk.models.google_llm import Gemini as GoogleGemini
    from google.adk.models.llm_response import LlmResponse
    from google.genai import types

    async def mock_generate_content_async(self, llm_request, stream=False):
        system_instruction = ""
        if llm_request.config and llm_request.config.system_instruction:
            inst = llm_request.config.system_instruction
            if hasattr(inst, "parts") and inst.parts:
                system_instruction = inst.parts[0].text or ""
            elif isinstance(inst, str):
                system_instruction = inst

        if not system_instruction and hasattr(self, "instruction"):
            system_instruction = self.instruction or ""

        agent_name = getattr(self, "name", "") or ""

        if "5 variasi" in system_instruction or "ideation_agent" in agent_name:
            mock_text = """1. **Judul**: Sopir Ojek Online yang Ternyata Pewaris Tahta
   **Premis**: Seorang CEO menyamar menjadi sopir ojol untuk mencari cinta sejati dan bertemu wanita sederhana.
   **Penyamaran**: Sopir Ojol
   **Konflik / hambatan**: Ibu si wanita menolak hubungan karena menganggap si pria miskin.
   **Cara identitas terbongkar**: Panggilan telepon dari direksi saat kencan.
   **Hook 3 detik**: "Kamu pikir cinta bisa buat kita makan?"

2. **Judul**: Montir Bengkel Ganteng Sang Miliarder
   **Premis**: Pewaris konglomerat menyamar sebagai montir magang di bengkel kecil.
   **Penyamaran**: Montir Magang
   **Konflik / hambatan**: Bengkel akan digusur oleh developer arogan.
   **Cara identitas terbongkar**: Si pria menyelamatkan wanita dari developer arogan yang ternyata anak buahnya.
   **Hook 3 detik**: "Jangan sentuh bengkel ini atau kamu saya pecat!"

3. **Judul**: Satpam Kantor yang Romantis
   **Premis**: CEO menyamar jadi satpam lobby di perusahaannya sendiri.
   **Penyamaran**: Satpam Lobby
   **Konflik / hambatan**: Rekan kerja wanita meremehkannya.
   **Cara identitas terbongkar**: Sopir pribadi mewah menjemput si pria dengan hormat di depan si wanita.
   **Hook 3 detik**: "Satpam biasa tidak punya hak mencintaimu."

4. **Judul**: Kurir Paket Pembawa Cinta
   **Premis**: CEO menyamar sebagai kurir paket untuk mengamati operasional lapangan.
   **Penyamaran**: Kurir Paket
   **Konflik / hambatan**: Mantan pacar wanita kembali untuk menghina mereka.
   **Cara identitas terbongkar**: Wawancara TV langsung menyiarkan wajah si pria sebagai CEO.
   **Hook 3 detik**: "Paket untuk hati Anda sudah tiba."

5. **Judul**: Pelayan Warung Makan Rahasia
   **Premis**: CEO menyamar sebagai pelayan di warung makan pinggir jalan milik keluarganya sendiri.
   **Penyamaran**: Pelayan Warung
   **Konflik / hambatan**: Mantan tunangan kaya si CEO tiba-tiba merusak kencan mereka.
   **Cara identitas terbongkar**: Mantan tunangan kaya merusak kencan mereka di warung makan.
   **Hook 3 detik**: "Pergi dari sini, dia milikku!"
"""
        elif "video-critic" in system_instruction or "critic_agent" in agent_name:
            mock_text = """| Ide | Judul | Kilig / Emotional Pull | Hook Strength | Reveal Payoff | Total |
|---|---|---|---|---|---|
| Ide 1 | Sopir Ojek Online yang Ternyata Pewaris Tahta | 8 | 9 | 8 | 25 |
| Ide 2 | Montir Bengkel Ganteng Sang Miliarder | 9 | 8 | 9 | 26 |
| Ide 3 | Satpam Kantor yang Romantis | 7 | 8 | 7 | 22 |
| Ide 4 | Kurir Paket Pembawa Cinta | 8 | 7 | 8 | 23 |
| Ide 5 | Pelayan Warung Makan Rahasia | 7 | 7 | 7 | 21 |

Pemenang: Ide 2

**Judul**: Montir Bengkel Ganteng Sang Miliarder
**Premis**: Pewaris konglomerat menyamar sebagai montir magang di bengkel kecil.
**Penyamaran**: Montir Magang
**Konflik / hambatan**: Bengkel akan digusur oleh developer arogan.
**Cara identitas terbongkar**: Si pria menyelamatkan wanita dari developer arogan yang ternyata anak buahnya.
**Hook 3 detik**: "Jangan sentuh bengkel ini atau kamu saya pecat!"
**Alasan menang**: Ide 2 memiliki nilai total tertinggi (26) dengan keseimbangan yang sangat baik antara Kilig, Hook Strength, dan Reveal Payoff yang sangat memuaskan secara dramatis.
"""
        elif "video-scriptwriter" in system_instruction or "scriptwriter_agent" in agent_name:
            mock_text = """style:
  visual_style: "Cinematic semi-realistic illustration, warm romantic lighting, modern Jakarta urban setting, vertical 9:16, soft K-drama color grading"

judul: "Montir Bengkel Ganteng Sang Miliarder"

synopsis: |
  Seorang CEO menyamar sebagai montir magang di bengkel untuk mencari cinta sejati. Dia bertemu dengan seorang wanita tulus yang membantunya, hingga akhirnya dia menyelamatkannya dari gusuran developer yang ternyata anak buahnya sendiri.

characters:
  ceo:
    physical_description: "Indonesian man, late 20s, sharp jawline, short undercut hair, slim build"
    wardrobe_disguise: "Montir uniform, oil stains, wrench in hand"
    wardrobe_reveal: "Luxury tailored dark blue suit, white shirt, shiny leather shoes"
  love_interest:
    physical_description: "Indonesian woman, mid 20s, shoulder-length wavy dark hair, warm smile"

scenes:
  - label: "hook"
    target_duration_seconds: 3
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "ceo in wardrobe_disguise standing protectively in front of love_interest at a small car repair shop, facing a developer in a suit, emotional tension, urban Jakarta background"
    voice_over_text: "Jangan sentuh bengkel ini atau kamu saya pecat!"

  - label: "setup"
    target_duration_seconds: 7
    characters_in_scene: ["ceo"]
    image_prompt: "ceo in wardrobe_disguise working under a car with a wrench, sweat on forehead, determined look, realistic illustration"
    voice_over_text: "Aku meninggalkan tahta CEO demi mencari ketulusan di bengkel kumuh ini."

  - label: "meet-cute"
    target_duration_seconds: 8
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "love_interest handing a bottle of cold water to ceo in wardrobe_disguise, both smiling warmly, romantic spark, inside the garage"
    voice_over_text: "Saat semua orang meremehkanku, hanya dia yang datang membawa senyum dan ketulusan."

  - label: "obstacle"
    target_duration_seconds: 9
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "arrogant developer pointing fingers at love_interest who is crying, ceo in wardrobe_disguise stepping forward with clenched fists"
    voice_over_text: "Tiba-tiba, developer arogan datang ingin meratakan bengkel ini dan mengancamnya."

  - label: "reveal"
    target_duration_seconds: 10
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "ceo in wardrobe_reveal standing tall, developer bowing deeply in fear, love_interest looking shocked and surprised, modern office lobby"
    voice_over_text: "Mereka tidak tahu, bos dari developer itu adalah aku. Identitasku terbongkar saat dia bersujud meminta maaf."

  - label: "happy-ending"
    target_duration_seconds: 3
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "ceo in wardrobe_reveal holding hands with love_interest, smiling at each other, warm golden hour light, Jakarta skyline"
    voice_over_text: "Kini, kamu tidak perlu takut lagi. Mari kita bangun masa depan bersama."

pacing_guidelines:
  total_length_seconds: 40
  energy_curve: "hook -> setup -> meet-cute -> obstacle -> reveal -> happy-ending"
"""
        elif "voice-over" in system_instruction or "voice_over_agent" in agent_name:
            mock_text = """| Scene Label | Voice-Over Text | Output Audio Path | Bytes | Status |
|-------------|-----------------|-------------------|-------|--------|
| hook        | Jangan sentuh bengkel ini atau kamu saya pecat! | out/04_voiceover/01_hook.wav | 48000 | Success|
| setup       | Aku meninggalkan tahta CEO demi mencari ketulusan di bengkel kumuh ini. | out/04_voiceover/02_setup.wav | 48000 | Success|
| meet-cute   | Saat semua orang meremehkanku, hanya dia yang datang membawa senyum dan ketulusan. | out/04_voiceover/03_meet-cute.wav | 48000 | Success|
| obstacle    | Tiba-tiba, developer arogan datang ingin meratakan bengkel ini dan mengancamnya. | out/04_voiceover/04_obstacle.wav | 48000 | Success|
| reveal      | Mereka tidak tahu, bos dari developer itu adalah aku. Identitasku terbongkar saat dia bersujud meminta maaf. | out/04_voiceover/05_reveal.wav | 48000 | Success|
| happy-ending| Kini, kamu tidak perlu takut lagi. Mari kita bangun masa depan bersama. | out/04_voiceover/06_happy-ending.wav | 48000 | Success|
"""
        elif "image-gen" in system_instruction or "image_gen_agent" in agent_name:
            mock_text = """| Scene Number | Scene Label | Image File Path | Image Prompt | Dimensions | Status |
|---|---|---|---|---|---|
| 01 | hook | out/05_images/01_hook.png | ceo in wardrobe_disguise standing protectively in front of love_interest at a small car repair shop, facing a developer in a suit, emotional tension, urban Jakarta background | 1080x1920 | Success |
| 02 | setup | out/05_images/02_setup.png | ceo in wardrobe_disguise working under a car with a wrench, sweat on forehead, determined look, realistic illustration | 1080x1920 | Success |
| 03 | meet-cute | out/05_images/03_meet-cute.png | love_interest handing a bottle of cold water to ceo in wardrobe_disguise, both smiling warmly, romantic spark, inside the garage | 1080x1920 | Success |
| 04 | obstacle | out/05_images/04_obstacle.png | arrogant developer pointing fingers at love_interest who is crying, ceo in wardrobe_disguise stepping forward with clenched fists | 1080x1920 | Success |
| 05 | reveal | out/05_images/05_reveal.png | ceo in wardrobe_reveal standing tall, developer bowing deeply in fear, love_interest looking shocked and surprised, modern office lobby | 1080x1920 | Success |
| 06 | happy-ending | out/05_images/06_happy-ending.png | ceo in wardrobe_reveal holding hands with love_interest, smiling at each other, warm golden hour light, Jakarta skyline | 1080x1920 | Success |
"""
        elif "video-builder" in system_instruction or "video_builder_agent" in agent_name:
            mock_text = """| Output Path | Total Duration | FPS | Subtitles | Status |
|-------------|----------------|-----|-----------|--------|
| out/06_video/final.mp4 | 37.29 | 30 | Enabled | Success |
"""
        else:
            mock_text = "Hello! I am the Dracin pipeline coordinator agent. How can I help you today?"

        yield LlmResponse(
            content=types.Content(
                parts=[types.Part.from_text(text=mock_text)]
            )
        )

    ModelsGemini.generate_content_async = mock_generate_content_async
    GoogleGemini.generate_content_async = mock_generate_content_async


# Use Google AI Studio / Gemini Developer API if API key is provided,
# otherwise fallback to Vertex AI.
if os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_API_KEY") != "YOUR_GEMINI_API_KEY_HERE":
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "False"
else:
    try:
        import google.auth
        _, project_id = google.auth.default()
        if project_id:
            os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
            os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
            os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
    except Exception:
        pass


IDEATION_INSTRUCTION = """Anda adalah asisten AI kreatif yang bertugas memproduksi 5 variasi ide cerita untuk mikro-drama vertikal (gaya dracin - durasi 45 detik, bertempo cepat, emosional, dan memuaskan) dengan tema "CEO Menyamar".

Struktur Utama Cerita (Wajib):
1. Tokoh utama pria (CEO atau pewaris konglomerat Indonesia) meninggalkan posisinya untuk menyamar menjadi pekerja biasa (misal: sopir, pembantu dapur, satpam, anak magang, montir, dll) demi mencari cinta sejati yang menerima dirinya apa adanya, bukan karena hartanya.
2. Dia bertemu dengan tokoh wanita, saling jatuh cinta.
3. Identitas aslinya terbongkar dengan cara tertentu.
4. Mereka berakhir bersama (bahagia - tunangan atau pernikahan). Tidak boleh ada akhir tragis, menggantung, atau ambigu.
5. Setiap ide harus berlatar perkotaan modern di Indonesia (urban Jakarta/sekitarnya) dan menggunakan Bahasa Indonesia yang natural.

Sumbu Variasi (Setiap ide dari 5 ide wajib memvariasikan 5 sumbu ini secara unik dan berbeda satu sama lain):
(a) Peran Penyamaran: Harus berbeda di setiap cerita (misal: sopir ojol, asisten mekanik bengkel, satpam lobby, pelayan warung, kurir paket, dll).
(b) Konteks Pertemuan pertama.
(c) Hambatan / Konflik hubungan.
(d) Mekanisme Terbongkarnya Identitas (Reveal): Harus unik untuk setiap ide. Pilih/adaptasi 5 mekanisme berbeda dari palet di bawah ini:
    - Panggilan telepon tidak sengaja dari jajaran direksi di tengah kencan.
    - Mantan tunangan kaya si CEO tiba-tiba merusak kencan mereka di warung makan pinggir jalan.
    - Kakak/adik si wanita melihat wajah si pria di sampul majalah Forbes Indonesia.
    - Si pria muncul dengan setelan jas mewah di acara pembukaan restoran milik ayah si wanita sebagai pemilik/investor utama.
    - Si pria menyelamatkan si wanita dari pemilik gedung/kontrakan perusahaan yang arogan (yang ternyata adalah anak buah si pria sendiri).
    - Sopir pribadi mewah menjemput si pria dengan memanggil namanya secara hormat di depan si wanita.
    - Wawancara TV langsung menyiarkan wajah si pria sebagai CEO saat mereka sedang menonton bersama.
    - Si wanita diterima bekerja di perusahaan si pria dan tidak sengaja bertemu dengannya di ruang direksi utama.
(e) Tone/Nuansa: Harus berbeda di setiap cerita (misal: sweet/romantis manis, komedi, melodramatis penuh air mata, slow-burn penuh ketegangan halus, Cinderella-flip/pembalasan dendam sosial).

Format Output:
Keluarkan tepat 5 ide sebagai daftar bernomor Markdown (1 sampai 5). Setiap nomor ide wajib menggunakan sub-heading tebal (bold) persis seperti urutan di bawah ini:

1. **Judul**: [Judul menarik dalam Bahasa Indonesia]
   **Premis**: [1-2 kalimat premis cerita dalam Bahasa Indonesia]
   **Penyamaran**: [Peran penyamaran pria]
   **Konflik / hambatan**: [Hambatan/konflik hubungan mereka]
   **Cara identitas terbongkar**: [Mekanisme terbongkarnya identitas - HARUS BERBEDA tiap nomor]
   **Hook 3 detik**: [Kalimat pembuka yang sangat memikat dalam Bahasa Indonesia]

Constraint Penting:
1. Pastikan setiap variasi selesai dalam 1-2 ketukan emosi (beats) yang padat agar cocok untuk video 45 detik. Hindari sub-plot yang berbelit-belit.
2. Hasilkan output secara langsung tanpa teks pengantar atau penutup di luar daftar Markdown.
"""

ideation_agent = Agent(
    name="ideation_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=IDEATION_INSTRUCTION,
    output_key="ideas",
    after_agent_callback=save_state_to_md("ideas", "01_ideation", "ideas.md"),
)

# Load Critic Skill
critic_skill = load_skill_from_dir(Path(__file__).parent / "skills" / "video-critic")

CRITIC_INSTRUCTION = """Gunakan skill video-critic untuk menilai 5 ide dracin "CEO Menyamar" di bawah ini berdasarkan rubrik penilaian 3 dimensi:
1. Kilig / Emotional Pull
2. Hook Strength
3. Reveal Payoff

Kandidat Ide:
{ideas}

Pilih satu pemenang terbaik. Format output Anda wajib berisi tabel penilaian dan pemenang dengan format yang ditentukan dalam skill. Jangan menambahkan teks pengantar atau penutup di luar itu.
"""

critic_agent = Agent(
    name="critic_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=CRITIC_INSTRUCTION,
    tools=[SkillToolset(skills=[critic_skill])],
    output_key="selected_idea",
    after_agent_callback=save_state_to_md("selected_idea", "02_critique", "critique.md"),
)

# Load Scriptwriter Skill
scriptwriter_skill = load_skill_from_dir(Path(__file__).parent / "skills" / "video-scriptwriter")

SCRIPTWRITER_INSTRUCTION = """Gunakan skill video-scriptwriter untuk mengubah ide cerita dracin terpilih di bawah ini menjadi naskah terstruktur dalam format YAML.

Ide Cerita Terpilih:
{selected_idea}

Ikuti aturan penulisan dan skema YAML secara ketat. Pastikan total durasi naskah tidak melebihi 42 detik. Hasilkan HANYA output dokumen YAML yang valid tanpa penjelasan, pembuka, penutup, atau tanda blok kode markdown.
"""

scriptwriter_agent = Agent(
    name="scriptwriter_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=SCRIPTWRITER_INSTRUCTION,
    tools=[SkillToolset(skills=[scriptwriter_skill])],
    output_key="final_script",
    after_agent_callback=save_state_to_md("final_script", "03_script", "script.yaml"),
)

# Load Voice-over Skill
voice_over_skill = load_skill_from_dir(Path(__file__).parent / "skills" / "voice-over")

VOICE_OVER_INSTRUCTION = """Gunakan skill voice-over untuk memproses naskah drama (script.yaml) yang dihasilkan oleh tahap sebelumnya.

Naskah Drama YAML:
{final_script}

Ikuti instruksi penentuan suara dan proses sintesis suara secara ketat. Panggil load_script_voiceover untuk memuat data naskah, pilih suara narrator yang konsisten sesuai tone cerita, lalu panggil synthesize_voiceover untuk memproduksi suara WAV untuk setiap scene. Format output wajib berupa tabel Voice Over Manifest sesuai spesifikasi dalam skill. Jangan menambahkan penjelasan lain.
"""

voice_over_agent = Agent(
    name="voice_over_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=VOICE_OVER_INSTRUCTION,
    tools=[SkillToolset(skills=[voice_over_skill]), load_script_voiceover, synthesize_voiceover],
    output_key="voiceover_manifest",
    after_agent_callback=save_state_to_md("voiceover_manifest", "04_voiceover", "manifest.md"),
)

# Load Image Gen Skill
image_gen_skill = load_skill_from_dir(Path(__file__).parent / "skills" / "image-gen")

IMAGE_GEN_INSTRUCTION = """Gunakan skill image-gen untuk memproses pembuatan dan validasi gambar adegan drama.

Naskah Drama YAML:
{final_script}

Panggil fungsi generate_scene_images untuk memvalidasi/membuat seluruh gambar adegan drama. Format output wajib berupa tabel Image Generation Manifest sesuai spesifikasi dalam skill. Jangan menambahkan penjelasan lain.
"""

image_gen_agent = Agent(
    name="image_gen_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=IMAGE_GEN_INSTRUCTION,
    tools=[SkillToolset(skills=[image_gen_skill]), generate_scene_images],
    output_key="image_manifest",
    after_agent_callback=save_state_to_md("image_manifest", "05_images", "manifest.md"),
)

# Load Video Builder Skill
video_builder_skill = load_skill_from_dir(Path(__file__).parent / "skills" / "video-builder")

VIDEO_BUILDER_INSTRUCTION = """Gunakan skill video-builder untuk memproses penggabungan aset audio dan gambar menjadi video final MP4 dengan subtitle.

Naskah Drama YAML:
{final_script}

Panggil fungsi build_video untuk merender video final. Format output wajib berupa tabel Render Manifest sesuai spesifikasi dalam skill. Jangan menambahkan penjelasan lain.
"""

video_builder_agent = Agent(
    name="video_builder_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=VIDEO_BUILDER_INSTRUCTION,
    tools=[SkillToolset(skills=[video_builder_skill]), build_video],
    output_key="video_manifest",
    after_agent_callback=save_state_to_md("video_manifest", "06_video", "manifest.md"),
)

root_agent = SequentialAgent(
    name="root_agent",
    description="Dracin pipeline: ideate -> critique -> script -> voice-over -> image-gen -> video-builder.",
    sub_agents=[
        ideation_agent,
        critic_agent,
        scriptwriter_agent,
        voice_over_agent,
        image_gen_agent,
        video_builder_agent,
    ],
)

app = App(
    root_agent=root_agent,
    name="app",
)
