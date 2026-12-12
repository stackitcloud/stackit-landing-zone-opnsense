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
