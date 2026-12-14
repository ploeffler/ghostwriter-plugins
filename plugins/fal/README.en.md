# fal

[Deutsch](README.md) · English

Working rules and pitfalls for media with fal.ai: images, characters, training and videos. The plugin is a **pure guide** (`kinds: [instructions]`); it builds no provider access of its own and holds no key. Jobs run through the core's media queue (fal.ai, GhostWriter#701) with the owner's key and budget.

## What the plugin provides

- **Guide for assistants** (`ANLEITUNG.md`): setup, training and files, assets and characters, model choice, scenes, working rules and a checklist.
- **No scripts, no own data, no network access.** The plugin changes nothing in the manuscript and does not bill anything.

## Enabling

```yaml
# ghostwriter.yml
plugins:
  fal: {}
```

Command: **fal** (short FA).

## Setup in brief

- Choose a cloud environment and allow the hosts: `*.fal.ai`, `*.fal.media`, `fal.run`, `queue.fal.run`.
- Enter the secret with the owner: header `Authorization`, prefix `Key`, value `<id>:<secret>`.
- New or changed secrets take effect only in a **new** session.
- Details: `docs/DIENSTE-NUTZEN.md` in the core (#803), host list (#958).

## Pitfalls (excerpt)

- A training run without an uploaded ZIP file fails with **422** (`images_data_url` is `null`).
- LoRA files (`.safetensors`) are not an asset type; trainings appear only under “Requests”. Record the URL and `request_id` yourself.
- Characters have up to 20 reference images and an `@` name; create age stages as separate characters.
- A LoRA holds one character; reference-image models keep several characters consistent.
- fal has no scene or storyboard function; model scenes as numbered subcollections with prompts.
- Before every generation, state the costs and ask for approval.

## Observations

Prices and limits (e.g. about 0.08 USD per image, 20 reference images) are observations from 28 November 2026 and must be confirmed on the fal pages before use. Rights to results: #832.

## Check

```
python scripts/run_tests.py --plugin fal
```
