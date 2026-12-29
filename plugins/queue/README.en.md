# Job queue

English · [Deutsch](README.md)

Queue book jobs as GitHub issues, show them as a generated table and record handovers. The plugin is a front end for the existing background queue (`scripts/jobs.py`), not a second queue.

**Stage 1** (ploeffler/GhostWriter#835, Q589). A job is queued as `request-NNN.yml` and picked up by the session. **No agent runs on GitHub**; stages 2 and 3 are not approved. Without the plugin enabled nothing changes.

## What it does

- **Labels** for the queue: `gw-queue`, `gw-auftrag`, `gw:bereit`, `gw:in-arbeit`, `gw:uebergabe`, `gw:wartet-budget`.
- **Issue form** `gw-auftrag.yml` with book, unit, type (review, analysis, draft), task, acceptance criteria, start condition and parallel.
- **Bridge issue → job file** via `jobs.py enqueue --type agent`; idempotent per issue number and reusing the core's start conditions.
- **Generated queue table** from the book's jobs, used as the body of the `gw-queue` issue.
- **Handover comment** per job with branch, PR, checks, usage, open points and next step.

## Enable and set up

```yaml
# ghostwriter.yml
plugins:
  queue:
    network: true
    queue_issue: 42
```

```
python plugins/queue/scripts/queue_tools.py einrichten . --apply
```

Create one open issue with `gw-queue`, enter its number as `queue_issue` and create jobs through the form. Only the owner or an authorised approver sets `gw:bereit`.

## Commands

```
queue_tools.py einrichten <book> [--force] [--apply]
queue_tools.py labels <book> [--apply]
queue_tools.py einreihen <book> --issue <file> | --issue-number <no>
queue_tools.py tabelle <book> [--json] [--apply]
queue_tools.py uebergabe <book> <job> [--branch …] [--pr …] [--pruefung …] [--issue <no> --apply]
```

Field mapping, rules and details: [ANLEITUNG.md](ANLEITUNG.md) (German).

## Limits

No agent on GitHub, no merge, no approval and no review vote from this plugin. Budget, cost, start conditions and completion stay with the core. Network calls (`--apply`, `--issue-number`) require `plugins.queue.network: true`. No manuscript text in issues.
