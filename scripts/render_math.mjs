// Renders TeX to HTML at build time. Input and output are JSON arrays on stdin and stdout.
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const katex = createRequire(import.meta.url)('../tools/katex/katex.min.cjs');
const items = JSON.parse(readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(items.map(([tex, display]) =>
  katex.renderToString(tex, { displayMode: display, throwOnError: true, strict: 'error', output: 'htmlAndMathml' }))));
