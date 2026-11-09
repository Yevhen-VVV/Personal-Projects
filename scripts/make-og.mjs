#!/usr/bin/env node
/**
 * Renders public/brand/og.jpg (1200×630), the picture shown when someone
 * texts or shares a link to the site. Same layout as the flyer's top band.
 * Run: node scripts/make-og.mjs   (needs Playwright's Chromium, like the audit)
 */
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright';

const root = new URL('..', import.meta.url).pathname;
const font = join(root, 'node_modules/@fontsource-variable/montserrat/files/montserrat-latin-wght-normal.woff2');
const logo = join(root, 'public/brand/logo.png');
const html = `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: M; src: url(file://${font}) format('woff2'); font-weight: 100 900; }
* { box-sizing: border-box; margin: 0; }
body { width: 1200px; height: 630px; display: grid; grid-template-columns: 430px 1fr; font-family: M, sans-serif; }
.l { background: #fef9ed; display: grid; place-items: center; }
.l img { width: 340px; height: auto; }
.r { background: #0e7c8c; color: #fff; padding: 60px 52px; display: flex; flex-direction: column; justify-content: center; }
h1 { font-weight: 800; font-size: 50px; line-height: 1.16; letter-spacing: .08em; text-transform: uppercase; }
p { margin-top: 26px; font-size: 27px; font-weight: 500; line-height: 1.4; color: #fef9ed; }
.u { margin-top: 30px; display: flex; gap: 16px; align-items: center; }
.pill { background: #faab37; color: #021f3c; font-weight: 800; font-size: 22px; letter-spacing: .12em; text-transform: uppercase; padding: 10px 22px; border-radius: 999px; }
.w { font-size: 24px; font-weight: 700; letter-spacing: .04em; }
</style></head><body>
<div class="l"><img src="file://${logo}" alt=""></div>
<div class="r">
  <h1>Let us take you<br>on an adventure,<br>big or small!</h1>
  <p>Private rides from Flagstaff, Arizona to the Grand Canyon, Sedona and beyond.</p>
  <div class="u"><span class="pill">Up to 6 passengers</span><span class="w">threetickets.com</span></div>
</div></body></html>`;

const dir = mkdtempSync(join(tmpdir(), 'og-'));
const file = join(dir, 'og.html');
writeFileSync(file, html);
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.goto('file://' + file);
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: join(root, 'public/brand/og.jpg'), type: 'jpeg', quality: 86 });
await browser.close();
console.log('Wrote public/brand/og.jpg');
