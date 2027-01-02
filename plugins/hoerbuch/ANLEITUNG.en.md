# Audiobook (HB) – instructions

## What it is for

Have one chapter of a book read aloud: build the read text from the manuscript, check it against the manuscript, narrate section by section, resume where possible, join the chapter and archive it with metrics and licence details. It is made for `.github/workflows/hoerbuch.yml` in the book repository, started by hand (Actions → “Hörbuch mit Tontaube erzeugen”); the same steps work by hand with a running engine.

The scripts live in the book under `.ghostwriter/plugins/hoerbuch/scripts/hoerbuch.py`. Without a script environment only the instructions remain: order, limits, checklist.

## Rules that always apply

- **Only the manuscript is read aloud.** Read text comes exclusively from `## Manuskript` and the section titles. Notes, review markers (`[QUELLE PRÜFEN …]`, `[PLATZHALTER-ANEKDOTE …]`, `[MEDIZIN PRÜFEN …]`, `[RECHT PRÜFEN …]`, `[KONTINUITÄT PRÜFEN …]`, `[ÜBERSETZUNG PRÜFEN …]`), table separator rows and footnote marks never reach the audio; the number of removed markers is recorded in the metadata.
- **The manuscript is never changed.** Reading yes, writing no. Sources and front matter stay as they are.
- **Never a whole book in one run.** One chapter per run, at most selected sections. A chat never shows a whole book.
- **No weights, no voices in the repository.** Never put model or voice files into the plugin or book repository. The engine downloads them from Hugging Face at run time; the workflow records the revisions.
- **Fixed revisions.** Model Turbo `991eeb789f666d2ccb58e3a0f8175fc52f255874`, decoder TontaubeV1.1-Flash `7f320ee371f27742afff24ad5216e28287ea5b50`, engine `32e683d6b06ed81b0fcbb225eb2f19659da8476b`. No tag resolution, no `main`.
- **Speak locally only.** The plugin calls only the given engine address (default `http://127.0.0.1:8080`). No provider key, no cost per call, no paid service.
- **Audio stays in the book repository.** Audio files are attachments of the release `hoerbuch-<chapter>`; read text and metadata live under `exports/hoerbuch/<chapter>/`. None of it belongs in the manuscript or an edition.
- **Do not report as finished what was not checked.** The word comparison checks words and their order. Pronunciation, emphasis and audibility are checked by a human; without a listening check say “narrated”, not “audibly checked”.
- **Pronunciation up front, approval afterwards.** Names, places and terms carry a confirmed pronunciation in `exports/hoerbuch/aussprache.yml` before the first section is narrated; a chapter only counts as approved once the author approves it after the listening check. Both live in the book, not in the plugin.

## Flow

### 1. Choose chapter and sections

Name the chapter by folder (`01-endlich-eine-erklaerung`) or number (`1`); sections by number (`1.2`), stable id (`sec-01-02-…`) or file name. Empty means: all sections of the chapter.

### 2. Confirm the pronunciation (up front, no engine)

```
python scripts/hoerbuch.py aussprache --buch . --chapter chapters/<chapter> --offen
python scripts/hoerbuch.py aussprache --buch . --setzen "Moira" --sprech "Moi-ra" --von <name>
python scripts/hoerbuch.py aussprache --buch . --entfernen "Moira"
```

