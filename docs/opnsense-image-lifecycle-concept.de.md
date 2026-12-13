# OPNsense-Images bauen, prüfen und bereitstellen

[English](opnsense-image-lifecycle-concept.md) | [Deutsch](opnsense-image-lifecycle-concept.de.md)

**Architekturentscheidung vom 12. Dezember 2026 · Variante A**

Das QCOW2-Image liegt unter einer versionsgebundenen Adresse im STACKIT Object
Storage. Dieses Repository prüft das Image und veröffentlicht signierte
Release-Metadaten. Der Landing Zone Accelerator übernimmt eine geprüfte Version.
Der Configurator lädt die Datei für die Aufträge, die sie benötigen.

**Nächster Schritt:** Die Image-Erzeugung läuft bisher extern. Eine eigene
Build-Pipeline in diesem Repository macht künftig nachvollziehbar, aus welchen
Quellen und mit welchen Einstellungen das Image entstanden ist.

## Warum ein eigenes Repository?

Ein Update von OPNsense lässt sich hier unabhängig vom Configurator prüfen
und veröffentlichen. Die Entscheidung, wann der Accelerator eine Version
übernimmt, bleibt beim Accelerator. Ein neuer Katalogeintrag ändert weder
einen freigegebenen Plan noch eine laufende Firewall.

Früher stellte das Cloud-Foundry-Staging die bereits aus dem Upload entfernte
Image-Datei wieder her. Allein OPNsense 26.7.11 belegte so rund 764 MiB im
entpackten Runner. Bei neuen Paketen entfällt diese Kopie auch für die
Paketprüfung in der API. Dafür benötigen Firewall-Aufträge Zeit für den Download.

## Vom Build zur Installation

```mermaid
flowchart TD
    A["Image-Build · heute extern"] --> B["Versioniertes QCOW2 im Object Storage"]
    A --> C["Kandidat im Pull Request"]
    B --> D["Datei und Herkunft prüfen"]
    C --> D
    D --> E["OpenTofu-Pläne mit simulierten Providern"]
    D --> F["Einzelbetrieb und HA im Testlabor"]
    E --> G["Ergebnisse prüfen und Release freigeben"]
    F --> G
    G --> H["Signierter Katalog auf GitHub"]
    H --> I["Accelerator übernimmt feste Version"]
    I --> J["Lokales OpenTofu oder Configurator-Runner"]
    B -->|bei Bedarf| J
    J --> K["Image im Kundenprojekt und Boot-Volumes"]
```

| Schritt | Aufgabe und Ergebnis |
| --- | --- |
| [Übernahme](../.github/workflows/intake.yml) | Adresse, Größe, SHA-256 und QCOW2-Eigenschaften gegen den [Kandidaten](../candidates/26.7.11-1.json) prüfen. |
| [Integration](../.github/workflows/consumer.yml) | Accelerator-Revision und Provider-Lockdatei abgleichen und Pläne für Einzelbetrieb und HA prüfen. |
| [Live-Test](../.github/workflows/live.yml) | Isolierte Installationen prüfen, unter anderem TLS, Anmeldung, Drift, Alias-Änderungen und HA-Failover. Testressourcen auch nach Fehlern bereinigen und das Inventar kontrollieren. |
| [Freigabe](../.github/workflows/publish.yml) | Nachweise für dieselbe Datei und die getesteten Revisionen prüfen. Nach Freigabe im geschützten Environment Katalog, Manifest und Nachweis signieren und als GitHub Release veröffentlichen. |

Ein erfolgreicher Rückbau allein qualifiziert kein Image. Vor der Freigabe
prüft eine zweite Person auch fehlgeschlagene Versuche und die Herkunft.
Die [Betriebsanleitung](../README.de.md) beschreibt die einzelnen Aufrufe
und die Wiederaufnahme nach einem abgebrochenen Test.

## Wie die Image-Erzeugung hier einzieht

Der erste Beitrag kann den heutigen Build mit seinen Eingaben, Skripten und
einer lokalen Anleitung dokumentieren. Danach ruft ein eigener Workflow
dieselben Skripte auf. Die Schnittstelle zur bestehenden Prüfung ist die
Kandidatendatei. Damit lässt sich der Build schrittweise übernehmen.

1. Quellen, Patches, Paket- und Plugin-Versionen, Lizenzen, Build-Werkzeuge und
   Standardkonfiguration versionieren. Den Quellstand und den Build-Lauf erfassen.
