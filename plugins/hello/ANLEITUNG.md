## Wofür

Das Plugin zeigt, wie ein GhostWriter-Plugin aufgebaut ist. Es hat keine Wirkung auf das Manuskript.

## Ablauf bei „Hallo“

1. Die Begrüßung aus `ghostwriter.yml` → `plugins.hello.greeting` lesen; fehlt sie, „Servus“ verwenden.
2. Dem Benutzer antworten: Begrüßung, Name des Buchs (`project.title`) und die Version dieses Plugins.
3. Auf Wunsch die Begrüßung in `plugins/hello/gruss.yml` festhalten (`greeting`, `date`). Das ist eine Datei des Buchs, kein Manuskripttext; vor dem Speichern kurz bestätigen lassen.

Nichts am Manuskript ändern, keine Freigaben setzen.
