#!/usr/bin/env python3
"""Plugin queue, Stufe 1 (Q589, #835): Auftrags-Queue eines Buchs auf GitHub-Issues.

Das Plugin baut keine zweite Warteschlange. Es ist eine Bedienoberfläche auf dem vorhandenen
`scripts/jobs.py`: Ein Auftrags-Issue wird über `jobs.py enqueue --type agent` zur
`jobs/request-NNN.yml`, die Queue-Tabelle wird aus den Aufträgen erzeugt, und die Übergabe wird
als Kommentar am Auftrags-Issue festgehalten. Ausgeführt wird der Auftrag von der Sitzung, nicht
von einem Agenten auf GitHub (Stufe 1; Stufe 2/3 ist nicht freigegeben).

Aufrufe (`<buch>` = Buchordner, Vorgabe `.`):
  queue_tools.py einrichten <buch> [--force] [--apply] [--repo OWNER/REPO]
      Issue-Vorlage nach .github/ISSUE_TEMPLATE/gw-auftrag.yml schreiben; mit --apply die Labels anlegen
  queue_tools.py labels <buch> [--apply] [--repo OWNER/REPO]
      Labels aus labels.yml anzeigen bzw. anlegen/aktualisieren
  queue_tools.py einreihen <buch> (--issue DATEI | --issue-number N) [--repo OWNER/REPO] [--force]
      Issue-Felder lesen und als Agent-Auftrag über jobs.py enqueue einreihen
  queue_tools.py tabelle <buch> [--json] [--language de|en] [--issue N] [--apply] [--repo OWNER/REPO]
      erzeugte Queue-Tabelle anzeigen bzw. als Body des gw-queue-Issues schreiben
  queue_tools.py uebergabe <buch> <auftrag> [--branch B] [--pr URL] [--einheit E] [--pruefung TEXT]
      [--minuten N] [--kosten USD] [--offen TEXT] [--naechster TEXT] [--language de|en]
      [--issue N] [--apply] [--repo OWNER/REPO]
      Übergabe-Kommentar anzeigen bzw. am Auftrags-Issue veröffentlichen

Netz: Nur `--apply` und `--issue-number` rufen `gh` auf. Das braucht die Freigabe
`ghostwriter.yml` → `plugins.queue.network: true`. Der Kern bleibt zuständig für Warteschlange,
Budget, Startbedingungen und das Abschließen (`jobs.py complete`).
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
REPO = PLUGIN.parents[1]
LABELS = PLUGIN / 'labels.yml'
ISSUE_TEMPLATE = PLUGIN / 'templates' / 'gw-auftrag.yml'
TEMPLATE_TARGET = Path('.github') / 'ISSUE_TEMPLATE' / 'gw-auftrag.yml'
REQUEST_RE = re.compile(r'request-(\d+)\.yml$')
KINDS = {'review': 'review', 'prüflauf': 'review', 'prueflauf': 'review',
         'analysis': 'analysis', 'analyse': 'analysis',
         'draft': 'draft', 'entwurf': 'draft'}
HEADERS = (('buch', 'book'), ('einheit', 'entity'), ('entity', 'entity'), ('art', 'kind'),
           ('aufgabe', 'task'), ('akzeptanz', 'criteria'), ('startbedingung', 'start'), ('parallel', 'parallel'))
STATE_TEXT = {
    'de': {'open': 'wartet', 'handover': 'Übergabe offen', 'waiting_budget': 'wartet auf Budget',
           'failed': 'fehlgeschlagen'},
    'en': {'open': 'waiting', 'handover': 'handover open', 'waiting_budget': 'waiting for budget',
           'failed': 'failed'},
}
TEXT = {
    'de': {'table': ['Nr', 'Auftrag', 'Hängt ab von', 'Parallel', 'Stand', 'Übergabe'],
           'empty': 'Keine Aufträge.', 'yes': 'ja', 'no': 'nein',
           'footer': 'Stand: {day} · {n} Aufträge · erzeugt mit `queue_tools.py tabelle`; nicht von Hand ändern.',
           'footer_one': 'Stand: {day} · 1 Auftrag · erzeugt mit `queue_tools.py tabelle`; nicht von Hand ändern.',
           'handover': ['Auftrag', 'Branch', 'PR', 'Geprüfte Einheit', 'Prüfungen', 'Verbrauch', 'Offen',
                        'Nächster Schritt'],
           'missing': 'nicht verfügbar', 'none': 'keine', 'minutes': '{n} Minuten', 'cost': '{n} USD KI-Kosten',
           'no_network': 'Netzfreigabe fehlt: ghostwriter.yml → plugins.queue.network: true',
           'label_head': ['Label', 'Farbe', 'Bedeutung'], 'labels_hint': 'Anlegen mit --apply.', 'comment': 'Kommentar'},
    'en': {'table': ['No.', 'Job', 'Depends on', 'Parallel', 'State', 'Handover'],
           'empty': 'No jobs.', 'yes': 'yes', 'no': 'no',
           'footer': 'As of {day} · {n} jobs · generated with `queue_tools.py tabelle`; do not edit by hand.',
           'footer_one': 'As of {day} · 1 job · generated with `queue_tools.py tabelle`; do not edit by hand.',
           'handover': ['Job', 'Branch', 'PR', 'Unit checked', 'Checks', 'Usage', 'Open', 'Next step'],
           'missing': 'not available', 'none': 'none', 'minutes': '{n} minutes', 'cost': '{n} USD AI cost',
           'no_network': 'Network permission missing: ghostwriter.yml → plugins.queue.network: true',
           'label_head': ['Label', 'Colour', 'Meaning'], 'labels_hint': 'Create with --apply.', 'comment': 'comment'},
}


def lang(value):
    return 'en' if str(value or '').lower().startswith('en') else 'de'


def read_yaml(path):
    path = Path(path)
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding='utf-8')) or {}


def settings(book):
    config = read_yaml(Path(book) / 'ghostwriter.yml')
    own = (config.get('plugins') or {}).get('queue') if isinstance(config.get('plugins'), dict) else None
    return own if isinstance(own, dict) else {}


def require_network(book):
    if not settings(book).get('network'):
        raise SystemExit(TEXT['de']['no_network'])


def core_scripts(book=None):
    candidates = []
    if book:
        candidates.append(Path(book) / 'scripts')
    if os.environ.get('GHOSTWRITER_CORE'):
        candidates.append(Path(os.environ['GHOSTWRITER_CORE']) / 'scripts')
    candidates += [REPO.parent / 'GhostWriter' / 'scripts', REPO.parent / 'ghostwriter' / 'scripts']
    return [c for c in candidates if (c / 'jobs.py').is_file()]


def load_jobs(book='.'):
    """Kernmodul jobs.py des Buchs laden; das Plugin führt keine eigene Warteschlange."""
    for folder in core_scripts(book):
        path = folder / 'jobs.py'
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
        for name, module in list(sys.modules.items()):
            if getattr(module, '__file__', None) and Path(module.__file__).resolve() == path.resolve():
                return module
        spec = importlib.util.spec_from_file_location('_queue_core_jobs', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    raise SystemExit('Kernskript fehlt: scripts/jobs.py (Buchordner, GHOSTWRITER_CORE oder Nachbarordner GhostWriter)')


# ---------- Labels ----------

def label_definitions(path=LABELS):
    data = read_yaml(path)
    rows = []
    for item in data.get('labels') or []:
        if not isinstance(item, dict) or not item.get('name'):
            continue
        color = str(item.get('color') or '').lstrip('#')
        if not re.fullmatch(r'[0-9a-fA-F]{6}', color):
            raise ValueError(f'labels.yml: ungültige Farbe bei {item["name"]}: {item.get("color")!r}')
        rows.append({'name': str(item['name']), 'color': color, 'description': str(item.get('description') or '')})
    return rows


def render_labels(language='de'):
    t = TEXT[lang(language)]
    lines = ['| ' + ' | '.join(t['label_head']) + ' |', '|---|---|---|']
    lines += [f'| `{r["name"]}` | `{r["color"]}` | {r["description"]} |' for r in label_definitions()]
    lines += ['', t['labels_hint']]
    return '\n'.join(lines)


def default_repo(book='.'):
    if os.environ.get('GITHUB_REPOSITORY'):
        return os.environ['GITHUB_REPOSITORY']
    try:
        url = subprocess.run(['git', '-C', str(book), 'remote', 'get-url', 'origin'],
                             capture_output=True, text=True, check=False).stdout.strip()
    except OSError:
        return ''
    m = re.search(r'github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$', url)
    return m.group(1) if m else ''


def gh(args, input_text=None, runner=None):
    runner = runner or (lambda a, text=None: subprocess.run(['gh', *a], input=text, capture_output=True, text=True))
    result = runner(args, input_text)
    if isinstance(result, str):
        return result
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip() or f'gh {" ".join(args)} fehlgeschlagen')
    return result.stdout


def apply_labels(book, repo=None, runner=None):
    repo = repo or default_repo(book)
    if not repo:
        raise SystemExit('--repo OWNER/REPO angeben oder origin als GitHub-Remote haben')
    done = []
    for row in label_definitions():
        gh(['label', 'create', row['name'], '--color', row['color'], '--description', row['description'],
            '--force', '--repo', repo], runner=runner)
        done.append(row['name'])
    return done


# ---------- Issue-Vorlage einrichten ----------

def install(book, force=False, apply=False, repo=None, runner=None):
    target = Path(book) / TEMPLATE_TARGET
    source = ISSUE_TEMPLATE.read_text(encoding='utf-8')
    changed = True
    if target.exists():
        if target.read_text(encoding='utf-8') == source:
            changed = False
        elif not force:
            raise FileExistsError(f'{target} ist vorhanden und anders; mit --force überschreiben')
    if changed:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding='utf-8')
    labels = []
    if apply:
        require_network(book)
        labels = apply_labels(book, repo, runner)
    return {'template': target, 'changed': changed, 'labels': labels}


# ---------- Issue lesen ----------

def header_key(header):
    low = re.sub(r'\s+', ' ', str(header or '').strip().lower())
    for prefix, key in HEADERS:
        if low.startswith(prefix):
            return key
    return ''


def parse_issue(text):
    """Felder aus dem Issue-Body der Vorlage gw-auftrag.yml; Kommentare und freier Text bleiben außen vor."""
    sections, current, buffer = {}, None, []
    for line in str(text or '').splitlines():
        m = re.match(r'^###\s+(.+?)\s*$', line)
        if m:
            if current:
                sections[current] = '\n'.join(buffer).strip()
            current, buffer = header_key(m.group(1)), []
        elif current:
            buffer.append(line)
    if current:
        sections[current] = '\n'.join(buffer).strip()
    fields = {}
    for key, value in sections.items():
        value = value.strip()
        fields[key] = '' if value in ('_No response_', 'No response') else value
    return fields


def parse_criteria(value):
    out = []
    for part in re.split(r'[\n;]', str(value or '')):
        part = re.sub(r'^\s*(?:[-*]|\d+\.)\s*', '', part).strip()
        if part and part not in ('_No response_', 'No response'):
            out.append(part)
    return out


def start_conditions(value):
    """Startbedingungen des Issues in die Felder von jobs.py enqueue übersetzen (#65)."""
    out = {}
    for token in re.split(r'[,;\n]', str(value or '')):
        token = token.strip()
        if not token or token.lower() in ('sofort', 'keine', 'kein', 'none', '-', '_no response_'):
            continue
        low = token.lower()
        if low == 'budget_free':
            out['when'] = 'budget_free'
        elif re.fullmatch(r'\d{4}-\d{2}-\d{2}', token):
            out['not_before'] = token
        elif low.startswith('chapter_approved'):
            out['after_event'] = token if ':' in token else 'chapter_approved'
        elif low in ('edition_created', 'material_added'):
            out['after_event'] = low
        elif low.startswith('nach '):
            out['after'] = token[5:].strip()
        else:
            raise ValueError('Startbedingung unbekannt: ' + token +
                             ' (erlaubt: sofort, budget_free, JJJJ-MM-TT, chapter_approved[:ch-xx], '
                             'edition_created, material_added, nach request-NNN.yml)')
    return out


def issue_labels(issue):
    out = set()
    for item in issue.get('labels') or []:
        out.add(str(item.get('name') if isinstance(item, dict) else item))
    return out


def job_scope(job):
    return str(((job.get('data') or {}).get('agent') or {}).get('scope') or '')


def blocking_job(base, scope, jobsmod):
    """Neuester offener Agent-Auftrag derselben Einheit oder buchweit; Grundlage für Parallel = nein."""
    rows = [j for j in jobsmod.jobs(Path(base)) if j.get('type') == 'agent' and j['state'] != 'failed']
    same = [j for j in rows if job_scope(j) == scope or not job_scope(j) or not scope]
    same.sort(key=lambda j: str((j.get('data') or {}).get('requested_at') or ''))
    return same[-1] if same else None


def enqueue_issue(book, issue, force=False):
    """Issue-Felder als Agent-Auftrag über jobs.py enqueue einreihen; idempotent je Issue-Nummer."""
    base = Path(book)
    number = issue.get('number')
    if 'gw:bereit' not in issue_labels(issue) and not force:
        raise ValueError('Label gw:bereit fehlt; einreihen nur nach Freigabe durch den Eigentümer (oder --force)')
    fields = parse_issue(issue.get('body') or '')
    kind = KINDS.get(str(fields.get('kind') or '').strip().lower())
    if not kind:
        raise ValueError('Feld „Art“ fehlt oder ist unbekannt (review, analysis, draft)')
    task = str(fields.get('task') or '').strip()
    if not task:
        raise ValueError('Feld „Aufgabe“ fehlt')
    book_field = str(fields.get('book') or '.').strip()
    if book_field not in ('', '.', base.resolve().name):
        raise ValueError(f'Feld „Buch“ nennt {book_field!r}; in einem Buch-Repository „.“ eintragen')
    scope = str(fields.get('entity') or '').strip()
    jobsmod = load_jobs(base)
    marker = f'github-issue#{number}' if number else 'github-issue'
    for job in jobsmod.jobs(base):
        if ((job.get('data') or {}).get('requested_by') == marker and job['state'] != 'failed'):
            return {'path': job['path'], 'created': False, 'requested_by': marker}
    start = start_conditions(fields.get('start'))
    parallel = str(fields.get('parallel') or 'nein').strip().lower()
    if parallel.startswith('nein'):
        if not start.get('after'):
            blocker = blocking_job(base, scope, jobsmod)
            if blocker is not None:
                start['after'] = blocker.get('rel') or str(blocker['path'].relative_to(base))
    elif not (parallel.startswith('ja') or parallel.startswith('bereich')):
        raise ValueError('Feld „Parallel“ unbekannt (nein, ja)')
    path = jobsmod.enqueue(base, 'agent', requested_by=marker,
                           fields={'kind': kind, 'task': task, 'criteria': parse_criteria(fields.get('criteria')),
                                   'scope': scope}, **start)
    data = jobsmod.read(path) or {}
    data['issue'] = {'number': number, 'url': str(issue.get('url') or '')}
    jobsmod.write(path, data)
    return {'path': path, 'created': True, 'requested_by': marker}


def issue_from_gh(number, repo=None, runner=None):
    args = ['issue', 'view', str(number), '--json', 'number,title,body,labels,url']
    if repo:
        args += ['--repo', repo]
    return json.loads(gh(args, runner=runner))


# ---------- Queue-Tabelle ----------

def _request_ref(base, request):
    request = str(request)
    path = Path(request)
    if path.is_absolute():
        try:
            return str(path.resolve().relative_to(Path(base).resolve()))
        except ValueError:
            return path.name
    return request


def a_id(value):
    m = REQUEST_RE.search(str(value or ''))
    return f'A{int(m.group(1))}' if m else ''


def cell(value):
    return str(value or '').replace('|', r'\|').replace('\n', ' ').strip()


def queue_rows(book):
    base = Path(book)
    jobsmod = load_jobs(base)
    rows = []
    for job in jobsmod.jobs(base):
        if job.get('type') != 'agent':
            continue
        data = job.get('data') or {}
        agent = data.get('agent') or {}
        num = REQUEST_RE.search(job['path'].name)
        issue = data.get('issue') if isinstance(data.get('issue'), dict) else {}
        uebergabe = data.get('uebergabe') if isinstance(data.get('uebergabe'), dict) else {}
        depends = a_id(data.get('after') or job.get('blocked_by'))
        rows.append({'id': f'A{int(num.group(1))}' if num else job['path'].stem,
                     'request': str(job['path'].relative_to(base)),
                     'kind': str(agent.get('kind') or ''), 'entity': str(agent.get('scope') or ''),
                     'task': str(agent.get('task') or ''), 'state': job['state'],
                     'depends': depends, 'parallel': 'nein' if depends else 'ja',
                     'issue': str(issue.get('url') or ''), 'uebergabe': str(uebergabe.get('url') or '')})
    rows.sort(key=lambda r: int(r['id'][1:]) if r['id'][1:].isdigit() else 0)
    return rows


def book_title(book):
    config = read_yaml(Path(book) / 'ghostwriter.yml')
    project = config.get('project') if isinstance(config.get('project'), dict) else {}
    title = project.get('title') or config.get('title') or config.get('book') or Path(book).resolve().name
    return re.sub(r'[<>]', '', str(title).replace('--', '–').replace('\n', ' '))


def render_table(book, language='de', today=None):
    lng = lang(language)
    t = TEXT[lng]
    rows = queue_rows(book)
    lines = [f'<!-- gw-queue:tabelle {book_title(book)} (erzeugt von plugins/queue; nicht von Hand ändern) -->', '',
             '| ' + ' | '.join(t['table']) + ' |', '|---|---|---|---|---|---|']
    for r in rows:
        nr = f'[{r["id"]}]({r["issue"]})' if r['issue'] else r['id']
        auftrag = ' · '.join(x for x in (r['kind'], r['entity'], r['task']) if x)
        depends = r['depends'] or '—'
        parallel = t['no'] if r['parallel'] == 'nein' else t['yes']
        stand = STATE_TEXT[lng].get(r['state'], r['state'])
        uebergabe = f'[{t["comment"]}]({r["uebergabe"]})' if r['uebergabe'] else '—'
        lines.append('| ' + ' | '.join(cell(x) for x in (nr, auftrag, depends, parallel, stand, uebergabe)) + ' |')
    if not rows:
        lines.append('| — | ' + t['empty'] + ' | | | | |')
    day = (today or date.today()).strftime('%d.%m.%Y')
    footer = t['footer_one'] if len(rows) == 1 else t['footer']
    lines += ['', footer.format(day=day, n=len(rows))]
    return '\n'.join(lines)


def write_table(book, issue, repo=None, language='de', runner=None):
    repo = repo or default_repo(book)
    if not repo:
        raise SystemExit('--repo OWNER/REPO angeben oder origin als GitHub-Remote haben')
    return gh(['issue', 'edit', str(issue), '--repo', repo, '--body-file', '-'],
              input_text=render_table(book, language) + '\n', runner=runner)


# ---------- Übergabe ----------

def format_usage(values, language='de'):
    t = TEXT[lang(language)]
    parts = []
    if str(values.get('minuten') or '').strip():
        parts.append(t['minutes'].format(n=str(values['minuten']).strip()))
    if str(values.get('kosten') or '').strip():
        parts.append(t['cost'].format(n=str(values['kosten']).strip()))
    return ' · '.join(parts) or t['missing']


def render_handover(book, request, values=None, language='de'):
    lng = lang(language)
    t = TEXT[lng]
    base = Path(book)
    jobsmod = load_jobs(base)
    job = jobsmod.find(base, _request_ref(base, request))
    agent = (job.get('data') or {}).get('agent') or {}
    num = REQUEST_RE.search(job['path'].name)
    ident = f'A{int(num.group(1))}' if num else job['path'].stem
    values = values or {}
    auftrag = ' · '.join(x for x in (str(agent.get('kind') or ''), str(agent.get('scope') or ''),
                                     str(agent.get('task') or '')) if x)
    fields = [auftrag or job['path'].stem,
              values.get('branch') or t['missing'],
              values.get('pr') or t['missing'],
              values.get('einheit') or str(agent.get('scope') or '') or t['missing'],
              values.get('pruefung') or t['missing'],
              format_usage(values, lng),
              values.get('offen') or t['none'],
              values.get('naechster') or t['missing']]
    lines = [f'<!-- gw-queue:uebergabe {ident} (erzeugt von plugins/queue) -->', '',
             f'### Übergabe {ident}' if lng == 'de' else f'### Handover {ident}', '']
    lines += [f'**{label}:** {value}' for label, value in zip(t['handover'], fields)]
    return '\n'.join(lines)


def post_handover(book, issue, request, body, repo=None, runner=None):
    repo = repo or default_repo(book)
    if not repo:
        raise SystemExit('--repo OWNER/REPO angeben oder origin als GitHub-Remote haben')
    out = gh(['issue', 'comment', str(issue), '--repo', repo, '--body-file', '-'], input_text=body, runner=runner)
    url = next((line.strip() for line in str(out or '').splitlines() if line.strip().startswith('http')), '')
    jobsmod = load_jobs(book)
    job = jobsmod.find(Path(book), _request_ref(Path(book), request))
    data = job.get('data') or {}
    data['uebergabe'] = {'url': url, 'at': jobsmod.now_utc().isoformat()}
    jobsmod.write(job['path'], data)
    return url


# ---------- Kommandozeile ----------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('einrichten', help='Issue-Vorlage schreiben, optional Labels anlegen')
    p.add_argument('book', nargs='?', default='.')
    p.add_argument('--force', action='store_true')
    p.add_argument('--apply', action='store_true')
    p.add_argument('--repo')

    p = sub.add_parser('labels', help='Labels anzeigen oder anlegen')
    p.add_argument('book', nargs='?', default='.')
    p.add_argument('--apply', action='store_true')
    p.add_argument('--repo')
    p.add_argument('--language', default='de')

    p = sub.add_parser('einreihen', help='Issue als Agent-Auftrag einreihen')
    p.add_argument('book', nargs='?', default='.')
    p.add_argument('--issue', help='JSON aus `gh issue view --json number,title,body,labels,url` oder -')
    p.add_argument('--issue-number', type=int)
    p.add_argument('--repo')
    p.add_argument('--force', action='store_true')

    p = sub.add_parser('tabelle', help='Queue-Tabelle erzeugen')
    p.add_argument('book', nargs='?', default='.')
    p.add_argument('--json', action='store_true')
    p.add_argument('--language', default='de')
    p.add_argument('--issue', type=int)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--repo')

    p = sub.add_parser('uebergabe', help='Übergabe-Kommentar erzeugen')
    p.add_argument('book', nargs='?', default='.')
    p.add_argument('auftrag')
    for name in ('branch', 'pr', 'einheit', 'pruefung', 'minuten', 'kosten', 'offen', 'naechster'):
        p.add_argument('--' + name)
    p.add_argument('--language', default='de')
    p.add_argument('--issue', type=int)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--repo')

    a = ap.parse_args(argv)
    try:
        if a.cmd == 'einrichten':
            result = install(a.book, a.force, a.apply, a.repo)
            print(('geschrieben: ' if result['changed'] else 'unverändert: ') + str(result['template']))
            for name in result['labels']:
                print('Label angelegt: ' + name)
            return 0
        if a.cmd == 'labels':
            if not a.apply:
                print(render_labels(a.language))
                return 0
            require_network(a.book)
            for name in apply_labels(a.book, a.repo):
                print('Label angelegt: ' + name)
            return 0
        if a.cmd == 'einreihen':
            if not a.issue and not a.issue_number:
                raise SystemExit('--issue DATEI oder --issue-number N angeben')
            if a.issue:
                raw = sys.stdin.read() if a.issue == '-' else Path(a.issue).read_text(encoding='utf-8')
                issue = json.loads(raw)
            else:
                require_network(a.book)
                issue = issue_from_gh(a.issue_number, a.repo)
            result = enqueue_issue(a.book, issue, a.force)
            print(('eingereiht: ' if result['created'] else 'bereits eingereiht: ') + str(result['path']))
            return 0
        if a.cmd == 'tabelle':
            if not a.apply:
                if a.json:
                    print(json.dumps(queue_rows(a.book), ensure_ascii=False, indent=1))
                else:
                    print(render_table(a.book, a.language))
                return 0
            require_network(a.book)
            issue = a.issue or settings(a.book).get('queue_issue')
            if not issue:
                raise SystemExit('--issue N angeben oder plugins.queue.queue_issue setzen')
            print(write_table(a.book, issue, a.repo, a.language))
            return 0
        if a.cmd == 'uebergabe':
            values = {name: getattr(a, name) for name in
                      ('branch', 'pr', 'einheit', 'pruefung', 'minuten', 'kosten', 'offen', 'naechster')}
            body = render_handover(a.book, a.auftrag, values, a.language)
            if not a.apply:
                print(body)
                return 0
            require_network(a.book)
            if not a.issue:
                raise SystemExit('--issue N angeben (Auftrags-Issue)')
            print(post_handover(a.book, a.issue, a.auftrag, body, a.repo))
            return 0
    except (ValueError, FileExistsError, RuntimeError) as error:
        print(f'Fehler: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
