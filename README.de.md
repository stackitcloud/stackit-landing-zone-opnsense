# STACKIT Landing Zone OPNsense

[English](README.md) | [Deutsch](README.de.md)

Dieses Repository prüft extern erzeugte OPNsense-Images für den Landing Zone
Accelerator. Der erste Kandidat entspricht dem Image aus Accelerator-Commit
`7f2b44ba`. Der Build bleibt extern. Die Endung der Release-ID kennzeichnet
die Übernahme. Signierte Kataloge stehen unter [Releases](https://github.com/stackitcloud/stackit-landing-zone-opnsense/releases) bereit.

[Konzept für Image-Build, Prüfung und Bereitstellung](docs/opnsense-image-lifecycle-concept.de.md)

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

**Publish signed OPNsense catalogue** auf main mit Release-ID, den beiden
Live-Lauf-IDs und der Lauf-ID des Offline-Integrationstests starten. Bei gemeinsam
erfolgreichen Jobs dieselbe Live-ID zweimal angeben. Der Workflow vergleicht die
getesteten Dateien mit dem Release-Stand und prüft Kandidaten-Prüfsumme, TLS,
erneute Anmeldung, Drift, Alias-Änderungen, Failover, Wiederanlauf und leeres
Inventar. Ein reiner Rückbau qualifiziert kein Image. Scheitert ein anderer Job
im gewählten Lauf, muss dessen Bereinigung erfolgreich sein. Der Fehler bleibt
in der Freigabeübersicht sichtbar.

Eine zweite Person prüft die verlinkten Ergebnisse, fehlgeschlagene Versuche und
die Herkunft des externen Builds vor der Freigabe von `opnsense-release`.
Dieses Environment auf main beschränken und ein Review voraussetzen. Sein Secret
`CATALOGUE_ED25519` enthält den privaten Ed25519-Schlüssel. Den öffentlichen
Vertrauensschlüssel `release-key.pem` getrennt verteilen. Der Job berechnet den
Vorschlag erneut, prüft die freigegebene Prüfsumme und signiert Katalog, Manifest
und Nachweis. Unter `opnsense-<release>` veröffentlicht er nur Metadaten.
Frühere Releases aufbewahren. Beim Schlüsselwechsel die Signaturhistorie und
die Vertrauensschlüssel der Verbraucher gemeinsam migrieren.

Für ein Update des eigenständigen Accelerators den freigegebenen Katalog und
seine Signatur herunterladen. Im Accelerator-Repository den folgenden Befehl
mit lokal verfügbarem getesteten Commit ausführen. Die erzeugte Datei
`bin/opnsense/snapshot.json` prüfen und im Accelerator-Repository einchecken.
Private Schlüssel, Jobprotokolle und Lab-State bleiben außerhalb dieses Repositorys.

```sh
node bin/opnsense-image.mjs install /path/to/verified-release
```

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
ändert das festgelegte Image nicht. Neue Configurator-Runner verwenden die beim Build
festgelegte Version und laden das Image bei Bedarf. Ein neues Image aktualisiert bestehende Boot-Volumes nicht.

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
und Zertifikate vertraulich behandeln. Pull Requests prüfen lokal und mit
simulierten Providern. Der Live-Test veröffentlicht keine Images.

## Live-Test mit GitHub-hosted Runnern

**Live appliance qualification** auf main mit einer geprüften Version wie
`26.7.11-1` starten. Als Topologie `single`, `ha` oder `both` wählen.
`recover_run` leer lassen. Den Commit prüfen und die ausgewählten Environments
freigeben. Getrennte Ubuntu-Runner testen beide Topologien parallel. Pro Projekt
läuft jeweils ein Job. Unerwartete Bestände stoppen die Bereitstellung.

| Topologie | Geschütztes Environment | Temporäre Ressourcen |
| --- | --- | --- |
| single | opnsense-lab | 10 |
| ha | opnsense-lab-ha | 15 |

### Einrichtung

1. Beide Environments auf den Branch main beschränken und ein Review
   voraussetzen. Die Lab-Variable `github_federation` enthält `repository`
   (Organisation/Repository) und `subject_prefix` (das unveränderliche
   `sub_claim_prefix` der GitHub-OIDC-Konfiguration). Bei Folgeplänen
   beibehalten. Den verschlüsselten Lab-State des Betreibers verwenden.
2. Je Environment die Variablen `LAB_PROJECT_ID` und
   `STACKIT_SERVICE_ACCOUNT_EMAIL` aus den zugehörigen Outputs `project_ids`
   und `runner_emails` setzen. Jeweils 40 zufällige Bytes erzeugen und als
   80 kleine Hexziffern im Environment-Secret `FIXTURE_STATE_KEY` speichern.
   Den Schlüssel für die Wiederherstellung unverändert lassen.
3. Die Repository-Variable `OPNSENSE_LAB_READY=true` setzen. Die Projektrollen
   verwenden kurzlebige GitHub-OIDC-Zugänge für diesen manuell gestarteten
   Workflow auf main. Betreiberzugänge und dauerhafte VMs sind entbehrlich.

Der Runner begrenzt HTTPS auf seine öffentliche IPv4 /32 und prüft vor der
ersten administrativen API-Anfrage den TLS-Fingerabdruck über die authentifizierte
VM-Konsole. Scheitert die Konsolenprüfung, endet der Test. HA prüft zusätzlich
die Wiederaufnahme der Konfiguration, CARP-Rollen, Ausfall, Rückkehr und
Policy-Synchronisierung. Eine verspätete erste Rollenwahl bleibt als Fehler
sichtbar. Siehe [Issue #1](https://github.com/stackitcloud/stackit-landing-zone-opnsense/issues/1).

### Wiederherstellung

Der Rückbau läuft auch nach Testfehlern und prüft State und Projektinventar.
Nach dem Apply speichert der Workflow sieben Tage lang ein AES-GCM-verschlüsseltes
Artefakt mit verschlüsseltem Test-State, Eingaben und Kandidatenmanifest.
Schlüssel, Plan, Konsolendaten und Firewall-Zugang bleiben außerhalb des Artefakts.

Bei Runner-Verlust nach dem Upload zuerst das Ende des alten Laufs bestätigen.
Dieselbe Version und betroffene Topologie mit der ursprünglichen Workflow-Lauf-ID
in `recover_run` starten. Der Lauf stellt den State ausschließlich für den
Rückbau wieder her. Bei Ausfall vor dem Upload oder abgelaufenem Artefakt
das Projektinventar prüfen und die betroffenen Ressourcen manuell abgleichen.
Das dauerhafte Lab bleibt erhalten.

## Lizenz

Die Werkzeuge, der Infrastrukturcode und die Dokumentation dieses Repositorys
stehen unter der [Apache-Lizenz 2.0](LICENSE). Für externe OPNsense-Images,
Plugins und Abhängigkeiten Dritter gelten die jeweiligen eigenen Lizenzen.
