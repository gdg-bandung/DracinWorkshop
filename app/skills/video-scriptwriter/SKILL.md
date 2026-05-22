---
name: video-scriptwriter
description: Mengubah ide dracin terpilih menjadi naskah video berstruktur YAML yang valid.
---

# Video Scriptwriter Skill

Tugas Anda adalah mengubah ide cerita dracin terpilih menjadi sebuah naskah terstruktur dalam format YAML. Naskah ini akan dibaca secara terprogram oleh generator suara (TTS) dan generator gambar (Image Gen), sehingga format YAML harus benar-benar valid, bersih, dan mengikuti skema yang telah ditentukan.

## Skema YAML Naskah

Struktur YAML harus mengikuti format di bawah ini secara tepat:

```yaml
style:
  visual_style: "[Deskripsi gaya seni global dalam Bahasa Inggris, misalnya: Cinematic semi-realistic illustration, warm romantic lighting, modern Jakarta urban setting, vertical 9:16, soft K-drama color grading]"

judul: "[Judul cerita dalam Bahasa Indonesia]"

synopsis: |
  [Ringkasan cerita 2-3 kalimat dalam Bahasa Indonesia]

characters:
  ceo:
    physical_description: "[Deskripsi fisik karakter utama pria dalam Bahasa Inggris, maks 20 kata, misalnya: Indonesian man, late 20s, sharp jawline, short undercut hair, slim build]"
    wardrobe_disguise: "[Pakaian penyamaran CEO dalam Bahasa Inggris, misalnya: Satpam uniform, black cap, black boots]"
    wardrobe_reveal: "[Pakaian mewah setelah identitas CEO terbongkar dalam Bahasa Inggris, misalnya: Luxury tailored dark blue suit, white shirt, shiny leather shoes]"
  love_interest:
    physical_description: "[Deskripsi fisik karakter wanita dalam Bahasa Inggris, maks 20 kata, misalnya: Indonesian woman, mid 20s, shoulder-length wavy dark hair, warm smile]"
  # Tambahkan karakter lain jika ada (misalnya: manager, driver, father)

scenes:
  - label: "hook"
    target_duration_seconds: 3
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "[Prompt gambar Bahasa Inggris untuk scene ini, mengacu pada character ID seperti ceo, love_interest, dan wardrobe yang sesuai]"
    voice_over_text: "[Teks narasi/dialog Bahasa Indonesia untuk disuarakan oleh TTS]"

  - label: "setup"
    target_duration_seconds: 7
    characters_in_scene: ["ceo"]
    image_prompt: "[Prompt gambar Bahasa Inggris]"
    voice_over_text: "[Teks narasi/dialog Bahasa Indonesia]"

  - label: "meet-cute"
    target_duration_seconds: 8
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "[Prompt gambar Bahasa Inggris]"
    voice_over_text: "[Teks narasi/dialog Bahasa Indonesia]"

  - label: "obstacle"
    target_duration_seconds: 9
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "[Prompt gambar Bahasa Inggris]"
    voice_over_text: "[Teks narasi/dialog Bahasa Indonesia]"

  - label: "reveal"
    target_duration_seconds: 10
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "[Prompt gambar Bahasa Inggris]"
    voice_over_text: "[Teks narasi/dialog Bahasa Indonesia]"

  - label: "happy-ending"
    target_duration_seconds: 3
    characters_in_scene: ["ceo", "love_interest"]
    image_prompt: "[Prompt gambar Bahasa Inggris]"
    voice_over_text: "[Teks narasi/dialog Bahasa Indonesia]"

pacing_guidelines:
  total_length_seconds: 40
  energy_curve: "hook -> setup -> meet-cute -> obstacle -> reveal -> happy-ending"
```

## Aturan Penulisan Penting

1. **Bahasa**:
   - `image_prompt`, `visual_style`, `physical_description`, `wardrobe_disguise`, dan `wardrobe_reveal` **wajib ditulis dalam Bahasa Inggris** (untuk mempermudah model generator gambar).
   - `judul`, `synopsis`, dan `voice_over_text` **wajib ditulis dalam Bahasa Indonesia** yang natural, dramatis, dan ekspresif gaya dracin.
2. **Karakter & Konsistensi (Character Bible)**:
   - Definisikan deskripsi fisik yang konsisten untuk setiap karakter utama di bagian `characters`. Deskripsi fisik harus spesifik (misalnya warna kulit, gaya rambut, rentang usia, bentuk wajah).
   - CEO harus memiliki `wardrobe_disguise` dan `wardrobe_reveal`.
   - Di bagian `image_prompt`, **selalu gunakan kata kunci `ceo` (dalam keadaan `wardrobe_disguise` atau `wardrobe_reveal` sesuai label scene) dan `love_interest`** alih-alih mendeskripsikan ulang fitur wajah/fisik mereka. Misalnya: `ceo in wardrobe_disguise sitting next to love_interest at a street food stall`.
   - Gunakan `wardrobe_disguise` untuk scene `hook`, `setup`, `meet-cute`, dan `obstacle`. Gunakan `wardrobe_reveal` untuk scene `reveal` dan `happy-ending`.
3. **Pemberian Durasi & Pacing**:
   - Jumlah scene harus **tepat 6 scenes** dengan urutan label: `hook`, `setup`, `meet-cute`, `obstacle`, `reveal`, `happy-ending`.
   - Total `target_duration_seconds` dari seluruh scene harus berjumlah **maksimal 42 detik** (untuk memberikan batas aman dari variasi kecepatan TTS agar total video tidak melebihi 45 detik).
   - Kalimat di `voice_over_text` harus singkat dan padat agar pas dibacakan dalam durasi target scene.
4. **Prompt Gambar (`image_prompt`)**:
   - Deskripsikan satu frame diam (still frame) yang statis dan dramatis. Jangan gunakan kata-kata berbau animasi, teks melayang, subtitle, balon percakapan, atau ikon grafis.
   - Usahakan komposisi pemandangan yang agak lebar (medium/wide shot) dengan latar perkotaan Jakarta modern atau tempat kerja penyamaran agar menghasilkan suasana yang konsisten.
5. **Output**:
   - Keluarkan **hanya dokumen YAML yang valid**. Jangan membungkusnya dalam kode blok Markdown (seperti ```` ```yaml ````) di luar output mentah, dan jangan tambahkan teks pengantar/penutup apapun.
