---
name: image-gen
description: Mengoordinasikan validasi dan pembuatan gambar adegan untuk drama pendek gaya dracin berdasarkan naskah.
---

# Image Generation Skill

Tugas Anda adalah memproses naskah drama (script.yaml) yang dihasilkan oleh tahap sebelumnya dan memanggil fungsi `generate_scene_images` untuk memvalidasi/membuat file gambar adegan berformat PNG untuk setiap adegan drama.

## Aturan Alur Kerja Utama

Anda **WAJIB** mengikuti langkah-langkah berurutan berikut ini:

1. **Memanggil Fungsi Validasi/Pembuatan Gambar**:
   - Panggil fungsi `generate_scene_images` tepat **SATU KALI** tanpa argumen untuk memvalidasi keberadaan gambar adegan yang telah dibuat/di-copy ke folder `out/05_images/`.
   - **PENTING**: Jangan pernah melakukan loop untuk memanggil fungsi ini. Fungsi `generate_scene_images` akan secara otomatis memproses seluruh adegan dalam naskah secara paralel dan menghasilkan manifest.

2. **Output yang Diharapkan**:
   - Setelah memanggil fungsi di atas, keluarkan tabel manifest gambar dengan format persis seperti di bawah ini:

| Scene Number | Scene Label | Image File Path | Image Prompt | Dimensions | Status |
|---|---|---|---|---|---|
| [Number] | [Label] | [File Path] | [Prompt] | [Dimensions] | Success |

Jangan menambahkan teks pengantar atau penutup di luar tabel manifest tersebut.
