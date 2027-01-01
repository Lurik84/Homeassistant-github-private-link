# GitHub Private Link · v1.0.0

Private Home-Assistant-Integrationen direkt aus veröffentlichten GitHub-Releases installieren. HACS kann die Brücke als benutzerdefiniertes Repository verteilen, wenn du die Repository-URL als Typ Integration hinzufügst. Die privaten Versionen wählst du in Home Assistant aus.
[In HACS öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=Lurik84&repository=Homeassistant-github-private-link&category=integration) · Nach dem Download Home Assistant neu starten.

## Update von 0.1 bis 0.3

Bridge über HACS aktualisieren oder nur den Ordner `custom_components/github_private_link` ersetzen. Home Assistant neu starten. Vorhandene Verknüpfungen bleiben erhalten. Beim Start verschlüsselt die Bridge noch vorhandene Klartext-Tokens automatisch. Bei Einträgen ohne Token (0.3) einmal über **Konfigurieren** anmelden. Für weitere Repositories die Integration erneut hinzufügen.


## Einrichtung

1. Vollständiges Backup erstellen. Den Ordner `custom_components/github_private_link` aus dem Projekt nach `/config/custom_components/github_private_link` kopieren. Home Assistant neu starten.
2. Auf GitHub einen Fine-grained Personal Access Token mit Ablaufdatum für genau ein Repository und **Contents → Read-only** erstellen. Keine Schreibrechte vergeben.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → GitHub Private Link** die Grund-URL `https://github.com` und den Token eingeben. Optional mit `https://github.com/owner` auf ein Konto beschränken. Privates Repository und Integration aus dem Standardbranch auswählen. Pro Domain einen Eintrag anlegen.
4. Über **Konfigurieren** direkt eine der bis zu 100 veröffentlichten Versionen inklusive Pre-Releases wählen. Absenden startet direkt die Installation ohne Backup-Pflichtfeld. Der Dialog zeigt Download und Installation an. Bei Erfolg erscheint eine bleibende Neustartbenachrichtigung. Danach Home Assistant neu starten und bei Erstinstallation die Zielintegration hinzufügen. Erneut konfigurieren für Updates oder ältere Versionen.

## Grenzen und Sicherheit

- GitHub.com, Quellarchiv des Release-Tags mit `custom_components/<domain>/manifest.json` und `__init__.py`. Keine separaten Release-Assets, Drafts, Add-ons oder Frontend-Karten. Maximal 64 MiB Download und 64 MiB entpackte Zieldateien. Einfache Tags wie v1.2.0-beta.1 verwenden.
- Nur vertrauenswürdige Repositories und geschützte Tags verwenden. Der Code läuft mit den Rechten von Home Assistant. Keine Signaturprüfung. Die Bridge entschlüsselt den Token für den Zugriff im Arbeitsspeicher. HTTPS für Home Assistant verwenden, Backups verschlüsseln und Debug-Mitschnitte vermeiden. Der Token geht nur an api.github.com.
- Der gesamte Zielordner wird ersetzt. Keine parallele Verwaltung derselben Domain durch HACS. Die vorherige Kopie liegt unter `/config/.github_private_link/<domain>`. Für manuelle Wiederherstellung HA stoppen, Zielordner beiseite verschieben und Kopie zurückverschieben. Bei Datenmigrationen vollständiges Backup wiederherstellen.
- Keine automatische Suche im Hintergrund. Die Liste wird beim Öffnen geladen. Die zuletzt installierte Auswahl ist kein Nachweis der laufenden Version.

[HACS-Anmeldung](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/__init__.py#L95) · [HACS-Downloads](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/repositories/base.py#L1248)

## Verschlüsselte Zugangsdaten

Pro Eintrag wird der GitHub-Token mit Fernet (cryptography) verschlüsselt. Repository und Domain bleiben lesbar. Der zufällige Schlüssel liegt getrennt vom Konfigurationseintrag in `.storage/github_private_link.key` mit Dateimodus 0600. Home Assistant braucht Schreibrechte und ein Dateisystem mit Hardlinks. Die Schlüsseldatei niemals veröffentlichen.

Eine Kopie der Eintragsdatei allein reicht zum Entschlüsseln nicht aus. Vollzugriff auf Home Assistant, Code im selben Prozess oder ein komplettes unverschlüsseltes Backup können Zugriff auf Schlüssel und Token ermöglichen. Backups verschlüsseln, nur vertrauenswürdige Integrationen installieren und frühere Klartext-Tokens bei möglicher Offenlegung auf GitHub widerrufen.

Nach Verlust des Schlüssels unter **Konfigurieren** je Eintrag einmal neu anmelden. Bei zu offenen Dateirechten die Rechte auf 0600 korrigieren. Bei GitHub-Zugriffsfehlern zuerst Ablaufdatum, Freigaben und API-Limits prüfen. Erst ein erfolgreicher Abruf der Release-Liste ersetzt die gespeicherten Zugangsdaten.
