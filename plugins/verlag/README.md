# Plugin verlag

Paket für Verlag und Agentur aus dem freigegebenen Buchstand: Exposé, Synopsis, Leseprobe, Anschreiben je Empfänger,
Autorenvita und eine optionale Liste der Angeschriebenen. Der Assistent entwirft, der Autor gibt frei; es wird nichts
verschickt und nichts erfunden. Herkunft: [GhostWriter#651](https://github.com/ploeffler/GhostWriter/issues/651).

Einschalten im Buch: `plugins: {verlag: {…}}` in `ghostwriter.yml`. Ablauf, Einstellungen und Befehle: [ANLEITUNG.md](ANLEITUNG.md).

Ausgabe: Markdown-Entwürfe (Docs, DOCX, PDF über die Dokument-Werkzeuge des Chats); die Leseprobe als Auftrag für den
Auszug des Kerns im Buchsatz. Plattformprüfung für KDP, Tolino Media, BoD und epubli: [pruefungen/README.md](pruefungen/README.md). Version 0.2.0; Kernversion ab 1.9.29.

Prüfen: `python scripts/run_tests.py --plugin verlag`.
