# GhostWriter plugins

English · [Deutsch](README.md)

Optional extensions for [GhostWriter](https://github.com/ploeffler/GhostWriter). Each plugin lives in its own folder `plugins/<name>/` and has its own versions (one tag per plugin, e.g. `film-v0.3.0`). Books receive enabled plugins through the daily update run.

The format (`plugin.yml`, wrappers per chat client) lives in the core: [Plugins](https://github.com/ploeffler/GhostWriter/blob/main/docs/PLUGINS.en.md), schema `schemas/plugin.schema.json` ([#2](https://github.com/ploeffler/ghostwriter-plugins/issues/2)). Example: [`plugins/hello/`](plugins/hello/). Plugins: [`fal`](plugins/fal/) (working rules for media with fal.ai, [#804](https://github.com/ploeffler/GhostWriter/issues/804)), [`film`](plugins/film/) (teaser and short film, [#3](https://github.com/ploeffler/ghostwriter-plugins/issues/3)), [`figuren`](plugins/figuren/) (character images and talking to characters, [#6](https://github.com/ploeffler/ghostwriter-plugins/issues/6)), [`erinnerung`](plugins/erinnerung/) (anecdotes and material, [#5](https://github.com/ploeffler/ghostwriter-plugins/issues/5)), [`leserunde`](plugins/leserunde/) (test-reader questionnaire and evaluation, [#7](https://github.com/ploeffler/ghostwriter-plugins/issues/7)), [`guide`](plugins/guide/) (guide books as units, [#1](https://github.com/ploeffler/ghostwriter-plugins/issues/1)), `hello` (example).

## Releasing a version (set the tag)

The update run in a book reads a plugin's version from its tag `<name>-v<version>` (e.g. `film-v0.1.0`). After merging a new version, set the tag: Actions → "Plugin-Tag setzen" → enter the plugin name (the version comes from `plugins/<name>/plugin.yml`; an existing tag is never moved).

## Checks

As in the main repository: locally run only the tests of the plugin you changed; `validate` on GitHub does the rest.

```
python scripts/run_tests.py --plugin film     # one plugin's tests
python scripts/run_tests.py --shared          # tests of the shared scripts
python scripts/run_tests.py                   # everything, in parallel per module
git diff --name-only origin/main > /tmp/changed.txt && python scripts/select_tests.py --files /tmp/changed.txt
```

In a pull request, `validate` runs only the tests of the changed plugins. Shared scripts, workflows and `requirements.txt` trigger the full suite; text-only changes run no tests. On `main`, tests are not repeated when the pull request already checked the same tree fully and successfully.

## Checking the format

`python scripts/check_plugins.py` checks all plugins against the core's format (core via `GHOSTWRITER_CORE` or as a sibling folder `../GhostWriter`); `python scripts/build_wrappers.py plugins/hello` shows the generated wrapper. The format itself lives only in the core.
