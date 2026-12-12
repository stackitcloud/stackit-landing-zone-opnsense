# STACKIT Landing Zone OPNsense

[English](README.md) | [Deutsch](README.de.md)

Dieses Repository prüft extern erzeugte OPNsense-Images für den Landing Zone
Accelerator. Der erste Kandidat entspricht dem Image aus Accelerator-Commit
`7f2b44ba`. Der Build bleibt extern. Die Endung der Release-ID kennzeichnet
die Übernahme. Bisher wurde hier kein Release freigegeben.

## Kandidaten prüfen

Ab Node.js 22 im Repository ausführen. Für die Ausgabe ein eigenes leeres
Verzeichnis verwenden. Cloud-Zugangsdaten sind dafür nicht erforderlich.

```sh
node test/image.test.mjs
work=$(mktemp -d)
node cli.mjs inspect candidates/26.7.11-1.json "$work"
```

Für eine bereits heruntergeladene Datei den lokalen QCOW2-Pfad anhängen.
Der Befehl prüft Größe, SHA-256 und ausgewählte QCOW2-v3-Headerfelder, bevor
er `firewall-image.qcow2` bereitstellt. Das Arbeitsverzeichnis anschließend
entfernen. Die Image-Pipeline wiederholt die Prüfung bei Kandidatenänderungen
auf main oder manuell für ein Release. Boot und Betriebsverhalten bleiben offen.

## Freigabe

Vertrag 1 erwartet amd64, BIOS und eine eigenständige virtuelle Festplatte mit
16 GiB. Der Kandidat nennt die zu testenden Accelerator- und Provider-Versionen.
Vor der Übernahme die erwartete Prüfsumme unabhängig bestätigen. Eine Release-ID
darf nie für andere Image-Inhalte wiederverwendet werden.

Das Katalogmodul erstellt aus dem bisherigen vertrauenswürdigen Katalog und
dem Testnachweis einen unsignierten Vorschlag. Es verlangt passende Image- und
Manifest-Prüfsummen sowie Berichtsdigests für Einzelbetrieb, HA, Konfiguration,
Failover, Wiederholung und Rückbau. Es prüft nur die Struktur. Vor der Freigabe
müssen die Berichte selbst geprüft werden. Live-Tests, verwaltete Signatur und
Veröffentlichung stehen aus.

Der Client prüft eine Ed25519-Signatur über den vollständigen Katalog mit allen
eingebetteten Manifesten. Den vertrauenswürdigen öffentlichen PEM-Schlüssel
separat bereitstellen. Nach der Qualifikation einmal auswählen und die Auswahl
mit dem freigegebenen Plan sichern. Für jeden Lauf ein leeres Verzeichnis nutzen.

```sh
node cli.mjs select catalogue.json catalogue.sig trusted.pem runtime.json selection.json
node cli.mjs prepare catalogue.json catalogue.sig trusted.pem runtime.json selection.json "$work"
```

Der Aufrufer schützt die Auswahl und liefert die vertrauenswürdige Datei
`runtime.json` aus seinem eigenen Build. Beide Befehle prüfen die exakte
Übereinstimmung von `accelerator`, `stackitProvider`, `opnsenseProvider`
und `contract`. Ein Stable-Wechsel
ändert das festgelegte Image nicht. Die gehosteten Runner verwenden diese Befehle
noch nicht. Ein neues Image aktualisiert bestehende Boot-Volumes nicht.

## Integration mit dem Accelerator

Die [Testpipeline](.github/workflows/consumer.yml) lädt für jeden Kandidaten
die genaue Accelerator-Revision und vergleicht die Versionen der STACKIT- und
OPNsense-Provider mit der Lockdatei. Bei 26.7.11-1 enthält der Runner
`76aa91ef`. Dessen Stand unter `src/` entspricht dem Release-Commit `7f2b44ba`.

Für einen lokalen Test einen sauberen temporären Checkout dieser Revision,
Python 3, Node.js 22 und OpenTofu 1.12.5 verwenden. Im vorliegenden Repository
den folgenden Befehl ausführen.

```sh
node consumer.mjs candidates/26.7.11-1.json /pfad/zum/accelerator
```

