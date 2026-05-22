# Workshop: Build a Multi-Agent "CEO Menyamar" Dracin Pipeline

In this workshop you will build a 6-agent pipeline that generates a **45-second vertical micro-drama** in the popular *dracin* style on the recurring trope: **"CEO menyamar"** — a CEO or conglomerate heir leaves their post and goes undercover as an ordinary worker to find true love (someone who loves them without knowing their wealth). Identity is eventually revealed, and the couple lives happily ever after.

Each generated video is one *variation* of that skeleton — the ideation agent is free to remix the flow (who reveals what, when, how, who discovers it) as long as the common theme holds.

Fully runnable on Google Cloud Shell using **Gemini CLI** as your coding companion and **`agents-cli`** (Google ADK) as your agent runtime.

By the end you will have:

- A `SequentialAgent` orchestrating six sub-agents (ideation → critic → scriptwriter → voice-over → image-gen → video-builder)  
- A final `out/06_video/final.mp4` (≤ 45 s) with burned-in subtitles, optional background music, and consistent character faces across all six scenes  
- All intermediate artefacts (`ideas.md`, `script.yaml`, WAVs, PNGs) saved to `out/` so each step is inspectable

**What one of these looks like, roughly:**

*Driver: "Pak, mobilnya sudah siap." She doesn't know he's the billionaire she's been hired to drive. Three days later he's on her family's TV. Six scenes, 42 seconds, vertical, the kind of thing that autoplays at 2 a.m. and ruins your sleep schedule.*

---

# Part 1 — Environment Setup (Cloud Shell \+ Gemini CLI \+ agents-cli)

This part takes \~10 minutes. Do it once at the start of the workshop.

## 1.1 Open Cloud Shell

