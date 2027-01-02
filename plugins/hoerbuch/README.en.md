# Audiobook

English · [Deutsch](README.md)

Plugin **hoerbuch** (Q126, [GhostWriter#1007](https://github.com/ploeffler/GhostWriter/issues/1007); pronunciation and approval: [#653](https://github.com/ploeffler/GhostWriter/issues/653), Q614; voices per character and further speech services: Q615): have one chapter or selected sections of a book read aloud. The read text is built from the manuscript and checked against it, the pronunciation of names, places and terms is confirmed up front and stored in the book, every section is narrated on its own, a second run reuses finished sections, and the result is a chapter WAV and MP3 plus metrics, per-chapter approval and licence details. Dialogue can optionally be spoken with its own voice per character, and a single section can be regenerated without repeating the chapter.

Everything runs on the machine that runs the engine – in a book repository that is the Actions runner. The plugin downloads **no** model weights and bundles **no** voice files; it talks to the running engine over HTTP. The local engine stays the default and costs nothing per call. Optionally another speech service (first ElevenLabs) speaks instead, using the **owner's own key**; the run then shows the cost up front and starts only after explicit confirmation.

## Capability levels

| Level | What works | Requirement |
|---|---|---|
| Chat only | Instructions, order, limits, checklist for the listening check, confirm pronunciation | nothing |
| With a script environment | Read text with word comparison, pronunciation, narration, resumption, chapter files, metadata, per-chapter approval | Python, `pyyaml`; `ffmpeg` for MP3 |
| With the engine | the narration itself | engine `craitech/tontaube` on a fixed commit, CPU is enough |
| With a service key | narration through a provider instead of the local engine, voices per character | secret `ELEVENLABS_API_KEY` of the owner, network access; cost per character |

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
python scripts/hoerbuch.py aussprache --buch . --chapter chapters/<chapter> --offen
python scripts/hoerbuch.py aussprache --buch . --setzen "Moira" --sprech "Moi-ra" --von <name>
python scripts/hoerbuch.py freigabe --chapter chapters/<chapter> --buch . --setzen --von <name>
python scripts/hoerbuch.py freigabe --chapter chapters/<chapter> --buch .
python scripts/hoerbuch.py stimmen   --buch . --dienst lokal --setzen "Moira" --stimme <voice> --von <name>
python scripts/hoerbuch.py stimmen   --buch . --dienst elevenlabs --liste
python scripts/hoerbuch.py kosten    --chapter chapters/<chapter> --buch . --dienst elevenlabs
```

The scripts live in the book under `.ghostwriter/plugins/hoerbuch/scripts/`. Details, limits and the full flow are in [`ANLEITUNG.md`](ANLEITUNG.md).

## Pronunciation and per-chapter approval

The engine mispronounces names, places and terms from the term list unless it is told how to say them. So the pronunciation is fixed **before** narration and stored in the book:

- **Suggestions** come from the book itself: the term list `translation/terms.yml` ([#75](https://github.com/ploeffler/GhostWriter/issues/75), kinds name, place, term), characters from `ghostwriter.yml` and places from `story/places.yml` including their other names.
- **Confirmation** per term with `aussprache --setzen "<term>" --sprech "<pronunciation>"`; that writes `exports/hoerbuch/aussprache.yml` with name and date. The pronunciation is a spelling for the engine (“Moi-ra”), not phonetic script.
- **Applied** in the read text: one pass, longest term first, whole words only, case-insensitive. The word comparison runs **before** that against the manuscript; it still checks words and their order, not the pronunciation.
- **Open** is whatever appears in the chapter without a pronunciation: the run reports it as a warning and records it in the metadata (`aussprache.offen`), and the approval refuses it.
- **Approval per chapter:** after the listening check the author approves the chapter with `freigabe --setzen --von <name>`; that writes `exports/hoerbuch/<chapter>/freigabe.yml`. Only a fully narrated chapter with confirmed pronunciation can be approved. If the read text changes afterwards, the approval counts as **outdated** and has to be given again.

The core workflow passes nothing new to the plugin: it reads `exports/hoerbuch/aussprache.yml` from the book it runs in. For the pronunciation to reach the Actions run, it has to be committed on the branch the run starts from.

## Voices per character (dialogue)

Dialogue can have its own voice. The assignment lives in the book, not in the plugin, and is **optional**:

- `exports/hoerbuch/stimmen.yml` holds `dialoge: true` or `false` (default `false`), the narrator's voice and one voice per character – per service (`lokal`, `elevenlabs`). `stimmen --setzen "<character>" --stimme "<voice>"` writes the file, `stimmen --entfernen` removes an entry, `stimmen` alone shows the current state.
- Only what the text states **explicitly** is assigned: a character from `stimmen.yml` near a verb of saying (sagte, fragte, flüsterte …), before or after the quoted speech. With **several** characters or none named, the narrator speaks, and the spot appears as a warning in the run and as `sprecher.unklar` in `hoerbuch.yml` (section, paragraph, reason). Nothing is guessed.
- Quotation marks (`„…“`, `»…«`, `"…"`) are not spoken. Without a closing mark the rest counts as narration and is reported.
- Every change of speaker is its own request to the service (0.15 s pause in between). A section's checksum covers speakers and voices: change a voice and the section is narrated again, and an approval counts as outdated.

## Further speech service: cost before the run

The local engine stays the default (`--dienst lokal`). `--dienst elevenlabs` speaks through the owner's key:

- **Key:** from the environment only (`ELEVENLABS_API_KEY`, stored as a secret). It travels only in the request header, never into a file, an output or a log; if it is missing the run says so and names the secret.
- **Cost before the run (per [#66](https://github.com/ploeffler/GhostWriter/issues/66)):** `kosten` shows the sections, the characters, what will be newly spoken and the price. The plugin does not invent a price: it reads it from `exports/hoerbuch/preise.yml` in the book, with source and check date. Without an entry it says “kein Preis hinterlegt” – no number.
- **Confirmation:** `run` shows the same plan and prints the mark; speech starts only with `--kosten-bestaetigt <mark>`. Without the mark, or with a wrong one, the run ends with exit code 3 and without a single request to the service. The mark belongs to exactly that plan: change text, voice, price or section selection and it changes.
- **Interface (official documentation, checked 2027-01-02):** `POST https://api.elevenlabs.io/v1/text-to-speech/<voice_id>?output_format=pcm_24000`, headers `xi-api-key` and `Content-Type: application/json`, body `{"text": …, "model_id": …}`, response raw PCM (16 bit, little endian, mono, 24 kHz). Voices come from `GET /v1/voices` (`stimmen --liste`). `language_code` is not sent because the documentation excludes it for `eleven_multilingual_v2`. Sources: [Create speech](https://elevenlabs.io/docs/api-reference/text-to-speech/convert), [List voices](https://elevenlabs.io/docs/api-reference/voices/search).
- **No invented price, no invented voice:** a voice ID comes from `stimmen.yml` or from `--voice`; the plugin knows no provider IDs by heart.

## Regenerating single spots

`run --neu <number>` narrates the named sections again even if a matching file exists; all others are still reused. `--section <file> --neu <number>` regenerates exactly one spot. Without `--neu` the checksum in the WAV comment decides; since 0.3.0 it also covers service, voice and service model. Changing the service, the voice or the model therefore narrates the sections again instead of taking finished files from another service. Sections from 0.2.0 (local engine, voice `Juri`) stay valid with the same settings.

`--dialog true|false` overrides `dialoge` from `stimmen.yml` for this run; without it the book decides.

## Data in the book

`exports/hoerbuch/<chapter>/`: read text, section index, metrics and `hoerbuch.yml` with chapter, title, tag, state of the read text, service, model, revisions, voice, engine revision, sections, completeness, speakers and unclear spots, cost, applied and open pronunciation and the state of the approval. Plus `exports/hoerbuch/aussprache.yml` (confirmed pronunciations), `exports/hoerbuch/stimmen.yml` (voices per character and dialogue setting), `exports/hoerbuch/preise.yml` (price per 1000 characters with source and check date, paid services only) and `exports/hoerbuch/<chapter>/freigabe.yml` (approval of the chapter). Audio never enters the repository; it is an attachment of the release. The manuscript is only read.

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
- Dialogue is assigned only where the text states it explicitly; everything else is spoken by the narrator and recorded as unclear in the metadata. The detection reads the text, it does not understand it.
- A paid service runs only with the owner's key and only after a confirmed plan. The plugin knows no provider price and does not bill; it estimates from the stored price and the character count.
- The word comparison checks words and their order, not emphasis or sound. Pronunciation inserts the confirmed spelling; whether it sounds right only the listening check shows, and that stays with a human.
- The per-chapter approval is a statement in the book, not a lock: it prevents neither a new run nor attaching to the release. What is approved is recorded in `hoerbuch.yml` (`freigabe.status`).
