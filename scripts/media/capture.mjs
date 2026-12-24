// Takes the screenshots used by the README, the website and the banners: the real PitStop web UI,
// running on the laptop with made-up data (scripts/media/demo.py), in headless Chrome.
//
//   node scripts/media/capture.mjs [base url, http://127.0.0.1:8765 by default] [output directory, build/media/raw]
//
// Start the demo first and let it drive for a minute, so the Cockpit graphs have something to show:
//   python scripts/media/demo.py 8765
import {mkdirSync} from 'node:fs';
import {openChrome, sleep} from './chrome.mjs';

const [base = 'http://127.0.0.1:8765', out = 'build/media/raw'] = process.argv.slice(2);
mkdirSync(out, {recursive: true});

// Only ever the demo: a real comma has a dongle ID, the demo has none
const device = await fetch(base + '/api/device').then(r => r.json(), () => null);
if (!device) throw new Error(`nothing answers at ${base}/api/device: start scripts/media/demo.py first`);
if (device.dongle_id || device.hardware_serial)
  throw new Error(`${base} has a dongle ID or a serial: that is a real device, and the pictures must never show real data`);

// Text that must never be in a picture: dongle IDs (16 hex), VINs (17 characters), coordinates
const PRIVATE = [/\b[0-9a-f]{16}\b/i, /\b[A-HJ-NPR-Z0-9]{17}\b/, /-?\d{1,3}\.\d{4,},\s*-?\d{1,3}\.\d{4,}/];

const browser = await openChrome();
const settled = `document.readyState==="complete"&&document.fonts.status==="loaded"
  &&![...document.querySelectorAll(".page.active, .page[style*=block]")].some(p=>/Loading\\.\\.\\./.test(p.innerText))`;

// One page, in the given theme and size; prefs go in before the page's own scripts read them
async function page(name, {theme = 'dark', width = 1200, height = 750, scale = 2, ready = 'true', hide = ''} = {}) {
  const tab = await browser.open('about:blank', width, height, scale);
  await tab.send('Page.addScriptToEvaluateOnNewDocument', {source: `
    try{localStorage.setItem("pitstop_last_page",${JSON.stringify(name)});localStorage.setItem("pitstop_theme",${JSON.stringify(theme)});}catch(e){}`});
  await tab.send('Page.navigate', {url: base + '/'});
  await tab.until(settled);
  await tab.until(ready, 30000);
  // what would show half cut at the edge of a detail picture
  if (hide) await tab.js(`document.querySelectorAll(${JSON.stringify(hide)}).forEach(e=>e.style.visibility="hidden");1`);
  await sleep(1500);  // one more live update, so every instrument has moved at least once
  const text = await tab.js('document.body.innerText');
  for (const re of PRIVATE) {
    const m = text.match(re);
    if (m) throw new Error(`${name}: the page shows "${m[0]}", which looks like private data`);
  }
  return tab;
}

try {
  const shot = async (file, name, options, selector) => {
    const tab = await page(name, options);
    await tab.save(`${out}/${file}`, selector);
    await tab.close();
  };
  const driving = `document.getElementById("ck-status").textContent.trim()==="Recording"`;
  const vehicle = `/Tesla Model S/.test(document.getElementById("vh-hero").innerText)
    &&!document.querySelector("#page-vehicle .vh-loading")`;

  await shot('cockpit-dark.png', 'cockpit', {ready: driving});
  await shot('cockpit-light.png', 'cockpit', {theme: 'light', ready: driving});
  await shot('vehicle-dark.png', 'vehicle', {ready: vehicle});
  await shot('vehicle-card.png', 'vehicle', {ready: vehicle, hide: '#page-vehicle .page-desc'}, '#vh-hero');
  await shot('cockpit-phone.png', 'cockpit', {width: 390, height: 844, scale: 3, ready: driving});
  await shot('cockpit-phone-light.png', 'cockpit', {theme: 'light', width: 390, height: 844, scale: 3, ready: driving});
  await shot('vehicle-phone.png', 'vehicle', {width: 390, height: 844, scale: 3, ready: vehicle});
} finally {
  await browser.close();
}
