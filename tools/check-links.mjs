// Checks the links in the documentation and the website: node tools/check-links.mjs
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';

const root = join(import.meta.dirname, '..');
const files = ['README.md', 'CONTRIBUTING.md', 'CHANGELOG.md', 'NOTICE', 'site/index.html'];
const own = 'https://piyushpapaya.github.io/Claude-Usage-Display/'; // Only exists after the first deployment.
const web = new Map();
const problems = [];

const slug = (heading) => heading.toLowerCase().replace(/[^\w\- ]/g, '').trim().replaceAll(' ', '-');

for (const file of files) {
  const text = readFileSync(join(root, file), 'utf8').replace(/```[\s\S]*?```/g, '');
  const anchors = new Set([...text.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]));
  for (const [, heading] of text.matchAll(/^#+ (.+)$/gm)) anchors.add(slug(heading));
  const links = [...text.matchAll(/(?:href|src)="([^"]+)"|\]\(([^)\s]+)\)|(?<=[\s,<])(https:\/\/[^\s<>`"]+)/g)].map((m) => m[1] ?? m[2] ?? m[3]);
  for (const link of new Set(links)) {
    if (link.startsWith('http://localhost') || link.startsWith(own)) continue;
    if (link.startsWith('https:')) web.set(link.split('#')[0], file);
    else if (link.startsWith('#')) {
      if (!anchors.has(link.slice(1))) problems.push(`${file}: no anchor ${link}`);
    } else if (!existsSync(join(root, dirname(file), link))) problems.push(`${file}: no file ${link}`);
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
