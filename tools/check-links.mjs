// Checks the links in the documentation and the website: node tools/check-links.mjs
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';

const root = join(import.meta.dirname, '..');
const files = ['README.md', 'CONTRIBUTING.md', 'CHANGELOG.md', 'NOTICE', 'llms-install.md', 'docs/setup.md', 'docs/architecture.md', 'site/index.html'];
const own = 'https://piyushpapaya.github.io/Claude-Usage-Display/'; // Only exists after the first deployment.
// Files of this repo may be newer here than on GitHub.
const onGitHub = /^https:\/\/(?:github\.com\/PiyushPapaya\/Claude-Usage-Display\/blob|raw\.githubusercontent\.com\/PiyushPapaya\/Claude-Usage-Display)\/main\//;
const web = new Map();
const problems = [];

const slug = (heading) => heading.toLowerCase().replace(/[^\w\- ]/g, '').trim().replaceAll(' ', '-');

function anchorsOf(path) {
  const text = readFileSync(path, 'utf8').replace(/```[\s\S]*?```/g, '');
  return new Set([...[...text.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]), ...[...text.matchAll(/^#+ (.+)$/gm)].map((m) => slug(m[1]))]);
}

for (const file of files) {
  const text = readFileSync(join(root, file), 'utf8').replace(/```[\s\S]*?```/g, '');
  const links = [...text.matchAll(/(?:href|src)="([^"]+)"|\]\(([^)\s]+)\)|(?<=[\s,<])(https:\/\/[^\s<>`"]+)/g)].map((m) => m[1] ?? m[2] ?? m[3]);
  for (const link of new Set(links)) {
    if (link.startsWith('http://localhost') || link.startsWith(own)) continue;
    if (link.startsWith('https:') && !onGitHub.test(link)) {
      web.set(link.split('#')[0], file);
      continue;
    }
    const [name, anchor] = link.replace(onGitHub, '').split('#');
    const path = !name ? join(root, file) : join(root, onGitHub.test(link) ? '' : dirname(file), name);
    if (!existsSync(path)) problems.push(`${file}: no file ${link}`);
    else if (anchor && !anchorsOf(path).has(anchor)) problems.push(`${file}: no anchor ${link}`);
  }
}

await Promise.all([...web].map(async ([url, file]) => {
  try {
    const { status } = await fetch(url, { signal: AbortSignal.timeout(20000) });
    // Shops and others answer robots with 403 or 429. That says nothing about the link.
    if (status === 404 || status === 410 || status >= 500) problems.push(`${file}: ${status} ${url}`);
  } catch (error) {
    problems.push(`${file}: ${error.cause?.code ?? error.name} ${url}`);
  }
}));

console.log(problems.join('\n') || `All links work, ${web.size} of them on the web.`);
process.exitCode = problems.length ? 1 : 0;
