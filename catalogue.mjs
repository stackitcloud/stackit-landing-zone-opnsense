import {candidate, digest, validDigest} from './image.mjs';

// Output is unsigned. An independent release approver checks the evidence
// against the test runs before signing the complete catalogue.
export function promote(previous, raw, evidenceBytes) {
  const manifest = candidate(raw);
  const proof = JSON.parse(evidenceBytes);
  if (proof.manifestSha256 !== digest(JSON.stringify(manifest)) ||
      proof.imageSha256 !== manifest.sha256 ||
      !['standalone','ha','configuration','failover','retry','retirement'].every(name =>
        proof.results?.[name]?.status === 'passed' && validDigest(proof.results[name].reportSha256)))
    throw Error('incomplete_qualification');
  if (previous.schema !== 1 || previous.releases.some(r => r.manifest.release === manifest.release))
    throw Error('release_exists');
  return {schema: 1, stable: manifest.release, releases: [
    ...previous.releases, {manifest, evidenceSha256: digest(evidenceBytes)}
  ]};
}
