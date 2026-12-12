# Working on STACKIT Landing Zone OPNsense

This repository qualifies externally built OPNsense images and publishes signed
release metadata for the Landing Zone Accelerator. Keep the image build, lab
fixtures and consumer deployment separate. Read README.md before live work.

## Changes and checks

- Keep README.md and README.de.md in sync. Explain how changes affect existing
  images, pinned plans and recovery. Use conventional commit messages.
- Use Node.js 22, Python 3 and the OpenTofu version in .github/workflows/check.yml.
  Run the relevant offline checks before submitting changes.

  ```sh
  node --test test/*.test.mjs
  node --check console.cjs
  python3 -m unittest discover -s test
  for root in infra/lab infra/fixture; do
    (cd "$root" && tofu fmt -check && tofu init -backend=false -lockfile=readonly -input=false && tofu validate && tofu test) || exit 1
  done
  ```

- Keep provider locks and action commit pins reviewed. For changes to the image
  contract, check the standalone consumer and the Accelerator integration.
  Include negative tests for mismatched inputs and invalid signatures.

## Testing and recovery

- Use standard GitHub-hosted runners for live qualification. Use only the
  dedicated lab projects. The organization is shared with other deployments.
  Scope each operation to the selected fixture and its own state.
- Keep credentials, private keys, appliance passwords, state, plans, raw logs
  and images out of Git and public artifacts. Preserve encrypted recovery
  checkpoints and their access restrictions.
- Run cleanup even after failures. Verify empty fixture inventory. For an
  interrupted run, follow the README recovery procedure using the original
  checkpoint. Never destroy the persistent lab to clean up a fixture.
- Report failed attempts alongside retries. A successful cleanup alone does
  not qualify a release.

## Release and distribution

- Add a new candidate ID for new bytes. Preserve published manifests and
  catalogue history. Verify the source, digest and tested revisions.
- Require single-node, HA and offline integration evidence and independent
  review in the protected release environment. Keep signing keys there.
- Publish signed metadata only. Distribute the trusted public key separately.
  The Accelerator consumes the verified catalogue and signature. Keep lab
  evidence and internal identifiers out of the public consumer repository.
- Apply Apache-2.0 to original contributions. Preserve third-party notices
  and document the origin and license of any imported code.
