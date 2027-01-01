# GitHub Private Link · v0.3.0

Private Home-Assistant-Integrationen direkt aus veröffentlichten GitHub-Releases installieren. HACS kann die Brücke als benutzerdefiniertes Repository verteilen, wenn du die Repository-URL als Typ Integration hinzufügst. Die privaten Versionen wählst du in Home Assistant aus.

## Update von 0.1 oder 0.2

Bridge über HACS aktualisieren oder nur den Ordner `custom_components/github_private_link` ersetzen. Home Assistant neu starten. Vorhandene Verknüpfungen bleiben erhalten. Bei jedem bisherigen Eintrag **Konfigurieren** öffnen und das Entfernen des Tokens bestätigen. Alte Tokens bei GitHub widerrufen, auch wegen möglicher Kopien in früheren Backups. Für weitere Repositories die Integration erneut hinzufügen.


## Einrichtung

1. Vollständiges Backup erstellen. Den Ordner `custom_components/github_private_link` aus dem Projekt nach `/config/custom_components/github_private_link` kopieren. Home Assistant neu starten.
2. Auf GitHub einen Fine-grained Personal Access Token mit Ablaufdatum für genau ein Repository und **Contents → Read-only** erstellen. Keine Schreibrechte vergeben.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → GitHub Private Link** die Grund-URL `https://github.com` und den Token eingeben. Optional mit `https://github.com/owner` auf ein Konto beschränken. Privates Repository und Integration aus dem Standardbranch auswählen. Pro Domain einen Eintrag anlegen.
4. Über **Konfigurieren** den Token erneut eingeben und eine der bis zu 100 veröffentlichten Versionen inklusive Pre-Releases wählen. Absenden startet direkt die Installation ohne Backup-Pflichtfeld. Der Dialog zeigt Download und Installation an. Bei Erfolg erscheint eine bleibende Neustartbenachrichtigung. Danach Home Assistant neu starten und bei Erstinstallation die Zielintegration hinzufügen. Erneut konfigurieren für Updates oder ältere Versionen.

## Grenzen und Sicherheit

- GitHub.com, Quellarchiv des Release-Tags mit `custom_components/<domain>/manifest.json` und `__init__.py`. Keine separaten Release-Assets, Drafts, Add-ons oder Frontend-Karten. Maximal 64 MiB Download und 64 MiB entpackte Zieldateien. Einfache Tags wie v1.2.0-beta.1 verwenden.
- Nur vertrauenswürdige Repositories und geschützte Tags verwenden. Der Code läuft mit den Rechten von Home Assistant. Keine Signaturprüfung. Neue Einträge speichern keinen Token. Während des Dialogs liegt er im Arbeitsspeicher. HTTPS für Home Assistant verwenden, Backups verschlüsseln und Debug-Mitschnitte vermeiden. Der Token geht nur an api.github.com.
- Der gesamte Zielordner wird ersetzt. Keine parallele Verwaltung derselben Domain durch HACS. Die vorherige Kopie liegt unter `/config/.github_private_link/<domain>`. Für manuelle Wiederherstellung HA stoppen, Zielordner beiseite verschieben und Kopie zurückverschieben. Bei Datenmigrationen vollständiges Backup wiederherstellen.
- Keine automatische Suche im Hintergrund. Die Liste wird beim Öffnen geladen. Die zuletzt installierte Auswahl ist kein Nachweis der laufenden Version.

[HACS-Anmeldung](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/__init__.py#L95) · [HACS-Downloads](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/repositories/base.py#L1248)