2. In einer sauberen Umgebung ein eigenständiges QCOW2 erzeugen. Für Vertrag 1
   gelten amd64, BIOS und 16 GiB virtuelle Festplattengröße. Vor dem Export
   auf zurückgebliebene Zugangsdaten und installationsspezifische Schlüssel prüfen.
3. Größe und SHA-256 ermitteln. Die Datei unter einem neuen Objektnamen ablegen.
   Bei veränderten Bytes eine neue Release-ID vergeben, auch bei gleicher
   OPNsense-Version. Bestehende Objekte und Manifeste erhalten.
4. Einen Kandidaten per PR vorlegen. Herkunft und Prüfsumme unabhängig prüfen.
   Der Build erhält weder den Signaturschlüssel noch Zugriff auf Kundenprojekte.
   Die Freigabe bleibt ein eigener Schritt.

Beim ersten externen Kandidaten sind Build-Quellen und Plugin-Bestand noch
ungeprüft. Ein wiederholter Build mit denselben Eingaben und ein Vergleich
der Ergebnisse machen später sichtbar, welche Teile reproduzierbar sind.

## Vertrag mit dem Accelerator

Der Verbraucher prüft die Ed25519-Signatur mit einem separat verteilten
Vertrauensschlüssel. Die Auswahl verlangt eine passende Accelerator-Revision,
die exakten Versionen der STACKIT- und OPNsense-Provider und die Vertragsversion.
Ändert sich beispielsweise die erwartete Schnittstellenreihenfolge, der
Erstzugang, die Policy-API oder das HA-Verhalten inkompatibel, braucht es
eine neue Vertragsversion und eine passende Integration im Accelerator.

1. Der Accelerator übernimmt einen geprüften Katalogstand. Die Auswahl für
   den Plan bindet Release-ID, Quelle und Prüfsumme. Apply verwendet dieselbe
   Auswahl, auch wenn zwischenzeitlich eine neuere Version freigegeben wurde.
2. Bei Bedarf die Datei vor OpenTofu laden, Größe und SHA-256 prüfen und als
   `firewall-image.qcow2` bereitstellen. Fehlt die Datei oder stimmt die
   Prüfsumme nicht, stoppt der Auftrag ohne Wechsel auf eine Ersatzversion.
3. Das [Connectivity-Modul](https://github.com/stackitcloud/stackit-landing-zone/blob/main/src/modules/connectivity/5-firewall.tf)
   importiert die Datei ins Kundenprojekt. Die Boot-Volumes verwenden die dort
   erzeugte Image-ID.

Ohne Configurator sichern Betreiber die Auswahl zusammen mit dem Plan und
stellen die Datei lokal bereit. Bei neuen [Configurator-Paketen](https://github.com/stackitcloud/stackit-landing-zone/blob/main/landing-zone-configurator/deploy/runner/README.de.md)
bindet der Build die Auswahl an den Runner. Ein temporärer Task prüft vor der
Aktivierung den Download. Im Betrieb gilt folgende Zuordnung.

| Auftrag | Lokale Image-Datei |
| --- | --- |
| Application Landing Zone oder Plattform ohne Firewall | Entfällt |
| Einzelne Firewall oder HA-Paar | Für Plan und Apply erforderlich |
| Drift-Prüfung oder Policy-Änderung im Plattform-Root mit Image-Ressource | Erforderlich, weil der Provider den lokalen Pfad schon im Plan prüft |
| Reduzierter Rückbau ohne Image-Ressource | Entfällt |

## Bestehende Installationen und Wiederherstellung

Historische Pakete behalten ihre Identität und bei Bedarf den bisherigen
Wiederherstellungsweg. Solange Pläne oder Installationen auf eine Version
verweisen, müssen die zugehörigen Objekte, Signaturen und Prüfsummen verfügbar
bleiben. Zur Abnahme gehören ein Versionswechsel zwischen Plan und Apply,
ein unterbrochener Download, eine beschädigte Datei sowie Plan, Apply,
Drift-Prüfung und Rückbau mit und ohne Firewall.

Die installierte Firmware kann vom ursprünglichen Image abweichen. Für ein
Upgrade bestehender Firewalls braucht jede unterstützte Ausgangsversion einen
eigenen geprüften Upgrade- und Wiederherstellungsweg.

Eine organisationsübergreifend nutzbare STACKIT Compute Image-ID könnte
Download und erneuten Import einsparen. Diese Alternative bleibt offen.
Variante A funktioniert ohne geteilte Image-ID und ohne speziellen Firewall-Runner.
