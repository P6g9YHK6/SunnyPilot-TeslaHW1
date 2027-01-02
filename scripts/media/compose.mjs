// Turns the raw screenshots (capture.mjs) into everything that's published:
//
//   build/media/repo   graphics/hero.png (2400x1300) and graphics/social-preview.png (1280x640), laid out
//                      like the repository: copy over it to refresh
//   build/site         the website (site/ with its pictures, fonts and the egg), published by site.sh
//
//   node scripts/media/compose.mjs [raw screenshots, build/media/raw by default]
//
// The font is Inter, from its official release, checked against a fixed hash and kept in build/media/fonts.
import {createHash} from 'node:crypto';
import {copyFileSync, cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {openChrome} from './chrome.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const raw = resolve(process.argv[2] || root + 'build/media/raw');
const repo = root + 'build/media/repo', fonts = root + 'build/media/fonts', site = root + 'build/site';
for (const dir of [repo, site]) rmSync(dir, {recursive: true, force: true});
mkdirSync(repo + '/graphics', {recursive: true});

// Inter 4.1 (SIL Open Font License), the font PitStop asks for
const INTER = {url: 'https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip',
  sha256: '9883fdd4a49d4fb66bd8177ba6625ef9a64aa45899767dde3d36aa425756b11e'};
if (!existsSync(fonts + '/InterVariable.woff2')) {
  mkdirSync(fonts, {recursive: true});
  const zip = Buffer.from(await (await fetch(INTER.url)).arrayBuffer());
  if (createHash('sha256').update(zip).digest('hex') !== INTER.sha256) throw new Error('Inter download has the wrong hash');
  writeFileSync(fonts + '/Inter.zip', zip);
  execFileSync('unzip', ['-o', '-j', fonts + '/Inter.zip', 'web/InterVariable.woff2', 'LICENSE.txt', '-d', fonts]);
  rmSync(fonts + '/Inter.zip');
}

const browser = await openChrome();
try {
  const ready = '[...document.images].every(i=>i.complete&&i.naturalWidth)&&document.fonts.status==="loaded"&&document.fonts.check("800 40px Inter")';
  const banner = async (kind, width, height, scale, file) => {
    const url = new URL('banner.html', import.meta.url);
    url.search = new URLSearchParams({kind, raw: pathToFileURL(raw).href, fonts: pathToFileURL(fonts).href});
    const tab = await browser.open(url.href, width, height, scale);
    await tab.until('document.images.length===2&&' + ready);
    await tab.save(file);
    await tab.close();
  };
  await banner('hero', 1200, 650, 2, repo + '/graphics/hero.png');
  await banner('social', 1280, 640, 1, repo + '/graphics/social-preview.png');

  // The site: its own files, Inter with its licence, PitStop's egg, the social card, and the pictures
  // as webp at twice the width they are shown at; index.html gets their real size
  cpSync(root + 'site', site, {recursive: true});
  writeFileSync(site + '/.nojekyll', '');
  mkdirSync(site + '/fonts'); mkdirSync(site + '/media');
  copyFileSync(fonts + '/InterVariable.woff2', site + '/fonts/InterVariable.woff2');
  copyFileSync(fonts + '/LICENSE.txt', site + '/fonts/OFL.txt');
  copyFileSync(root + 'openpilot/pitstop/static/js/egg.js', site + '/egg.js');
  copyFileSync(repo + '/graphics/social-preview.png', site + '/social-preview.png');
  const sizes = {};
  const picture = async (source, width, file) => {
    const tab = await browser.open(pathToFileURL(source).href, 400, 400);
    await tab.until('document.images.length===1&&document.images[0].complete&&document.images[0].naturalWidth>0');
    const height = await tab.js(`Math.round(${width}*document.images[0].naturalHeight/document.images[0].naturalWidth)`);
    await tab.resize(width, height, 1);
    await tab.js(`document.body.style.cssText="margin:0;display:block";document.images[0].style.cssText="display:block;margin:0;width:${width}px;height:${height}px";1`);
    await tab.save(`${site}/media/${file}`);
    sizes[file] = [width / 2, height / 2];
    await tab.close();
  };
  await picture(raw + '/cockpit-dark.png', 2304, 'cockpit-dark.webp');
  await picture(raw + '/cockpit-light.png', 1200, 'cockpit-light.webp');
  await picture(raw + '/vehicle-card.png', 1200, 'vehicle-card.webp');
  const icon = await browser.open(pathToFileURL(root + 'site/favicon.svg').href, 180, 180, 1);
  await icon.js('document.documentElement.setAttribute("width","180");document.documentElement.setAttribute("height","180");1');
  await icon.save(site + '/apple-touch-icon.png');
  await icon.close();
  const git = (...args) => execFileSync('git', ['-C', root, ...args], {encoding: 'utf8'}).trim();
  const version = `${git('rev-parse', '--short=8', 'HEAD')} (${git('log', '-1', '--format=%cs')})`;
  const indexFile = site + '/index.html';
  writeFileSync(indexFile, readFileSync(indexFile, 'utf8').replace('{{VERSION}}', version)
    .replace(/(src="media\/([\w-]+\.webp)")/g, (all, attr, file) => sizes[file] ? `${attr} width="${sizes[file][0]}" height="${sizes[file][1]}"` : all));
} finally {
  await browser.close();
}
// Same check as the reference repos: say when the pictures really changed
for (const f of ['graphics/hero.png', 'graphics/social-preview.png']) {
  const before = existsSync(root + f) ? createHash('sha256').update(readFileSync(root + f)).digest('hex') : null;
  const after = createHash('sha256').update(readFileSync(repo + '/' + f)).digest('hex');
  console.log(`${before === after ? 'same' : 'new '} ${f}`);
}
