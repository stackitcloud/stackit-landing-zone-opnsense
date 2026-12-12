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

## Live qualification on the operator host

Use one trusted Linux host with Python 3.11+, requests, Node, Bash, curl, Git
and OpenTofu. Keep the protected lab files under `.local/lab` (encrypted
`terraform.tfstate`, `state.key` and initialized `data/`). Restrict the entire
directory to the operator. Local access to both key and state allows decryption.
Set `STACKIT_SERVICE_ACCOUNT_KEY_PATH` to the operator key path. Set `TOFU`
and `IMAGE_FILE` for alternative executable and local QCOW2 paths. Use the same
operator and checkout throughout. Only run reviewed candidate revisions.

```bash
set -eo pipefail
export CANDIDATE=26.7.11-1.json
revision=$(node -p "require('./candidates/' + process.env.CANDIDATE).accelerator")
git -C "$ACCELERATOR" archive "$revision" src/modules/connectivity src/modules/firewall-config | tar -x -C .local
python3 qualify.py single "$ACCELERATOR" "$PIN_HOOK"
python3 qualify.py ha "$ACCELERATOR" "$PIN_HOOK" --token "$TOKEN_HOOK"
```

`ACCELERATOR` points to the local Accelerator Git repository. Supply absolute
paths to two trusted operator executables. The pin hook receives the topology,
fixture JSON (project, servers and public_ips in node order) and empty pin
directory. Wait for boot and verify each TLS certificate independently through
the authenticated server console. Write each verified PEM as the lowercase
SHA-256 hex of `https://<IPv4>` plus `.pem`. Fail on uncertainty. The HA token
hook receives the project UUID and prints only a short-lived access token on
stdout for reading, stopping and starting the primary server. Hooks inherit
only PATH and HOME. Keep both hooks and all credentials off GitHub.

Each run locks its topology, checks the pinned scripts, image, plan and drift,
then checks repeated initialization, NICs and alias changes. HA also tests a
restart of configuration after the backup step, CARP election, takeover during
a real primary stop, recovery and peer synchronization. An initial election
failure fails the run even if a manual reboot later restores service.

Cleanup uses the separate encrypted fixture state even after failed checks.
After a host crash inspect the project and state, then run
`python3 fixture.py ha destroy` or `python3 fixture.py single destroy` with
the original inputs. If state is missing, reconcile the inventory manually.
Keep local errors and pin material private. CI only runs offline checks and
mock plans. Live tests do not publish or promote images.

### Manual live workflow

The live workflow runs on main only. Before enabling it, restrict a dedicated
runner group to this reviewed workflow on main, protect the `opnsense-lab`
environment with branch restrictions and required reviewers, and isolate the
operator host from PR jobs. If workflow-level isolation is unavailable, keep
running locally. Never register a general-purpose developer host or use the
organization bootstrap identity on this runner.

Protect both environments with required reviews and main-only deployment policies.
The lab creates two service accounts with project-specific IaaS roles. Only the
HA account can start and stop servers. Set the OpenTofu input `github_federation`
to an object with `repository` (owner/name) and `subject_prefix` (the immutable
`sub_claim_prefix` from GitHub's repository OIDC configuration). Keep this input
on subsequent lab plans. Omitting it removes both trust relationships.

Use a separate Linux host per project. Provision the reviewed dispatch commit
at `/opt/opnsense-lab`, a private persistent `.local` directory and the pinned
Accelerator scripts described above. Configure the following on each host.

| LAB_TOPOLOGY | Runner label | GitHub environment |
| --- | --- | --- |
| single | opnsense-lab-single | opnsense-lab |
| ha | opnsense-lab-ha | opnsense-lab-ha |

Set `LAB_PROJECT_ID` and `STACKIT_SERVICE_ACCOUNT_EMAIL` from the corresponding
`project_ids` and `runner_emails` outputs. Keep the bootstrap state, key and
`STACKIT_SERVICE_ACCOUNT_KEY_PATH` off the runner. Set `ACCELERATOR` and
`PIN_HOOK`. In Actions, this hook receives the short-lived STACKIT token via
stdin until EOF. The HA power check also uses federation automatically.
OpenTofu reads a fresh GitHub assertion via an anonymous memory file on Linux.
Before activation, verify both hosts and the restriction to this workflow.
Only then set the repository variable
`OPNSENSE_LAB_READY=true`. Dispatch **Live appliance qualification** with a
candidate ID and one topology or both. Each project runs independently.
Logs stay under `.local/`. Check inventory after cancellation or timeout.

If the primary reports BACKUP after configuration, the lab observes both
nodes for up to six minutes while the secondary remains MASTER. A delayed
election stays visible as a failed native check. Both peers must have CARP enabled, zero demotion and maintenance mode off. A missing VIP, two masters
or two backups stops observation immediately. See [issue #1](https://github.com/stackitcloud/stackit-landing-zone-opnsense/issues/1).
