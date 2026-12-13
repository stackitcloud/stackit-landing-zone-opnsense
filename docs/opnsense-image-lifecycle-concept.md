# Building, qualifying and delivering OPNsense images

[English](opnsense-image-lifecycle-concept.md) | [Deutsch](opnsense-image-lifecycle-concept.de.md)

**Architecture decision of 12 December 2026 · Option A**

STACKIT Object Storage hosts each QCOW2 image at a version-specific address.
This repository qualifies the image and publishes signed release metadata.
The Landing Zone Accelerator adopts a tested version. The Configurator downloads
the file for jobs that need it.

**Next step:** An external build currently produces the image. A dedicated
build workflow in this repository will make the sources and settings behind
each image traceable.

## Why a separate repository?

We can qualify and publish an OPNsense update independently of the Configurator.
The Accelerator controls when to adopt a release. A new catalogue entry leaves
approved plans and running firewalls unchanged.

Cloud Foundry staging previously restored the image after it had been excluded
from the upload. OPNsense 26.7.11 alone occupied about 764 MiB in the unpacked
runner. New packages also remove that copy from the API's inspection package.
Firewall jobs now incur the download time.

## From build to installation

```mermaid
flowchart TD
    A["Image build · currently external"] --> B["Versioned QCOW2 in Object Storage"]
    A --> C["Candidate in a pull request"]
    B --> D["Check file and provenance"]
    C --> D
    D --> E["OpenTofu plans with mock providers"]
    D --> F["Single node and HA in the lab"]
    E --> G["Review results and approve release"]
    F --> G
    G --> H["Signed catalogue on GitHub"]
    H --> I["Accelerator pins a version"]
    I --> J["Local OpenTofu or Configurator runner"]
    B -->|on demand| J
    J --> K["Image and boot volumes in customer project"]
```

| Step | Work and result |
| --- | --- |
| [Intake](../.github/workflows/intake.yml) | Check address, size, SHA-256 and QCOW2 properties against the [candidate](../candidates/26.7.11-1.json). |
| [Integration](../.github/workflows/consumer.yml) | Match the Accelerator revision and provider lock file and verify single-node and HA plans. |
| [Live qualification](../.github/workflows/live.yml) | Test isolated installations, including TLS, login, drift, alias changes and HA failover. Clean up even after failures and verify the inventory. |
| [Publication](../.github/workflows/publish.yml) | Verify evidence for the same file and tested revisions. After approval in the protected environment, sign the catalogue, manifest and evidence and publish them as a GitHub release. |

Successful cleanup alone cannot qualify an image. A second person reviews
failed attempts and provenance before approval. The [operating guide](../README.md)
covers the individual commands and recovery after an interrupted test.

## Bringing the image build into this repository

The first contribution can document the existing build with its inputs,
scripts and instructions for running it locally. A dedicated workflow can
then call the same scripts. The candidate file provides the interface to the
existing checks, allowing the build to move here in stages.

1. Version sources, patches, package and plugin versions, licenses, build tools
   and default configuration. Record the source revision and build run.
2. Build a standalone QCOW2 in a clean environment. Contract 1 requires amd64,
   BIOS and a virtual disk size of 16 GiB. Check for residual credentials and
   installation-specific keys before export.
3. Compute size and SHA-256. Store the file under a fresh object name. Assign
   a new release ID whenever the bytes change, even for the same OPNsense
   version. Preserve existing objects and manifests.
4. Submit a candidate by pull request. Independently verify provenance and
   digest. Keep the signing key and customer project access out of the build.
   Release approval remains a separate step.

Build sources and plugin inventory remain unverified for the first external
candidate. Repeating the build with identical inputs and comparing the
results will establish which parts are reproducible.

## Contract with the Accelerator

Consumers verify the Ed25519 signature with a separately distributed trust
key. Selection requires a matching Accelerator revision, exact STACKIT and
OPNsense provider versions and the contract version. Incompatible changes to
interface order, initial access, the policy API or HA behavior require a new
contract version and corresponding Accelerator support.

1. The Accelerator adopts a verified catalogue snapshot. Plan selection pins
   the release ID, source and digest. Apply uses the same selection even if a
   newer release has been approved in the meantime.
2. When required, download the file before running OpenTofu, verify size and
   SHA-256 and make it available as `firewall-image.qcow2`. A missing file or
   digest mismatch stops the job without switching to another version.
3. The [connectivity module](https://github.com/stackitcloud/stackit-landing-zone/blob/main/src/modules/connectivity/5-firewall.tf)
   imports the file into the customer project. Boot volumes use the resulting
   image ID.

For standalone deployments, operators keep the selection with the plan and
prepare the file locally. For new [Configurator packages](https://github.com/stackitcloud/stackit-landing-zone/blob/main/landing-zone-configurator/deploy/runner/README.md),
the build binds the selection to the runner. A temporary task verifies the
download before activation. At runtime the following rules apply.

| Job | Local image file |
| --- | --- |
| Application Landing Zone or platform without a firewall | Unnecessary |
| Single firewall or HA pair | Required for plan and apply |
| Drift check or policy change in the platform root with an image resource | Required because the provider checks the local path during planning |
| Reduced retirement root without an image resource | Unnecessary |

## Existing installations and recovery

Historical packages retain their identity and, where required, their previous
recovery path. Keep objects, signatures and digests available while any plan or
installation references that version. Acceptance covers a version change
between plan and apply, interrupted downloads, corrupted files and plan,
apply, drift checks and teardown with and without a firewall.

Installed firmware may differ from the original image. Upgrading a running
firewall requires a tested upgrade and recovery path for each supported
starting version.

A STACKIT Compute image ID shared across organizations could eliminate both
download and reimport. That alternative remains open. Option A works without
a shared image ID or a dedicated firewall runner.