Optional den Pfad einer lokalen QCOW2-Datei anhängen. Der Test stellt das
geprüfte Image unter `src/` bereit, führt Firewall-Tests und OpenTofu-Pläne
für Einzelbetrieb und HA mit simulierten Providern aus und entfernt seine
Image-Datei wieder. Die Provider-Initialisierung erfolgt ohne Backend. Es sind
keine Kundenrechte erforderlich. Der Test belegt weder ein echtes Deployment
noch Failover oder Rückbau.

Live-Tests brauchen eine eigene Testidentität, getrennte States je Lauf und
Topologie, eindeutige Ressourcennamen und eine Bereinigung, die auch nach
Abbruch funktioniert. Der gemeinsame State der Deployment-Prüfung bleibt
ausgeschlossen.

## Dauerhafte Testprojekte

[infra/lab](infra/lab) verwaltet den Ordner `OPNSense` und zwei dauerhafte
Testprojekte für EU01. OpenTofu 1.12.6 und die eingecheckte Provider-Lockdatei
verwenden. Der Betreiber setzt `TF_VAR_organization_id` und
`TF_VAR_owner_email` in seiner Umgebung. Der Testbenutzer ist Owner. Nur
die Ersteinrichtung benötigt Zugriff auf Organisationsebene. Die CI prüft
Formatierung, Validierung und einen simulierten Plan ohne Cloud-Zugangsdaten.

Bei Änderungen den bestehenden verschlüsselten Lab-State mit seiner passenden
Verschlüsselungskonfiguration verwenden. Für ein bestehendes Lab niemals mit
leerem State starten. Den Plan vor dem Apply prüfen. Ordner und Projekte haben
einen Löschschutz. Der Output `project_ids` ordnet die Topologien den Projekten zu.

| Schlüssel | Projekt | Verwendung |
| --- | --- | --- |
| single | opnsense-test-single | Einzelne Firewall |
| ha | opnsense-test-ha | Primärsystem, Sekundärsystem und Failover-Tests |

Testdeployments in getrennten States verwalten und Läufe je Projekt
nacheinander ausführen. Die Bereinigung entfernt nur die eigenen Testressourcen.
Das dauerhafte Lab bleibt davon ausgenommen. Vor der Aktivierung echter
Cloud-Tests in der CI projektspezifische Identitäten und dauerhafte
State-Ablagen für die Testläufe bereitstellen. Organisationsschlüssel und
Lab-State niemals als Workflow-Artefakt hochladen.

## Live-Test auf dem Betreiberrechner

Verwende einen vertrauenswürdigen Linux-Rechner mit Python ab 3.11, requests,
Node, Bash, curl, Git und OpenTofu. Unter `.local/lab` liegen der verschlüsselte
`terraform.tfstate`, `state.key` und das initialisierte Verzeichnis `data/`.
Nur der Betreiber erhält Zugriff. Wer Schlüssel und State besitzt, kann den
State entschlüsseln. Setze `STACKIT_SERVICE_ACCOUNT_KEY_PATH` auf den Pfad zum
Betreiberschlüssel. Optional geben `TOFU` und `IMAGE_FILE` den Pfad zur Binary
und zum lokalen QCOW2 an. Verwende durchgehend denselben Rechner und Checkout.

