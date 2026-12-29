# Publish

English · [Deutsch](README.md)

Library-wide plugin for a GhostWriter library ([#1329](https://github.com/ploeffler/GhostWriter/issues/1329)): deliver the library to targets. Each target can be switched on separately and has its own configuration, secret, status, dry run and “publish now”; one target never blocks the others.

**State 0.1.0.** The shell and the **Website/PWA** target (GitHub Pages) are built. The **SFTP/web space** (Q587) and **WordPress** (Q588) targets follow as separate files under `scripts/targets/`; the interface is described in [`ANLEITUNG.md`](ANLEITUNG.md#neues-ziel-anlegen-q587-q588) (German).

## Switching it on

Library settings → tab “Library” → **Library plugins**: enable `publish`. For each target a card appears with fields, secret name, status, **dry run** and **publish now**.

```yaml
# assistant.yml, default branch of the library
plugins:
  publish:
    enabled: true
    config:
      targets:
        website:
          site_repo: owner/pages-site
          secret: SITE_TOKEN
          source: build
```

Secrets: `SITE_TOKEN` or `SITE_DEPLOY_KEY`, write access to the site repository only, environment variable only – never in the library.

## Commands

```
python scripts/plugins.py library . --json
python scripts/plugins.py library-run publish . --target website            # dry run
python scripts/plugins.py library-run publish . --target website --apply    # publish
```

The state per target lives in `plugins/publish/status.yml` (green, yellow, red, grey) and on the card.

## Limits

- Approved sections only; anything no longer approved disappears on the next run.
- The public site repository holds only the built site, no book text and no library data.
- The plugin grants no approval and changes no manuscript.
- No secret values in the display, a file or a log.

Full text (German): [`ANLEITUNG.md`](ANLEITUNG.md).
