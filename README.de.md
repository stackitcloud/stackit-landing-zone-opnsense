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