The suggestions come from the book: the term list `translation/terms.yml` (kinds name, place, term – [#75](https://github.com/ploeffler/GhostWriter/issues/75)), characters from `ghostwriter.yml`, places and their other names from `story/places.yml`. The pronunciation is a spelling for the engine (“Moi-ra”), not phonetic script; it applies to whole words only, case does not matter.

`--offen` lists the terms of the chapter without a confirmed pronunciation and then returns 1. Whatever stays open is recorded in `hoerbuch.yml` after the run (`aussprache.offen`) and blocks the approval. The confirmed pronunciation belongs in a commit: the Actions run reads it from the branch it starts on.

The word comparison runs **before** the pronunciation is applied. It still checks the words and their order against the manuscript; the pronunciation only changes what the engine reads.

### 3. Check the read text (no engine)

```
python scripts/hoerbuch.py prepare --chapter chapters/<chapter> --output <folder>
python scripts/hoerbuch.py check   --chapter chapters/<chapter>
```

`prepare` writes `lesetext.txt` (with the pronunciation applied) and reports sections, words, removed markers and the pronunciation. `check` compares the manuscript words with the read text per section and names the first difference. A difference is a bug in the read-text builder – not in the manuscript – and is reported, not worked around.

### 4. Narrate

```
python scripts/hoerbuch.py run --chapter chapters/<chapter> --output <folder> \
  --engine http://127.0.0.1:8080 --deadline-seconds 18000 \
  --engine-ref 32e683d6b06ed81b0fcbb225eb2f19659da8476b --tag hoerbuch-<chapter> \
  [--section chapters/<chapter>/sections/<file>.md ...] [--run-url <address>] [--vollstaendig true|false]
```

The run checks the engine (`/readyz`), builds the read text, reuses existing sections and narrates the rest. Every finished section is written immediately, so an abort costs nothing.

- **Resumption:** an existing `abschnitt-NN.wav` is reused only if the text checksum in the WAV comment (`text-sha256=…`) matches the current read text. Otherwise it is narrated again. Changed sections are detected, unchanged ones are not regenerated.
- **Deadline:** `--deadline-seconds` limits the narration. When it is reached the run fails; finished sections stay and the same call continues.
- **Numbers:** `abschnitt-NN.wav` counts along the chapter's section list, not the selection. A partial run therefore creates `abschnitt-03.wav` as 03 even if only that section was chosen.
- **Chapter files:** `kapitel.wav` and `kapitel.mp3` are created only when all sections of the chapter exist. A partial run neither creates nor overwrites them.

### 5. Check and accept the result

`hoerbuch.yml` (chapter, title, tag, state of the read text, model, revisions, voice, engine revision, sections, completeness, audio, pronunciation, approval, licence details), `abschnitte.json` (per section words, checksum, duration, reused), `messwerte.json` (generation time, audio time, factor, totals). The core workflow attaches the audio files to the release and commits read text and metadata to the work branch; acceptance comes after confirmation.

### 6. Listening check

Listen to a sample per chapter: start, one transition, one name, one number, one foreign word. Note anything odd; it is a reason for a new version of the section (change the text or correct the pronunciation in `aussprache.yml`), not for quietly moving on.

### 7. Approve the chapter

```
python scripts/hoerbuch.py freigabe --chapter chapters/<chapter> --buch . --setzen --von <name> [--notiz "…"]
python scripts/hoerbuch.py freigabe --chapter chapters/<chapter> --buch .      # check
python scripts/hoerbuch.py freigabe --chapter chapters/<chapter> --buch . --zuruecknehmen
```

The approval writes `exports/hoerbuch/<chapter>/freigabe.yml` with the state of the read text, number of sections, name, date and note. It is only possible if the chapter is fully narrated, the state matches the current read text and the pronunciation of every term in the chapter is confirmed. If the read text changes afterwards, `freigabe` reports “Freigabe veraltet” and returns 1; then narrate again, listen again, approve again.

The approval is a statement in the book, not a lock: it prevents neither a new run nor attaching to the release.

## Result files

| File | Content |
|---|---|
| `lesetext.txt` | text that is read, sections separated by a blank line |
| `abschnitte.json` | per section `section`, `number`, `title`, `source`, `words`, `text_sha256`, `markers`, `audio`, `seconds`, `reused` |
| `messwerte.json` | model, voice, revisions, deadline, per section generation and audio time, factor, totals, status |
| `hoerbuch.yml` | chapter, folder, title, tag, `stand`, model, revision, decoder, voice, engine, sections, `vollstaendig`, `audio`, `aussprache` (applied, open, file), `freigabe` (status, name, date, state), `generated_at`, `run`, licence block |
| `abschnitt-NN.wav` | one section, text checksum in the comment |
| `kapitel.wav`, `kapitel.mp3` | the whole chapter with 0.45 s pause between sections (MP3 only with `ffmpeg`) |
| `exports/hoerbuch/aussprache.yml` | confirmed pronunciations of the book: `begriff`, `sprech`, `von`, `am`, `notiz` |
| `exports/hoerbuch/<chapter>/freigabe.yml` | approval of the chapter: `stand`, `abschnitte`, `von`, `am`, `notiz` |

## Limits and errors

- **Exit 0** only if every chosen section exists and the text is complete. **1** = error or deadline reached (partial result stays). **2** = unusable call, e.g. a section that does not belong to the chapter.
- `aussprache --offen` returns 1 while terms in the chapter have no confirmed pronunciation; `freigabe` returns 1 while the chapter is open or the approval is outdated.
- Engine unreachable: message before the first job; start the server (the core workflow waits for `/readyz` itself).
- Audio format changes between sections: abort, because WAV parts would not join cleanly.
- `kapitel.mp3` missing: no `ffmpeg` – the WAV stays valid, a hint is recorded in the metadata.
- Several chapters or the whole book: not in one run. Start per chapter.

## Licence note for the handover

When naming the method: engine [craitech/tontaube](https://github.com/craitech/tontaube) (Apache-2.0), model TontaubeV1.1-Turbo under the [Tontaube Community Model License 1.0](https://huggingface.co/TontaubeAI/TontaubeV1.1-Turbo/blob/991eeb789f666d2ccb58e3a0f8175fc52f255874/LICENSE), commercial use free below 200,000 EUR revenue, above that a commercial licence; a hosted speech generation service always needs a commercial licence; commercial users state “Powered by TontaubeV1”. Do not use “Tontaube” as a product or brand name. Generated audio: rights to the manuscript stay with the author, do not pass it on as training data, label it as an AI voice, do not imitate real people.
