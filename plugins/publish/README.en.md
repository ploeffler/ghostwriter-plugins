# Publish

English · [Deutsch](README.md)

Library-wide plugin for a GhostWriter library ([#1329](https://github.com/ploeffler/GhostWriter/issues/1329)): deliver the library to targets. Each target can be switched on separately and has its own configuration, secret, status, dry run and “publish now”; one target never blocks the others.

**State 0.3.0.** The shell and the **Website/PWA** (GitHub Pages), **SFTP/FTPS/rsync** (web space, Q587) and **WordPress** (REST API, Q588) targets are built; the interface for further targets is described in [`ANLEITUNG.md`](ANLEITUNG.md#neues-ziel-anlegen-q587-q588) (German).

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

Secrets: `SITE_TOKEN` or `SITE_DEPLOY_KEY`, write access to the site repository only, environment variable only – never in the library. The SFTP/FTPS/rsync target uses `SFTP_KEY` (SFTP, rsync) and `SFTP_PASSWORD` (SFTP, FTPS); the planned WordPress target registers `WP_APP_PASSWORD` (Q588).

**Buttons and action:** Dry run and “publish now” start the `publish.yml` action on the default branch (manual start, “publish now” asks first); without the action or the “Actions” permission the button copies the command for the chat. The action commits the state to `plugins/publish/status.yml`.

## WordPress (Q588)

Target `wordpress`: publishes the approved sections through the REST API. HTTPS address only, a dedicated user with an
application password in the `WP_APP_PASSWORD` secret. The outline region → book → chapter → section becomes parent
pages or – with `form: beitraege` – nested categories; depth (`kapitel`, `abschnitt`, `unterabschnitt`), numbers in the
title and announcements can be set, with a per-book exception under `books`.

```yaml
targets:
  wordpress:
    address: https://blog.example.org
    user: editor
    form: seiten
    depth: kapitel
    announcements: true
```

Ownership: own user, own subtree and pages carrying the “verwaltet von GhostWriter” marker only; a taken slug or a
hand-made page aborts with a message. `public.content` follows the website (`approved`, `draft`, `excerpt`, `listing`);
`edition` and unknown values are skipped with a note. Anything withdrawn goes to the trash,
never deleted for good. Images in the text are not uploaded and inline HTML is treated as text – the run names both.
A dry run writes nothing and names the trash.

## Commands

```
python scripts/plugins.py library . --json
python scripts/plugins.py library-run publish . --target website            # dry run
python scripts/plugins.py library-run publish . --target website --apply    # publish
```

The state per target lives in `plugins/publish/status.yml` (green, yellow, red, grey) and on the card.

## Limits

- Approved sections only; anything no longer approved disappears on the next run.
- The public site repository holds the built page without the manuscript, without any unpublished content and without library data. A prepared folder (`source: folder`) also counts only with `site-status.json` and `publish: true`.
- On a web space, only a folder of its own is mirrored: deletes happen only in an empty target folder or one carrying the `.ghostwriter-publish` marker; host keys and FTPS certificates are always verified.
- The plugin grants no approval and changes no manuscript.
- No secret values in the display, a file or a log.

Full text (German): [`ANLEITUNG.md`](ANLEITUNG.md).
