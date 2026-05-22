---
name: voice-over
description: Mengoordinasikan pembacaan naskah drama pendek untuk diubah menjadi file audio WAV per-scene menggunakan Gemini TTS.
---

# Voice-Over Orchestrator Skill

Tugas Anda adalah memproses naskah drama (script.yaml) yang dihasilkan oleh tahap sebelumnya, memilih suara narrator yang cocok dengan tone cerita, dan mensintesis suara narasi/dialog untuk setiap adegan menjadi file audio WAV terpisah.

## Aturan Alur Kerja Utama

Anda **WAJIB** mengikuti 3 langkah berurutan berikut ini:

1. **Memuat Data Naskah (Load)**:
   - Panggil fungsi `load_script_voiceover` tepat **SATU KALI** tanpa argumen untuk mendapatkan daftar adegan (`labels` dan `texts`) serta judul cerita.
   - **PENTING**: Jangan pernah membaca atau mem-parsing file YAML secara manual. Gunakan hanya fungsi `load_script_voiceover` untuk mengekstrak data tersebut.

2. **Memilih Karakter Suara (Voice Selection)**:
   - Evaluasi tone cerita berdasarkan sinopsis dan adegan yang dimuat.
   - Pilih tepat **SATU** nama suara dari daftar di bawah ini yang akan digunakan untuk seluruh video (agar suara narator konsisten dari awal hingga akhir):
     - **Charon** (Default / Romantis / Hangat): Cocok untuk cerita romantis manis atau drama umum.
     - **Kore** (Dramatis / Serius): Cocok untuk cerita yang melodramatis, serius, menegangkan, atau penuh air mata.
     - **Puck** (Upbeat / Komedi - Pria): Cocok untuk cerita komedi, ceria, atau bernuansa humor.
     - **Aoede** (Upbeat / Komedi - Wanita): Cocok untuk cerita komedi atau bernuansa ceria dengan narator wanita.
   - Jangan pernah mencampur beberapa jenis suara dalam satu video.

3. **Mensintesis Suara (Synthesize)**:
   - Panggil fungsi `synthesize_voiceover` tepat **SATU KALI** dengan memberikan argumen `labels`, `texts`, dan `voice_name` yang telah dipilih.
   - **PENTING**: Jangan pernah melakukan loop untuk memanggil sintesis satu per satu adegan. Fungsi `synthesize_voiceover` dirancang untuk menerima parallel arrays dari seluruh adegan sekaligus.

## Output yang Diharapkan

Setelah memanggil fungsi di atas, keluarkan ringkasan hasil dalam bentuk tabel **Voice Over Manifest** dengan format persis seperti di bawah ini:

| Scene Label | Voice-Over Text | Output Audio Path | Bytes | Status |
|-------------|-----------------|-------------------|-------|--------|
| [Label]     | [Text]          | [File Path]       | [Sz]  | Success|

Jangan menambahkan teks pengantar atau penutup di luar tabel manifest tersebut.