1. Go to [https://console.cloud.google.com](https://console.cloud.google.com) and sign in with your Google account.  
2. Pick (or create) a GCP project. Note the **Project ID** — you'll need it.  
3. Click the **Activate Cloud Shell** icon (top-right toolbar, `>_`). A terminal opens at the bottom of the browser. You are now on a free Linux VM with `gcloud`, `git`, `python`, and `node` pre-installed.

## 1.2 Verify your active project

Cloud Shell already has you logged in (`gcloud auth login` is implicit) and usually remembers the last project you used. Verify it's the one you want:

gcloud config get-value project

If it's empty or wrong, set it:

gcloud config set project \<YOUR\_PROJECT\_ID\>

## 1.3 Enable the APIs we need

gcloud services enable \\  
  aiplatform.googleapis.com \\  
  generativelanguage.googleapis.com \\  
  cloudbuild.googleapis.com \\  
  run.googleapis.com

`aiplatform.googleapis.com` is what gates Vertex AI — Gemini text, image, and TTS all go through it.

## 1.4 Set up Application Default Credentials (ADC)

**Why this is needed even on Cloud Shell.** Cloud Shell gives you ambient credentials for the `gcloud` CLI, but the Python client libraries used in this project call `google.auth.default()` at import time. That lookup needs **ADC** specifically, and the ambient Cloud Shell path doesn't always carry the right scopes for Vertex AI. Running this once removes the ambiguity.

gcloud auth application-default login

Follow the link, paste the verification code back. ADC is now cached at `~/.config/gcloud/application_default_credentials.json`.

## 1.5 Install `uv` (Python package manager)

curl \-LsSf https://astral.sh/uv/install.sh | sh

exec $SHELL    \# reload PATH so \`uv\` is found

uv \--version

## 1.6 Install Gemini CLI (your in-terminal coding partner)

npm install \-g @google/gemini-cli

gemini \--version

First launch will prompt you to pick an auth mode — choose **"Login with Google"** and approve the browser flow.

## 1.7 Install `agents-cli` (Google ADK runner)

uvx google-agents-cli setup

agents-cli \--help

`uvx` runs the package in an ephemeral env; the `setup` subcommand installs the `agents-cli` binary onto your PATH. After this you can call `agents-cli` directly.

## 1.8 Scaffold a blank ADK project

You will **build the pipeline yourself** in Part 2, using Gemini CLI as your coding partner. Start from an empty scaffold rather than the finished repo:

cd \~

agents-cli scaffold create dracin-ceo \--template adk

cd dracin-ceo

This gives you a minimal layout — `app/agent.py` with a hello-world agent, a stub `pyproject.toml`, and a `tests/` skeleton.

💡 **Stuck or behind schedule?** Jump to the **Emergency Kit** section at the bottom of this doc.

## 1.9 Configure `.env`

This pipeline doesn't need an external news API — the ideation agent generates ideas from the prompt alone. Only the image model is configurable:

cat \> .env \<\<'EOF'

\# Image model (best → fastest)  
\#   gemini-3-pro-image-preview       — highest fidelity  
\#   gemini-3.1-flash-image-preview   — fast \+ good quality  
\#   gemini-2.5-flash-image           — fastest / cheapest  
IMAGE\_MODEL=gemini-3-pro-image-preview  
\# TTS pacing — keep the model below per-minute quota.  
TTS\_MIN\_INTERVAL\_SECONDS=5  
\# Image pacing — gemini-2.5-flash-image has the tightest quota.  
IMAGE\_MIN\_INTERVAL\_SECONDS=8  
EOF

## 1.10 Install Python dependencies

agents-cli install

## 1.11 Smoke-test the toolchain

uv run python \-c "import google.auth; \_, p \= google.auth.default(); print('project:', p)"

agents-cli playground

The playground starts a local web server (default `http://localhost:8000`). Cloud Shell will offer **Web Preview → Preview on port 8000** — click it to open the agent in a browser tab. You'll see the scaffold's hello-world agent — that's expected.

✅ **Environment ready.** Move to Part 2\.

---

# Part 2 — Build the Pipeline Agent by Agent

You'll build the pipeline incrementally with **Gemini CLI as your coding partner**. Each section gives you:

1. **Spec** — what the agent does, its inputs, its outputs.  
2. **Build prompt** — a focused prompt you paste into Gemini CLI to draft the code. Read what it produces before accepting.  
3. **Verify** — what to run to confirm the step works before moving on.

Launch Gemini CLI from the project root:

gemini

## 2.0 Mental model

The whole pipeline is a `SequentialAgent` — sub-agents run one after another, each one's `output_key` becomes a state variable the next can interpolate into its prompt with `{key_name}`:

ideation\_agent      → state\["ideas"\]            → out/01\_ideation/ideas.md

critic\_agent        → state\["selected\_idea"\]    → out/02\_critique/critique.md

scriptwriter\_agent  → state\["final\_script"\]     → out/03\_script/script.yaml

voice\_over\_agent    → state\["voiceover\_manifest"\] → out/04\_voiceover/manifest.md \+ WAVs

image\_gen\_agent     → state\["image\_manifest"\]   → out/05\_images/manifest.md \+ PNGs

video\_builder\_agent → state\["render\_manifest"\]  → out/06\_video/manifest.md \+ final.mp4

The `save_state_to_md(...)` callback wired on every agent writes those `out/NN_*/` artefacts after each sub-agent finishes. The shared `_model()` helper returns a `Gemini("gemini-flash-latest")` with 3 retry attempts. **Do not change the model** mid-workshop unless the instructor asks.

## 2.1 Agent 1 — `ideation_agent` (theme → 5 dracin variations)

### Spec

- **Purpose:** Produce **5 distinct variations** of the *CEO menyamar* micro-drama. Same skeleton, different flow:  
  - **Premise (locked):** A CEO or conglomerate heir leaves their post and disguises themselves as a regular worker (driver, kitchen helper, security guard, intern, mechanic, etc.) to find someone who loves them for who they are.  
  - **Flow (variable):** Each idea proposes a *different way* the identity is revealed, a *different setting* for the disguise, and a *different obstacle* the relationship must clear. Both the obstacle and the reveal must culminate in a happy ending — typically marriage or engagement.  
  - **Tone (variable):** sweet, comedic, melodramatic, slow-burn, Cinderella-flip, etc.  
- **Reveal mechanism palette** (give the LLM choices so the 5 variations don't collapse onto the same beat):  
  1. Accidental phone call from the board mid-date  
  2. Ex-fiancée crashes the warung scene  
  3. Her brother spots him on the cover of *Forbes Indonesia*  
  4. He shows up in a suit to her father's restaurant opening  
  5. He saves her from a corporate landlord — *the* corporate landlord  
  6. A driver picks him up by name in front of her  
  7. Live TV interview interrupts their movie night  
  8. She wins a job at "his" company and meets the real CEO  
- **No external tools.** Pure LLM ideation — the agent has no `tools=`.  
- **Persistence helper:** `save_state_to_md(state_key, subdir, filename)` — reusable after-agent callback that writes a state value to `out/<subdir>/<filename>`, stripping outer Markdown code fences.  
- **Output (state key `ideas`):** Markdown numbered list 1..5; each idea has:  
  - **Judul** (working title in Bahasa Indonesia)  
  - **Premis** (1-2 sentence setup)  
  - **Penyamaran** (what role he takes — driver, security, etc.)  
  - **Konflik / hambatan** (the obstacle between them)  
  - **Cara identitas terbongkar** (the variation point — how she learns he's a CEO)  
  - **Hook 3 detik** (Bahasa Indonesia opening line that grabs attention)

### Build with Gemini CLI

Paste prompt \#1 (the persistence helper — same as the original workshop):

Add `app/persistence.py`: a `save_state_to_md(state_key, subdir, filename)` factory that returns an async after\_agent\_callback. The callback reads `state[state_key]`, strips any outer `lang ...`  markdown fences (but not inner ones inside bullet lists), and writes to `<project_root>/out/<subdir>/<filename>`.

Paste prompt \#2 (the agent itself):

Replace `app/agent.py`. Define an `ideation_agent` using `google.adk.agents.Agent` with model `Gemini("gemini-flash-latest", retry_options=HttpRetryOptions(attempts=3))`, NO tools, output\_key="ideas", and an after\_agent\_callback from `save_state_to_md("ideas", "01_ideation", "ideas.md")`.

The instruction must:

2. Lock the skeleton: a CEO or heir of an Indonesian conglomerate leaves their position and disguises as an ordinary worker to find someone who loves them without knowing their wealth. They meet, fall in love, the identity is revealed, they end up together (engagement or marriage). Story is set in a modern urban Indonesian setting and intended as a 45-second vertical micro-drama (dracin style — fast-paced, emotional, satisfying).  
3. Vary five things across the 5 ideas — each axis must differ across all 5 outputs: (a) disguise role (driver, kitchen helper, security guard, intern, mechanic, etc.), (b) meeting context, (c) obstacle to the relationship, (d) reveal mechanism — pick five distinct ones from the palette in the spec or invent equally distinct ones, (e) tone (sweet / comedic / melodramatic / slow-burn / Cinderella-flip).  
4. Emit EXACTLY 5 ideas as a Markdown numbered list 1..5. Each idea has bold sub-headings in this order: **Judul** (Bahasa Indonesia title), **Premis** (1-2 sentence Bahasa Indonesia setup), **Penyamaran** (the role he takes), **Konflik / hambatan** (the obstacle), **Cara identitas terbongkar** (the reveal mechanism — this MUST be different for each idea), **Hook 3 detik** (opening line in Bahasa Indonesia).  
5. Hard constraint: every variation must end with the couple together (happy ending). No tragic, ambiguous, or open endings.  
6. Hard constraint: each idea must fit a 45-second video, so prefer 1-2 punchy beats over sprawling subplots.

Set Vertex AI env vars at import time: GOOGLE\_CLOUD\_PROJECT from `google.auth.default()`, GOOGLE\_CLOUD\_LOCATION="global", GOOGLE\_GENAI\_USE\_VERTEXAI="True". Also load .env via python-dotenv.

Expose `root_agent = ideation_agent` and `app = App(root_agent=root_agent, name="app")` so the playground can find it. We'll wrap it in a SequentialAgent later. Add `python-dotenv` to pyproject.toml dependencies.

### Verify

agents-cli install

agents-cli playground

After running, check:

cat out/01\_ideation/ideas.md

You should see 5 distinct dracin variations — same skeleton, five different ways the identity gets revealed. If they all feel like the same story, tighten the "vary five things" line in the instruction.

**What one good idea looks like** (paste this into the conversation if your model needs an exemplar):

3\. \*\*Judul:\*\* Sopir Diam-Diam

   \*\*Premis:\*\* Direktur muda Kencana Group cuti diam-diam dan menyamar

   jadi sopir online demi mencari pasangan yang menerima dirinya, bukan

   nama keluarganya.

   \*\*Penyamaran:\*\* Sopir ojek online di Jakarta Selatan.

   \*\*Konflik / hambatan:\*\* Penumpang tetapnya — seorang barista — punya

   ayah pengusaha yang sudah pernah ditolak Kencana Group; nama "Kencana"

   adalah kata terlarang di keluarganya.

   \*\*Cara identitas terbongkar:\*\* Saat mereka kencan di kafe, layar TV

   menyiarkan konferensi pers — wajah si sopir muncul sebagai Direktur

   Utama Kencana Group.

   \*\*Hook 3 detik:\*\* "Bintang lima lagi, Mas? Anda sopir terbaik saya."

## 2.2 Agent 2 — `critic_agent` (5 ideas → 1 winner)

### Spec

- **Purpose:** Score the 5 candidates on a **drama virality rubric**, pick exactly one winner.  
- **New concept: SKILLS.** A *skill* is a reusable instruction file (`SKILL.md`) under `app/skills/<name>/`. Skills are loaded once with `load_skill_from_dir(...)` and exposed to the agent via `SkillToolset(skills=[skill])`. The rubric lives in the skill file, not in `agent.py`, so you can iterate it without code changes.  
- **Rubric (lives in the skill, scored 1-10):**  
  1. **Kilig / emotional pull** — does it make the viewer feel anything (giddy, frustrated, hopeful)?  
  2. **Hook strength** — does the opening line grab in 3 seconds?  
  3. **Reveal payoff** — is the moment the identity comes out satisfying, surprising, or cathartic?  
- **Input:** the previous agent's state via `{ideas}` template interpolation.  
- **Output (state key `selected_idea`):** Markdown block with the winning idea preserved verbatim, plus an `Alasan menang` line tying the choice back to the rubric.

### Build with Gemini CLI

Create `app/skills/video-critic/SKILL.md`. The skill should describe a 3-dimension scoring rubric for short-form **Indonesian dracin (Chinese-drama-style micro-dramas)** in Bahasa Indonesia: (1) Kilig / emotional pull, (2) Hook strength, (3) Reveal payoff — each scored 1-10. Workflow: (a) present a scores table with a Total column, (b) pick exactly one winner (ties broken by Reveal payoff, then by Hook), (c) emit the winner in a fixed Markdown block with labels in English and content in Bahasa Indonesia, preserving the original sub-headings (Judul, Premis, Penyamaran, Konflik / hambatan, Cara identitas terbongkar, Hook 3 detik) and adding **Alasan menang** as the final line. Front-matter must have `name: video-critic` and a one-line `description:`.

Then add a `critic_agent` to `app/agent.py`. Load the skill with `load_skill_from_dir(Path(__file__).parent / "skills" / "video-critic")`, wire it as `tools=[SkillToolset(skills=[critic_skill])]`, set output\_key="selected\_idea", and use an instruction that references the skill and embeds `{ideas}` as the candidate list. Add the after\_agent\_callback for `out/02_critique/critique.md`. Don't change the existing `ideation_agent`.

### Verify

Re-run `agents-cli playground`. After the pipeline, you should see **both** `out/01_ideation/ideas.md` and `out/02_critique/critique.md`, with the latter containing a single winner \+ scored table.

💡 To re-weight the rubric (e.g. make kilig the dominant signal), edit `SKILL.md` only — no `agent.py` change needed.

## 2.3 Agent 3 — `scriptwriter_agent` (1 idea → YAML script)

### Spec

- **Purpose:** Convert the winning dracin idea into a fully structured YAML script that three downstream stages (TTS, image-gen, moviepy) can consume **without further LLM parsing**.  
- **Why YAML?** `yaml.safe_load` is deterministic. A typed YAML doc is the contract between the creative LLM step and the mechanical Python steps that follow.  
- **Hard ceiling: 45 seconds total.** Aim for `pacing_guidelines.total_length_seconds: 40` with a hard cap of 45\. The 5-second buffer absorbs TTS variance.  
- **Schema:**  
  - Top-level: `style.visual_style` (English, applied to every image), `judul` (Bahasa Indonesia title), `synopsis` (multi-paragraph summary in Bahasa Indonesia), **`characters`** (the cast bible — see below), `scenes` (list), `pacing_guidelines`.  
  - **`characters`** is a dict keyed by short character ID (`ceo`, `love_interest`, `father`, etc.). Each value has: `physical_description` (English, terse — `"Indonesian man, late 20s, sharp jawline, short undercut hair, slim build"`) and `wardrobe_disguise` / `wardrobe_reveal` for the CEO. This is the "cast bible" — the image-gen stage weaves these descriptions into every image\_prompt so the same character looks the same in every scene. Without this, you get six different actors playing the lead.  
  - Each scene has `label`, `target_duration_seconds` (number), `characters_in_scene` (list of character IDs that appear, e.g. `["ceo", "love_interest"]`), `image_prompt` (**English**, single-frame illustration description that names characters by ID, not by re-describing them), `voice_over_text` (**Bahasa Indonesia**, what TTS will read — narrator voice telling the story or character dialogue).  
  - **Scene order** (strict, exactly 6 scenes to fit 45 s):  
    1. `hook` (\~3 s) — pattern-interrupt opening that hints at the disguise or the reveal  
    2. `setup` (\~7 s) — introduce the disguised CEO in his ordinary-worker persona; introduce the love interest  
    3. `meet-cute` (\~8 s) — they meet; chemistry; her not knowing who he really is  
    4. `obstacle` (\~9 s) — the conflict (e.g. she thinks he's lying; his world threatens to crash in; family pressure)  
    5. `reveal` (\~10 s) — the identity comes out, the way the chosen variation specified  
    6. `happy-ending` (\~3 s) — engagement / wedding / them together, optionally with a one-line voice-over button  
- **Output (state key `final_script`):** ONE valid YAML doc, no preamble, no Markdown fences.

### Build with Gemini CLI

Create `app/skills/video-scriptwriter/SKILL.md` describing how to turn a single selected dracin idea into a YAML video script with the schema above. Include strict rules:

- `image_prompt` is in English; `voice_over_text` is in Bahasa Indonesia  
- `image_prompt` describes ONE illustrated single frame — no animation, no charts, no rendered text overlays, no speech bubbles  
- Show the SITUATION (the disguised CEO at his job, the meet-cute moment, the reveal moment) — wide environmental compositions over character close-ups when possible  
- Reuse a small set of recurring locations (his disguise workplace, a familiar street, a restaurant) so the video feels like one piece  
- Top-level `characters` block MUST list every named character with `physical_description` (English, ≤ 20 words, specific enough to redraw), and the CEO gets both `wardrobe_disguise` and `wardrobe_reveal`. In every `image_prompt`, reference characters by ID (e.g. "ceo and love\_interest sitting at a Jakarta warung") instead of re-describing them — the image-gen stage substitutes the full description from the bible  
- Every scene MUST include `characters_in_scene` listing the IDs of characters who appear (empty list if it's a pure environment shot)  
- Output ONLY the YAML doc with no Markdown fences  
- Exactly 6 scenes in the order hook / setup / meet-cute / obstacle / reveal / happy-ending  
- Total `target_duration_seconds` across all scenes MUST sum to ≤ 42, with a hard ceiling of 45\. The 3-second buffer absorbs TTS variance  
- Spoken lines should be short and emotionally direct (dracin voice-over style); each scene's `voice_over_text` should fit comfortably in its target duration when spoken at an animated, slightly-faster-than-normal pace (the TTS stage will be prompted to speak quickly)

`style.visual_style` should describe a cinematic dracin look: warm romantic lighting, modern Jakarta urban setting, semi-realistic illustration with cinematic colour grading, vertical 9:16. The skill should leave the choice of comic-book vs soft-cinematic illustration up to the writer but require consistency across all scenes.

Then add a `scriptwriter_agent` to `app/agent.py` loading that skill, with instruction "Use the video-scriptwriter skill ..." plus `{selected_idea}` embedded, output\_key="final\_script", and the after\_agent\_callback for `out/03_script/script.yaml`.

### Verify

uv run python \-c "import yaml; d \= yaml.safe\_load(open('out/03\_script/script.yaml')); print('scenes:', len(d\['scenes'\])); print('total:', sum(s\['target\_duration\_seconds'\] for s in d\['scenes'\]))"

You should see `scenes: 6` and `total: <= 42`. If parsing fails, the LLM almost certainly added preamble or wrapped the output in ```` ```yaml ```` fences — tighten the instruction, don't hand-edit.

**Sample shape** (your `out/03_script/script.yaml` should look roughly like this — much shorter than reality, but the shape is right):

style:

  visual\_style: "Cinematic semi-realistic illustration, warm romantic lighting, modern Jakarta urban setting, vertical 9:16, soft K-drama colour grading"

judul: "Sopir Diam-Diam"

synopsis: |

  Direktur muda Kencana Group menyamar menjadi sopir online ...

characters:

  ceo:

    physical\_description: "Indonesian man, late 20s, sharp jawline, short undercut hair, slim athletic build, calm expressive eyes"

    wardrobe\_disguise: "Plain dark green driver jacket over a white t-shirt, jeans, helmet hanging from one arm"

    wardrobe\_reveal: "Tailored charcoal suit, no tie, top button open"

  love\_interest:

    physical\_description: "Indonesian woman, mid 20s, shoulder-length wavy hair, round expressive face, easy smile"

scenes:

  \- label: "hook"

    target\_duration\_seconds: 3

    characters\_in\_scene: \["ceo", "love\_interest"\]

    image\_prompt: "Wide vertical shot of ceo in wardrobe\_disguise handing a phone back to love\_interest at a Jakarta warung kopi at night, neon signage glowing behind them, both leaning slightly forward"

    voice\_over\_text: "Bintang lima lagi, Mas. Anda sopir terbaik saya."

  \# ... 5 more scenes, ending on happy-ending

pacing\_guidelines:

  total\_length\_seconds: 40

  energy\_curve: "soft \-\> rising \-\> tense \-\> reveal \-\> warm"

## 2.4 Agent 4 — `voice_over_agent` (YAML → per-scene WAVs, spoken FAST)

### Spec

- **Purpose:** Generate Bahasa Indonesia voice-over WAVs for every scene, **spoken at a faster, more dramatic pace** to fit the 45-second budget.  
- **How "faster" is achieved:** Gemini's preview TTS model accepts natural-language *style instructions* prepended to the spoken text. The tool wraps each segment as: `"Bicaralah dengan cepat, ekspresif, dan dramatis seperti narator dracin: <voice_over_text>"`. The model speaks the text after the colon while following the style hint. The instruction itself is not spoken aloud.  
- **New concept: deterministic loader tools.** Don't ask the LLM to re-read the YAML and reformat it. Give it two Python tools:  
  - `load_script_voiceover()` — reads `out/03_script/script.yaml`, returns parallel `labels` / `texts` arrays plus `title`.  
  - `synthesize_voiceover(labels, texts, voice_name)` — calls `gemini-2.5-flash-preview-tts` once per segment, prepending the speed/style instruction to each text, writes 24 kHz mono WAVs to `out/04_voiceover/NN_<label>.wav`.  
- **Throttling:** sleep `TTS_MIN_INTERVAL_SECONDS` between calls; retry on 429 with exponential backoff.  
- **Voice selection (lives in the skill):**  
  - Default: `Charon` (warm informative — works as a romantic narrator).  
  - For comedic / upbeat ideas: `Puck` (upbeat male) or `Aoede` (breezy female).  
  - For melodramatic / serious tones: `Kore` (firm female) or `Charon`.  
  - Pick one voice for the whole script — the narrator's voice should not shift between scenes.

### Build with Gemini CLI

Add two functions to `app/tools.py`:

1. `load_script_voiceover(script_path=None)` — reads the YAML at `out/03_script/script.yaml` (default), iterates `scenes`, returns `{status, labels: [...], texts: [...], count, title}` with per-scene `label` and `voice_over_text` as parallel arrays. Returns `{status: "error", error}` on missing file, bad YAML, or missing fields.  
2. `synthesize_voiceover(labels, texts, voice_name)` — uses `google.genai.Client(vertexai=True, location="global")` to call `gemini-2.5-flash-preview-tts` with `response_modalities=["AUDIO"]` and a `PrebuiltVoiceConfig(voice_name=voice_name)`. For each segment, send `contents` as the string `"Bicaralah dengan cepat, ekspresif, dan dramatis seperti narator dracin: " + text` — the leading style hint is consumed by the model and not spoken aloud, but it speeds up and dramatises the delivery. Loop over the parallel arrays (validate equal length), sleep at least `TTS_MIN_INTERVAL_SECONDS` (default 5\) between calls, retry on 429 with exponential backoff. Write each result as a 24 kHz mono WAV to `out/04_voiceover/NN_<safe_label>.wav`. Return `{status, voice_name, output_dir, files: [{label, text, path, bytes}]}`.

Then create `app/skills/voice-over/SKILL.md` describing a 3-step workflow: (1) call load\_script\_voiceover ONCE, (2) pick exactly one voice using the rule above based on the script's tone, (3) call synthesize\_voiceover ONCE with the parallel arrays. The skill must tell the LLM never to parse the YAML itself and never to loop with one call per segment. End with a "Voice Over Manifest" Markdown table format.

Add a `voice_over_agent` to `app/agent.py` with tools `[SkillToolset([voice_over_skill]), load_script_voiceover, synthesize_voiceover]`, output\_key="voiceover\_manifest", and the after\_agent\_callback for `out/04_voiceover/manifest.md`.

### Verify

ls \-la out/04\_voiceover/

\# Expect: manifest.md \+ 01\_hook.wav, 02\_setup.wav, 03\_meet-cute.wav, ...

\# Sum the WAV durations to confirm we're under 45 s

uv run python \-c "

import wave, glob

total \= 0

for p in sorted(glob.glob('out/04\_voiceover/\*.wav')):

    with wave.open(p) as w:

        d \= w.getnframes() / w.getframerate()

        print(f'{p}: {d:.2f}s')

        total \+= d

print(f'TOTAL: {total:.2f}s')

"

`TOTAL` should be ≤ 45 s. If it overruns, either tighten the `voice_over_text` lengths in the scriptwriter skill or make the speed hint more aggressive (e.g. add "*sangat cepat*").

## 2.5 Agent 5 — `image_gen_agent` (YAML → per-scene PNGs)

### Spec

- **Purpose:** Render one 1080×1920 still for every scene with Gemini Image.  
- **Tool needed:** `generate_scene_images(script_path=None)` — reads scenes from YAML, loops, calls `client.models.generate_content(model=IMAGE_MODEL, ..., image_config=ImageConfig(aspect_ratio="9:16"))`, writes `out/05_images/NN_<label>.png`.  
- **Prompt assembly (in this order):**  
  1. A neutral quality prefix (vertical 9:16, no rendered text, no logos, Southeast Asian setting).  
  2. **Character bible substitution:** for each character ID in the scene's `characters_in_scene` list, append `"<id>: <physical_description>; wearing <wardrobe_*>"` so the same person looks the same in every scene. The CEO uses `wardrobe_disguise` for scenes before the reveal and `wardrobe_reveal` from the `reveal` scene onward.  
  3. The scene's `image_prompt` (English) goes next.  
  4. The script's `style.visual_style` is appended as "Global art direction" so all scenes share the look.  
- **Why bibling matters:** without character substitution, Gemini Image picks a different face every call. You'll get six different actors playing the lead and the reveal lands flat. The bible costs \~30 extra tokens per prompt and saves the entire video.  
- **Skill:** tiny — call `generate_scene_images()` once, emit the manifest table.

### Build with Gemini CLI

Add `generate_scene_images(script_path=None)` to `app/tools.py`. It reads the YAML script (default `out/03_script/script.yaml`), iterates `scenes`, and for each one calls `genai.Client(vertexai=True, location="global").models.generate_content` with model from `IMAGE_MODEL` env var (default `gemini-2.5-flash-image`), `response_modalities=["IMAGE"]`, and `image_config=ImageConfig(aspect_ratio="9:16")`.

Assemble the prompt in this order: (1) a neutral quality prefix mandating vertical 9:16, modern Indonesian urban setting, semi-realistic illustration, no rendered text / logos / charts / speech bubbles, one clear focal point; (2) **character bible substitution** — for each ID in the scene's `characters_in_scene`, look it up in the top-level `characters` block and append `"<id>: <physical_description>; wearing <wardrobe>"`. Use `wardrobe_disguise` for scenes with label in `{hook, setup, meet-cute, obstacle}` and `wardrobe_reveal` for `{reveal, happy-ending}`. Fall back to `physical_description` alone if a wardrobe key is missing; (3) the scene's `image_prompt`; (4) the script's `style.visual_style` appended as "Global art direction".

Throttle with `IMAGE_MIN_INTERVAL_SECONDS` (default 8s) and retry on 429 with exponential backoff. Write `out/05_images/NN_<safe_label>.png` and return `{status, output_dir, files}`.

Create `app/skills/image-gen/SKILL.md` — a short skill that says: call generate\_scene\_images() ONCE with no args, then output an "Image Manifest" Markdown table.

Add an `image_gen_agent` to `app/agent.py` with tools `[SkillToolset([image_gen_skill]), generate_scene_images]`, output\_key="image\_manifest", and the after\_agent\_callback for `out/05_images/manifest.md`.

### Verify

ls \-la out/05\_images/

\# Expect: manifest.md \+ 01\_hook.png ... 06\_happy-ending.png

Open one of the PNGs and confirm it's 1080×1920, on theme, with no text overlays. **Spot-check character consistency**: open `01_hook.png` and `06_happy-ending.png` side-by-side — the CEO and love interest should look like the same people, just in different outfits. If they look like different actors, the bible substitution isn't reaching the image model — print the assembled prompt for one scene and confirm the character descriptions are in there.

## 2.6 Agent 6 — `video_builder_agent` (images \+ WAVs → MP4)

### Spec

- **Purpose:** Composite per-scene `(image, voice-over WAV)` pairs into a single MP4 with burned-in subtitles. Output ≤ 45 s.  
- **Tool needed:** `build_video(script_path=None, fps=30, subtitles=True, subtitle_font_size=32, subtitle_words_per_chunk=8)`.  
- **Per-scene loop:**  
  1. `AudioFileClip(wav)` → its `.duration` governs the scene's length.  
  2. `ImageClip(png).with_duration(duration)` → still as the visual base.  
  3. Split `voice_over_text` into \~8-word chunks (break at sentence punctuation), distribute time proportional to char count, and burn each chunk as two stacked `TextClip`s (dark shadow \+ white main with black stroke).  
  4. `.with_audio(audio)` and append to the clip list.  
- **Final step:** `concatenate_videoclips(clips, method="compose")` → write H.264/AAC MP4 to `out/06_video/final.mp4`.

### Build with Gemini CLI

Add `build_video(...)` to `app/tools.py` using moviepy. Read the YAML script (default `out/03_script/script.yaml`); for each scene, locate `out/05_images/NN_<label>.png` and `out/04_voiceover/NN_<label>.wav`; build an `ImageClip` with duration from the audio; if `subtitles` is True, chunk the `voice_over_text` into \~8-word groups (preferring sentence-punctuation breaks), distribute time proportional to char count, and burn each chunk as a shadow+main pair of TextClips at the lower-middle of the frame using a system TTF font (look it up via SUBTITLE\_FONT env var or a candidate list). Concatenate with `method="compose"` and write `out/06_video/final.mp4` at 30 fps H.264/AAC. Return `{status, output_path, duration_seconds, fps, subtitles_enabled, clips}`.

Create `app/skills/video-builder/SKILL.md`: tiny skill, "call build\_video() once with no args, then emit a 'Render Manifest' Markdown table".

Add `video_builder_agent` to `app/agent.py` with tools `[SkillToolset([video_builder_skill]), build_video]`, output\_key="render\_manifest", after\_agent\_callback for `out/06_video/manifest.md`.

### Verify

ls \-la out/06\_video/

\# Expect: final.mp4 \+ manifest.md

\# Confirm duration is at or under 45 s

uv run python \-c "

from moviepy import VideoFileClip

print(f'{VideoFileClip(\\"out/06\_video/final.mp4\\").duration:.2f}s')

"

Download the MP4 from Cloud Shell with the three-dot menu and watch it. If it's over 45 s, your TTS overruns are the cause — go tighten the scriptwriter's per-scene `voice_over_text` lengths.

**Emergency speed-up** if you can't re-run the LLM stages: pitch-safe 1.15× the WAVs in place with ffmpeg, then re-run only `build_video`:

for f in out/04\_voiceover/\*.wav; do

  ffmpeg \-y \-i "$f" \-filter:a "atempo=1.15" "$f.tmp.wav" && mv "$f.tmp.wav" "$f"

done

## 2.7 Wire everything into a `SequentialAgent`

Wrap all six agents in a `SequentialAgent` in `app/agent.py`:

root\_agent \= SequentialAgent(

    name="root\_agent",

    description="Dracin pipeline: ideate \-\> critique \-\> script \-\> voice-over \-\> images \-\> render.",

    sub\_agents=\[

        ideation\_agent, critic\_agent, scriptwriter\_agent,

        voice\_over\_agent, image\_gen\_agent, video\_builder\_agent,

    \],

)

app \= App(root\_agent=root\_agent, name="app")

Update `root_agent` to be this SequentialAgent instead of the lone `ideation_agent`.

`SequentialAgent` runs sub-agents in list order; each agent's `output_key` becomes a state variable the next agent can interpolate with `{key_name}` in its instruction.

## 2.8 Run the full pipeline end-to-end

agents-cli playground

Send any short prompt (the ideation agent doesn't read user input — it generates from the locked premise). Then inspect:

ls \-la out/

\# 01\_ideation/ideas.md       ← 5 dracin variations

\# 02\_critique/critique.md    ← scored rubric \+ winner

\# 03\_script/script.yaml      ← 6-scene script, ≤ 42 s

\# 04\_voiceover/manifest.md   ← \+ WAVs (spoken fast)

\# 05\_images/manifest.md      ← \+ PNGs

\# 06\_video/final.mp4         ← 🎬 ≤ 45 s

Download `final.mp4`:

cloudshell download out/06\_video/final.mp4

---

# Workshop exercises (pick what fits the time slot)

1. **Genre-shift the rubric.** Edit `app/skills/video-critic/SKILL.md` to add a 4th dimension — "kekonyolan" (comedic absurdity) — and see if the critic starts picking funnier variations.  
2. **Swap the trope.** Change the locked premise in the ideation agent's instruction from "CEO menyamar" to something else (long-lost twin, second-chance romance, time-traveller, etc.). The rest of the pipeline is trope-agnostic.  
3. **Make it even faster.** Edit `synthesize_voiceover` to prepend a more aggressive style hint (e.g. `"Bicaralah sangat cepat seperti narator iklan dramatis: "`) and see if you can fit 8 scenes in 45 s.  
4. **Pick a different voice per character.** Currently the script is single-narrator. Add a `speaker` field per scene in the YAML, and have `synthesize_voiceover` accept a `voices_by_label` dict mapping speakers to voice names.  
5. **Re-render only the video stage.** Delete `out/06_video/` and ask Gemini CLI to write a `run_from_images.py` script that calls `build_video()` directly — skips all LLM stages, lets you iterate on subtitles without re-paying for model calls.  
6. **Add background music.** Drop a royalty-free instrumental MP3 at `assets/bgm.mp3`, then extend `build_video` to mix it under the voice-overs at \~15 % volume using moviepy's `CompositeAudioClip`. Bonus: duck the music to \~5 % during scenes where `voice_over_text` is non-empty so the dialogue stays on top. Dracin without a swell under the reveal scene is a crime.  
7. **Day 2 — wire it to TikTok.** After the workshop, use the `tiktok-business` API or a scheduler like Metricool to auto-post the `final.mp4` plus a Bahasa Indonesia caption pulled from the script's `judul` field. Stretch goal.

---

# Cheat sheet

| Command | Purpose |
| :---- | :---- |
| `agents-cli install` | Install Python deps from `pyproject.toml` |
| `agents-cli playground` | Hot-reloading local web UI |
| `agents-cli lint` | Ruff \+ ty \+ codespell |
| `uv run pytest tests/unit tests/integration` | Run tests |
| `rm -rf out/` | Wipe artefacts for a clean re-run |
| `gemini` | Launch Gemini CLI inside the project |
| `agents-cli deploy` | (Day 2\) Deploy to Cloud Run / Agent Runtime |

---

# 🚨 Emergency Kit (only if you're stuck)

If something is broken, your AI co-pilot took a wrong turn, or you're running out of time, you can bail out to a known-good reference implementation. **Do not use this unless you actually need it** — the point of the workshop is to build the pipeline yourself.

### Option A: Start fresh from the reference repo

Throw away your in-progress work and clone the finished repo:

cd \~

rm \-rf dracin-ceo            \# delete your in-progress project (irreversible)

git clone \<REFERENCE\_REPO\_URL\> dracin-ceo

cd dracin-ceo

agents-cli install

agents-cli playground

Ask the workshop instructor for `<REFERENCE_REPO_URL>` — it's pinned to the version that matches this walkthrough. Note: the reference repo's ideation agent generates statistics/fallacy videos (the original use case). Swap the locked premise in `app/agent.py::ideation_agent.instruction` to match this dracin workshop if you want the same output.

### Option B: Cherry-pick a single piece

Sometimes you only need *one* file you can't get working — most commonly `app/tools.py` (the moviepy/Vertex glue) or one of the `SKILL.md` files. Clone the reference next to your project and copy:

cd \~

git clone \<REFERENCE\_REPO\_URL\> reference

\# Copy a single file, e.g. tools.py:

cp reference/app/tools.py \~/dracin-ceo/app/tools.py

\# Or one skill:

cp \-r reference/app/skills/video-scriptwriter \~/dracin-ceo/app/skills/

After lifting `tools.py`, you'll still need to add the speed-hint prefix to `synthesize_voiceover` yourself — the reference repo's TTS function does not prepend a style instruction.

### Option C: Pick up from a specific checkpoint

If you fell behind at, say, the image-gen step, copy everything *up to and including* that step from the reference and continue:

cp reference/app/tools.py        \~/dracin-ceo/app/tools.py

cp reference/app/persistence.py  \~/dracin-ceo/app/persistence.py

cp \-r reference/app/skills       \~/dracin-ceo/app/skills

\# Then edit your app/agent.py to wire up whichever agents you still need.

After any of these, re-run `agents-cli install` (in case dependencies changed) and `agents-cli playground`.

---

# Troubleshooting

- **`google.auth.exceptions.DefaultCredentialsError`** → re-run `gcloud auth application-default login`.  
- **`404 model not found`** → check `GOOGLE_CLOUD_LOCATION`. Set it to `global` in `app/agent.py`; don't change the model string.  
- **`RESOURCE_EXHAUSTED` / 429** → the retry wrappers will back off automatically. If it happens repeatedly, raise `TTS_MIN_INTERVAL_SECONDS` / `IMAGE_MIN_INTERVAL_SECONDS` in `.env`.  
- **Video runs over 45 s** → the TTS is too slow. Make the style prefix more aggressive (`"sangat cepat"`), or have the scriptwriter cut a scene, or shorten per-scene `voice_over_text`.  
- **TTS speaks the style instruction aloud** → the prefix wasn't recognised as an instruction. Try a clearer separator (colon \+ space is usually enough) and an imperative verb (`"Bicaralah ..."`).  
- **Script doesn't parse** → the LLM probably added code fences or a preamble. Tighten the scriptwriter instruction; do NOT hand-edit `script.yaml` mid-run.  
- **All 5 ideas feel like the same story** → the ideation prompt's "vary five things" line isn't being respected. Tighten it: list the five axes explicitly and require each axis to differ across all 5 ideas.  
- **The CEO has a different face in every scene** → the character bible isn't reaching the image model. Print the assembled prompt inside `generate_scene_images` and confirm the `physical_description` string is in there. If your YAML doesn't have a `characters` block, re-run the scriptwriter — older outputs from before you added the bible won't have one.  
- **Video is 47 s and re-running TTS would blow my time budget** → use the `ffmpeg atempo=1.15` one-liner in §2.6 to speed the WAVs in place, then re-run only `build_video()` via a small Python script.

Happy filming 🎬💍  
