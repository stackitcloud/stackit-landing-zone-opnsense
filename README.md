# STACKIT Landing Zone OPNsense

[English](README.md) | [Deutsch](README.de.md)

This repository checks externally built OPNsense images for the Landing Zone
Accelerator. The initial candidate is the image already referenced by Accelerator
commit `7f2b44ba`. Its build process remains external. The local release suffix
identifies this intake. No release has been promoted here.

## Inspect a candidate

Use Node.js 22 or later. Run from the repository root in a fresh private directory
for the output. No cloud credentials are required.

```sh
node test/image.test.mjs
work=$(mktemp -d)
node cli.mjs inspect candidates/26.7.11-1.json "$work"
```

Append a local QCOW2 path to inspect an existing download. The command checks
size, SHA-256 and selected QCOW2 v3 header fields before exposing
`firewall-image.qcow2`. Remove the scratch directory after inspection.
The external image workflow repeats this check on candidate changes on main
or manually for one release. This does not boot or qualify the appliance.

## Release boundary

Contract 1 targets amd64, BIOS boot and a standalone 16 GiB virtual disk.
The candidate records the exact Accelerator and provider versions to test.
Review the expected digest independently before accepting a candidate.
Never change an existing release identifier to point at new bytes.

The catalogue module builds an unsigned proposal from the previous trusted
catalogue and a qualification record. It requires matching image and manifest
hashes and report hashes for standalone, HA, configuration, failover, retry and
retirement. It checks structure only. The approver must verify the underlying
reports. Live tests, managed signing and publication are pending.

The consumer accepts an Ed25519 signature over the exact catalogue bytes,
including all embedded manifests. Supply a trusted PEM public key independently.
After qualification, select once and preserve the resulting lock with the
approved plan. Prepare in a fresh job directory for each run.

```sh
node cli.mjs select catalogue.json catalogue.sig trusted.pem runtime.json selection.json
node cli.mjs prepare catalogue.json catalogue.sig trusted.pem runtime.json selection.json "$work"
```

The caller protects the lock and supplies trusted runtime metadata in
`runtime.json` from its own build. Both commands require exact matches for
`accelerator`, `stackitProvider`, `opnsenseProvider` and `contract`. A newer stable selection
cannot change the pinned image. These commands are not yet wired into hosted
runners. A new image does not upgrade existing boot volumes.

## Accelerator integration

The [consumer workflow](.github/workflows/consumer.yml) checks out the precise
Accelerator revision for each candidate and compares the STACKIT and OPNsense
provider versions with its dependency lock. For 26.7.11-1 the runner embeds
`76aa91ef`. Its source tree under `src/` matches release commit `7f2b44ba`.

To reproduce the test, use a clean, disposable checkout of that revision,
Python 3, Node.js 22 and OpenTofu 1.12.5. Run from this repository.

```sh
node consumer.mjs candidates/26.7.11-1.json /path/to/accelerator
```

Append a local QCOW2 path to reuse verified bytes. The command materializes
the image under `src/`, runs firewall tests and OpenTofu single-node and HA
plans with mock providers, then removes its image. It initializes providers
without a backend. The test needs no tenant credentials. A pass cannot serve
as a live deployment, failover or retirement receipt.

Live qualification needs a dedicated test identity, an isolated state per run
and topology, unique resource names and cleanup that survives a cancelled job.
Never point this workflow at the shared deployment verification state.

## Persistent test projects

[infra/lab](infra/lab) manages the `OPNSense` folder and two persistent projects
in EU01. Use OpenTofu 1.12.6 and the committed provider lock. Supply
`TF_VAR_organization_id` and `TF_VAR_owner_email` through the operator environment.
The owner is the test identity. Only the bootstrap operator needs organization
access. CI runs format, validation and a mock plan without credentials.

Use the existing encrypted lab state and matching encryption configuration for
any changes. Never initialize an empty state for an existing lab. Review the
plan before applying. The folder and projects have deletion protection.
Read `project_ids` from the state to bind each topology to its project.

| Key | Project | Use |
| --- | --- | --- |
| single | opnsense-test-single | Standalone appliance |
| ha | opnsense-test-ha | Primary, secondary and failover tests |

Keep test deployments in separate states and serialize runs per project.
A test cleanup owns only its deployment resources. Exclude the persistent
lab root from cleanup. Before enabling live CI, provide project-scoped
execution identities and durable state storage for the test runs. Never
upload the organization bootstrap key or the lab state as a workflow artifact.