Die [Befehle für beide Topologien](README.md#live-qualification-on-the-operator-host)
verwenden das lokale Git-Repository des Accelerators in `ACCELERATOR` und
zwei betreiberspezifische Programme mit absoluten Pfaden. Beide Programme
erben nur PATH und HOME und bleiben mit den Zugangsdaten außerhalb von GitHub.

- `PIN_HOOK` erhält Topologie, Pfad zur JSON-Datei mit Projekt, Servern und
  öffentlichen IPs in Knotenreihenfolge sowie ein leeres Zielverzeichnis.
  Nach dem Boot prüft das Programm jedes TLS-Zertifikat unabhängig über die
  authentifizierte Serverkonsole. Es speichert das bestätigte PEM unter dem
  SHA-256 von `https://<IPv4>` in kleinen Hexziffern mit Endung `.pem`.
  Bei Unsicherheit bricht es ab.
- `TOKEN_HOOK` erhält die HA-Projekt-UUID und gibt ausschließlich ein kurzlebiges
  Zugriffstoken zum Lesen, Stoppen und Starten des Primärservers auf stdout aus.

Der Test sperrt die Topologie und prüft Skripte, Image, Plan, Drift, wiederholte
Initialisierung, Netzwerkschnittstellen und Alias-Änderungen. HA prüft zusätzlich
die Wiederaufnahme nach der Backup-Konfiguration, die CARP-Rollen, die Übernahme
bei gestopptem Primärserver, die Rückkehr und die Synchronisierung. Eine
fehlerhafte erste Rollenwahl bleibt auch nach manueller Korrektur ein Fehler.

Bei Fehlern räumt der Test über seinen eigenen verschlüsselten State auf.
Nach einem Rechnerausfall zuerst Projekt und State prüfen. Mit unveränderten
Eingaben `python3 fixture.py ha destroy` oder `python3 fixture.py single destroy`
ausführen. Fehlt der State, den Bestand manuell abgleichen. Fehlerprotokolle
und Zertifikate vertraulich behandeln. Die CI prüft nur lokal und mit
simulierten Providern. Der Live-Test veröffentlicht keine Images.

### Manueller Live-Workflow

Der Live-Workflow läuft auf main. Vor der Aktivierung eine eigene Runner-Gruppe
auf diesen geprüften Workflow auf main beschränken und das Environment
`opnsense-lab` durch Branch-Regeln und verpflichtende Reviews schützen.
Den Betreiberrechner von PR-Jobs isolieren. Ohne diese Trennung lokal testen.
Keinen allgemeinen Entwicklerrechner registrieren und auf dem Runner keinen
Bootstrap-Zugang der Organisation einsetzen.

Beide Environments erfordern ein Review und erlauben nur main. Das Lab legt je
Projekt einen Service Account mit eigener IaaS-Rolle an. Nur der HA-Zugang
darf Server starten und stoppen. Die OpenTofu-Variable `github_federation`
enthält `repository` (Organisation/Repository) und `subject_prefix` (das
unveränderliche `sub_claim_prefix` der GitHub-OIDC-Konfiguration). Die Eingabe
bei Folgeplänen beibehalten. Ohne diese Eingabe entfernt OpenTofu beide
Vertrauensbeziehungen.

Je Projekt einen eigenen Linux-Rechner mit dem geprüften Commit unter
`/opt/opnsense-lab`, einem privaten dauerhaften Verzeichnis `.local` und den
oben beschriebenen Accelerator-Skripten einrichten.

| LAB_TOPOLOGY | Runner-Label | GitHub-Environment |
| --- | --- | --- |
| single | opnsense-lab-single | opnsense-lab |
| ha | opnsense-lab-ha | opnsense-lab-ha |

`LAB_PROJECT_ID` und `STACKIT_SERVICE_ACCOUNT_EMAIL` aus den zugehörigen
Outputs `project_ids` und `runner_emails` setzen. Bootstrap-State, Schlüssel
und `STACKIT_SERVICE_ACCOUNT_KEY_PATH` bleiben außerhalb des Runners.
`ACCELERATOR` und `PIN_HOOK` lokal setzen. In Actions erhält das Prüfprogramm
das kurzlebige STACKIT-Token über stdin bis EOF. Der HA-Stromtest nutzt
ebenfalls die Föderation. OpenTofu liest je Aufruf eine frische GitHub-Assertion
aus einer anonymen Datei im Arbeitsspeicher. Beide Rechner und die Beschränkung
auf diesen Workflow prüfen. Erst danach die Repository-Variable
`OPNSENSE_LAB_READY=true` setzen. **Live appliance qualification** mit einer
Kandidaten-ID und einer oder beiden Topologien starten. Beide Projekte laufen
unabhängig. Protokolle bleiben unter `.local/`. Nach Abbruch oder Zeitüberschreitung
das Inventar prüfen.

Meldet das Primärsystem nach der Konfiguration BACKUP, beobachtet das Lab
beide Knoten bis zu sechs Minuten, solange der zweite Knoten MASTER ist.
Eine verspätete Rollenwahl bleibt als fehlgeschlagene Erstprüfung sichtbar.
Beide Knoten benötigen aktives CARP ohne Herabsetzung und ohne Wartungsmodus.
Fehlt die virtuelle IP oder melden beide dieselbe Rolle, endet die Beobachtung
sofort. Siehe [Issue #1](https://github.com/stackitcloud/stackit-landing-zone-opnsense/issues/1).
