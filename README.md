# STACKIT Landing Zone OPNsense

[English](README.md) | [Deutsch](README.de.md)

This repository checks externally built OPNsense images for the Landing Zone
Accelerator. The initial candidate is the image already referenced by Accelerator
commit `7f2b44ba`. Its build process remains external. The local release suffix
identifies this intake. See [Releases](https://github.com/stackitcloud/stackit-landing-zone-opnsense/releases) for signed catalogues.

[Image build, qualification and delivery concept](docs/opnsense-image-lifecycle-concept.md)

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

Run **Publish signed OPNsense catalogue** on main with the release identifier,
the two live run IDs and the offline integration run ID. Use the same live ID
twice when both jobs passed together. The workflow compares the tested files
with the release revision and checks the exact candidate digest, TLS checks,
repeated login, drift, alias lifecycle, failover, recovery and empty inventory.
A cleanup-only run cannot qualify an image. If another job failed in a selected
run, its cleanup must have passed and the failure appears in the review summary.

An independent reviewer checks the linked results, any failed attempts and
the external build provenance before approving `opnsense-release`. Keep that
environment restricted to main with a required reviewer. The private Ed25519
key is its secret `CATALOGUE_ED25519`. Distribute the trusted public key
`release-key.pem` separately. The job rebuilds the proposal, compares the
reviewed digest and signs the catalogue, manifest and evidence. It publishes
only metadata under `opnsense-<release>`. Keep prior releases available.
Do not rotate the key without migrating the signing history and consumer trust.

To update the standalone Accelerator, download the approved catalogue and
signature and run the following command at the Accelerator root with the
tested source commit available locally. Review and commit the resulting
`bin/opnsense/snapshot.json` in the Accelerator repository. Never copy a
private key, raw job logs or lab state into that repository.

```sh
node bin/opnsense-image.mjs install /path/to/verified-release
```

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
cannot change the pinned image. New Configurator runners use the version pinned at
build time and fetch the image on demand. A new image does not upgrade existing boot volumes.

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
Keep local errors and pin material private. Pull requests run offline checks and
mock plans. Live tests do not publish or promote images.

## GitHub-hosted live qualification

Start **Live appliance qualification** on main. Choose a reviewed release
such as `26.7.11-1` and `single`, `ha` or `both`. Leave `recover_run` empty.
Review the commit and approve each selected environment. Separate Ubuntu
runners can test both topologies in parallel. Each project runs one job at
a time. An unexpected inventory stops provisioning.

| Topology | Protected environment | Temporary resources |
| --- | --- | --- |
| single | opnsense-lab | 10 |
| ha | opnsense-lab-ha | 15 |

### Operator setup

1. Limit both environments to the main branch and require a reviewer. Set
   the lab input `github_federation` to an object containing `repository`
   (owner/name) and `subject_prefix` (the immutable `sub_claim_prefix` from
   GitHub's OIDC configuration). Keep it on subsequent lab plans. Apply
   from the encrypted operator lab state.
2. In each environment, configure `LAB_PROJECT_ID` and
   `STACKIT_SERVICE_ACCOUNT_EMAIL` from the corresponding `project_ids` and
   `runner_emails` outputs. Generate a distinct random 40-byte key per
   environment and store its 80 lowercase hex characters as the environment
   secret `FIXTURE_STATE_KEY`. Keep the key stable across recovery attempts.
3. Set the repository variable `OPNSENSE_LAB_READY=true`. The two project
   roles use short-lived GitHub OIDC credentials scoped to dispatch of
   this workflow on main. No operator credentials or permanent VMs are needed.

The runner limits HTTPS ingress to its public IPv4 /32. Before the first
administrative API call it compares the TLS leaf fingerprint through the
authenticated VM console. A console rendering or login failure stops the test.
HA checks include configuration retry, CARP election, power failover,
recovery and policy synchronization. A delayed initial election remains a
failed check even when the roles later recover. See [issue #1](https://github.com/stackitcloud/stackit-landing-zone-opnsense/issues/1).

### Recovery

The cleanup step runs after test failures and checks both OpenTofu state and
the project inventory. After apply, the workflow uploads an AES-GCM encrypted
checkpoint for seven days containing the encrypted fixture state, inputs and
candidate manifest. The encryption key, plan, console data and appliance access
seed stay out of the artifact.

If a runner disappears after upload, confirm the old run has ended. Dispatch
the same release and affected topology with the original workflow run ID in
`recover_run`. This restores the checkpoint only for destruction. If the
runner disappears before upload or the artifact has expired, inspect the
project inventory and reconcile the affected resources manually. Never
destroy the persistent lab root as a recovery measure.

## License

The tools, infrastructure code and documentation in this repository are
licensed under the [Apache License 2.0](LICENSE). External OPNsense images,
plugins and third-party dependencies retain their respective licenses.
