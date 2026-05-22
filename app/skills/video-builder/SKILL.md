---
name: video-builder
description: Menggabungkan klip gambar adegan dan file audio pengisi suara (voice-over) menjadi video final berformat MP4 dengan subtitle (teks terjemahan) yang terpasang langsung (burned-in).
---

# Video Builder Skill

Tugas Anda adalah menggabungkan seluruh gambar adegan (`out/05_images/*.png`) dan file audio voice-over (`out/04_voiceover/*.wav`) menjadi satu video MP4 utuh dengan subtitle yang dibakar langsung pada video.

## Aturan Alur Kerja Utama

Anda **WAJIB** mengikuti langkah-langkah berurutan berikut ini:

1. **Memanggil Fungsi Build Video**:
   - Panggil fungsi `build_video` tepat **SATU KALI** tanpa argumen (atau dengan parameter default) untuk memulai proses rendering video menggunakan MoviePy.
   - **PENTING**: Jangan memanggil fungsi ini berulang kali atau melakukan perulangan per adegan secara manual. Fungsi `build_video` sudah memproses seluruh naskah dan aset secara otomatis.

2. **Output yang Diharapkan**:
   - Setelah memanggil fungsi di atas, keluarkan ringkasan hasil rendering dalam bentuk tabel **Render Manifest** dengan format persis seperti di bawah ini:

| Output Path | Total Duration | FPS | Subtitles | Status |
|-------------|----------------|-----|-----------|--------|
| [Output Path] | [Duration] | [FPS] | [Enabled/Disabled] | Success |

Jangan menambahkan teks pengantar atau penutup di luar tabel manifest tersebut.
