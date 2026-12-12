import { readFile, writeFile } from 'node:fs/promises';
import { candidate, digest, prepare, resolveRelease } from './image.mjs';

const [mode, ...args] = process.argv.slice(2);
try {
  if (mode === 'inspect' && [2,3].includes(args.length)) {
    const [file, dir, local] = args;
    const manifest = candidate(await readFile(file));
    await prepare(manifest, dir, local);
    console.log(JSON.stringify({release: manifest.release, manifestSha256: digest(JSON.stringify(manifest)),
      sha256: manifest.sha256, checks: ['size','sha256','qcow2-header']}));
  } else if (['select','prepare'].includes(mode) && args.length === (mode === 'select' ? 5 : 6)) {
    const [catalogue, sig, key, runtime, lock, dir] = args;
    const selected = resolveRelease(await readFile(catalogue), await readFile(sig), await readFile(key), JSON.parse(await readFile(runtime)),
      mode === 'select' ? undefined : JSON.parse(await readFile(lock)));
    if (mode === 'select') await writeFile(lock, JSON.stringify(selected.lock), {flag: 'wx'});
    else await prepare(selected.manifest, dir);
  } else throw Error('invalid_arguments');
} catch (error) {
  console.error('Image operation failed', /^[a-z_]+$/.test(error.message) ? error.message : error.code ?? 'invalid_input');
  process.exitCode = 1;
}
