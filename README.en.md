# GhostWriter plugins

English · [Deutsch](README.md)

Optional extensions for [GhostWriter](https://github.com/ploeffler/GhostWriter). Each plugin lives in its own folder `plugins/<name>/` and has its own versions (one tag per plugin, e.g. `film-v0.3.0`). Books receive enabled plugins through the daily update run.

The format (`plugin.yml`, wrappers per chat client) lives in the core: [Plugins](https://github.com/ploeffler/GhostWriter/blob/main/docs/PLUGINS.en.md), schema `schemas/plugin.schema.json` ([#2](https://github.com/ploeffler/ghostwriter-plugins/issues/2)). Example: [`plugins/hello/`](plugins/hello/). Plugins: [`fal`](plugins/fal/) (working rules for media with fal.ai, [#804](https://github.com/ploeffler/GhostWriter/issues/804)), [`film`](plugins/film/) (teaser and short film, [#3](https://github.com/ploeffler/ghostwriter-plugins/issues/3)), [`figuren`](plugins/figuren/) (character images and talking to characters, [#6](https://github.com/ploeffler/ghostwriter-plugins/issues/6)), [`erinnerung`](plugins/erinnerung/) (anecdotes and material, [#5](https://github.com/ploeffler/ghostwriter-plugins/issues/5)), [`leserunde`](plugins/leserunde/) (test-reader questionnaire and evaluation, [#7](https://github.com/ploeffler/ghostwriter-plugins/issues/7)), [`guide`](plugins/guide/) (guide books as units, [#1](https://github.com/ploeffler/ghostwriter-plugins/issues/1)), [`sammelband`](plugins/sammelband/) (collections from chapters of several books, [#1579](https://github.com/ploeffler/GhostWriter/issues/1579)), [`publish`](plugins/publish/) (deliver the library to targets, starting with the website/PWA, [#1329](https://github.com/ploeffler/GhostWriter/issues/1329)), [`bildnachweis`](plugins/bildnachweis/) (image credits and list of figures, [#29](https://github.com/ploeffler/ghostwriter-plugins/issues/29)), [`index`](plugins/index/) (directories at the end of the book with links to the text, [#30](https://github.com/ploeffler/ghostwriter-plugins/issues/30)), [`autor-werk`](plugins/autor-werk/) (about the author, other books, review request and link in the back matter, [#28](https://github.com/ploeffler/ghostwriter-plugins/issues/28)), [`hoerbuch`](plugins/hoerbuch/) (have chapters read aloud: read text, narration, WAV/MP3, metadata, [#1007](https://github.com/ploeffler/GhostWriter/issues/1007)), [`verlag`](plugins/verlag/) (expose, synopsis, reading sample, cover letter and bio for publishers and agents, [#651](https://github.com/ploeffler/GhostWriter/issues/651)), `hello` (example).

## Merging and releasing

`validate` checks pull requests. When a pull request is green, its author sets the label `merge-bereit`; the merge watcher (`.github/workflows/merge-watch.yml`) then takes it as a merge commit. It applies the same rules as in the main repository: no draft, against `main`, `validate` green on the current head, no open change request, head commit resting for five minutes; at most one merge per run. The logic lives once in the main repository (`scripts/merge_watch.py`, [#1593](https://github.com/ploeffler/GhostWriter/issues/1593)); this repository calls it, because a run in the main repository cannot write here with its token.

The standing approval is bound to the version: it applies while the program version of the main repository does not exceed the limit in the repository variable `AUTO_MERGE_BIS` (Settings → Secrets and variables → Actions → Variables). Without the variable, the fallback in the program applies; the run names limit and source. GW-CODEBOSS sets it before every start.

Release order (only after Peter's approval):

1. The pull requests are green and carry `merge-bereit`; the watcher merges, by hand in case of a conflict.
2. `main` is green: the watcher starts `validate` after the merge itself; otherwise Actions → "validate" → "Run workflow".
3. Set the tag (next section): first with `dry_run`, then without.
4. Only then does the tag reach the books through the daily update run.

Nobody merges, tags or releases without explicit approval; the watcher only carries out the standing approval.

## Releasing a version (set the tag)

The update run in a book reads a plugin's version from its tag `<name>-v<version>` (e.g. `film-v0.1.0`). After merging a new version, set the tag: Actions → "Plugin-Tag setzen" → enter the plugin name, first with `dry_run` (shows tag and commit), then without (the version comes from `plugins/<name>/plugin.yml`; an existing tag is never moved).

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
