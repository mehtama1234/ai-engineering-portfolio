// Runs before `npm run build`: makes sure the Signal Desk design kit that vite.config.ts aliases is present.
//
// - DESIGN_KIT_PATH set: use that checkout as-is.
// - Otherwise: clone the kit into web/vendor/design-kit (gitignored) at the pinned commit, if it is not there yet.
//
// Either way, run the kit's own generator (scripts/gen.mjs, which its `prepare` script runs) when its generated
// files are missing: a raw git checkout of the kit lacks src/content/words-areas.ts and cannot be built without it.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// The kit lives in a private repository: set DESIGN_KIT_REPO to its clone URL (or DESIGN_KIT_PATH to a checkout).
const KIT_REPO = process.env.DESIGN_KIT_REPO;
const KIT_COMMIT = '215df7d94bcb2b67a0119c36fc0eb14e2b0dfb35'; // design kit v0.4.0

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const kitPath = process.env.DESIGN_KIT_PATH || path.join(WEB, 'vendor', 'design-kit');

const run = (cmd, args, cwd) => execFileSync(cmd, args, { cwd, stdio: 'inherit' });

if (!fs.existsSync(kitPath)) {
  if (process.env.DESIGN_KIT_PATH) {
    throw new Error(`DESIGN_KIT_PATH points to ${kitPath}, which does not exist`);
  }
  if (!KIT_REPO) {
    throw new Error('Design kit missing: set DESIGN_KIT_PATH to a checkout, or DESIGN_KIT_REPO to its clone URL');
  }
  console.log(`Fetching design kit ${KIT_COMMIT.slice(0, 7)} into ${kitPath}`);
  run('git', ['clone', '--filter=blob:none', '--no-checkout', KIT_REPO, kitPath], WEB);
  run('git', ['checkout', '--detach', KIT_COMMIT], kitPath);
}

if (!fs.existsSync(path.join(kitPath, 'src', 'content', 'words-areas.ts'))) {
  run('node', [path.join('scripts', 'gen.mjs'), '--quiet'], kitPath);
}
