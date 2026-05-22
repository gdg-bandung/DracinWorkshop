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
