# Audiobook

English · [Deutsch](README.md)

Plugin **hoerbuch** (Q126, [GhostWriter#1007](https://github.com/ploeffler/GhostWriter/issues/1007)): have one chapter or selected sections of a book read aloud. The read text is built from the manuscript and checked against it, every section is narrated on its own, a second run reuses finished sections, and the result is a chapter WAV and MP3 plus metrics and licence details.

Everything runs on the machine that runs the engine – in a book repository that is the Actions runner. The plugin downloads **no** model weights and bundles **no** voice files; it talks to the running engine over HTTP.

## Capability levels

| Level | What works | Requirement |
|---|---|---|
| Chat only | Instructions, order, limits, checklist for the listening check | nothing |
| With a script environment | Read text with word comparison, narration, resumption, chapter files, metadata | Python, `pyyaml`; `ffmpeg` for MP3 |
| With the engine | the narration itself | engine `craitech/tontaube` on a fixed commit, CPU is enough |

## Enable

```yaml
# ghostwriter.yml
plugins:
  hoerbuch: {}
```

The workflow itself arrives in the book with **GhostWriter 2.2.0** (`.github/workflows/hoerbuch.yml`). You start it by hand with a chapter and optional sections; it writes:

- **audio files** (`abschnitt-NN.wav`, plus `kapitel.wav` and `kapitel.mp3` for a complete chapter) as attachments of the release `hoerbuch-<chapter>` in the book repository,
- **read text and metadata** (`lesetext.txt`, `abschnitte.json`, `messwerte.json`, `hoerbuch.yml`) as a commit under `exports/hoerbuch/<chapter>/`.

Chat command: **Audiobook** (HB).

## Scripts

```
python scripts/hoerbuch.py prepare  --chapter chapters/<chapter> --output <folder>
python scripts/hoerbuch.py check    --chapter chapters/<chapter>
python scripts/hoerbuch.py run      --chapter chapters/<chapter> --output <folder> --engine http://127.0.0.1:8080 \
                                    --deadline-seconds 18000 --engine-ref <commit> --tag hoerbuch-<chapter>
python scripts/hoerbuch.py assemble --output <folder>
```

The scripts live in the book under `.ghostwriter/plugins/hoerbuch/scripts/`. Details, limits and the full flow are in [`ANLEITUNG.md`](ANLEITUNG.md).

## Data in the book

`exports/hoerbuch/<chapter>/`: read text, section index, metrics and `hoerbuch.yml` with chapter, title, tag, model, revisions, voice, engine revision, sections and completeness. Audio never enters the repository; it is an attachment of the release. The manuscript is only read.

## Licence and sources (A25)

- **Engine:** [craitech/tontaube](https://github.com/craitech/tontaube), Apache-2.0, pinned to commit `32e683d6b06ed81b0fcbb225eb2f19659da8476b` (v1.4.0). The plugin ships no engine code and only calls the HTTP interface.
- **Model:** TontaubeV1.1-Turbo, [Tontaube Community Model License 1.0](https://huggingface.co/TontaubeAI/TontaubeV1.1-Turbo/blob/991eeb789f666d2ccb58e3a0f8175fc52f255874/LICENSE) – **not** an open-source licence. Non-commercial and research use is free; commercial use is free up to **200,000 EUR** consolidated gross revenue, above that a commercial licence is required (30-day transition). Offering speech generation as a hosted service requires a commercial licence regardless of revenue. Commercial users state **“Powered by TontaubeV1”**.
- **Fixed revisions:** Turbo `991eeb789f666d2ccb58e3a0f8175fc52f255874`, decoder/48 kHz upsampler TontaubeV1.1-Flash `7f320ee371f27742afff24ad5216e28287ea5b50` (Apache-2.0). Both are recorded in `hoerbuch.yml` and in the generated metadata. The weights are downloaded from Hugging Face at run time; the plugin does not verify the providers' checksum lists (`cpu/export.json`, `SHA256SUMS`) itself, the core workflow records the revisions.
- **Third-party components:** Qwen3-1.7B (Apache-2.0, inside the codebook), VibeVoice (MIT), DualCodec codebook tables (MIT), AP-BWE (MIT), ClearerVoice MossFormer2_SR (Apache-2.0). Notices are in the engine's `NOTICE`/`THIRD_PARTY_NOTICES` and in the model's `THIRD_PARTY_NOTICES.md`.
- **Voice “Juri”:** bundled synthetic reference, MIT-licensed (Cremer & Cremer Technologies UG). No real person is named.
- **Generated audio:** the licence claims no ownership of outputs; rights to the manuscript and speaker texts stay with the author. Do not pass outputs on as training data for speech, voice conversion or dubbing models, and do not imitate real people. Audiobooks on distribution platforms usually require the label **AI voice** – platform law, not a licence term.

## Limits

- One chapter per run, never the whole book; a deadline and partial runs instead of endless loops.
- No audio in the repository; the release stays inside the book repository and therefore private while the repository is private.
- No weights, no voice files, no engine code in the plugin or book repository.
- The plugin expects 16-bit PCM from the engine (which is what it delivers); any other format aborts instead of joining unusable audio.
- The word comparison checks words and their order, not pronunciation or emphasis. The listening check stays with a human.
