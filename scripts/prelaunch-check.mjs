#!/usr/bin/env node
/**
 * Go-live gate. Exits non-zero while anything blocks a public launch.
 * Run: npm run check:launch
 *
 * It reads the source rather than importing it, so it needs no build.
 * Every BLOCKER must be fixed before setting `launched: true`.
 * WARNINGS are worth fixing but do not block. NOTES are for information.
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const root = new URL('..', import.meta.url).pathname;
const read = (p) => readFileSync(join(root, p), 'utf8');
const blockers = [];
const warnings = [];
const notes = [];

function walk(dir) {
  return readdirSync(join(root, dir)).flatMap((name) => {
    const p = join(dir, name);
    return statSync(join(root, p)).isDirectory() ? walk(p) : [p];
  });
}

// 1. Placeholders still listed in config.
const config = read('src/config.ts');
const ph = config.match(/export const PLACEHOLDERS: string\[\] = \[([\s\S]*?)\];/);
const listed = ph ? [...ph[1].matchAll(/'([^']+)'/g)].map((m) => m[1]) : [];
if (listed.length) blockers.push(`config.ts PLACEHOLDERS still lists: ${listed.join(', ')}`);

// 2. Invented or draft values that must never ship.
for (const [re, why] of [
  [/555-01\d\d/, 'a fictional 555-01xx phone number'],
  [/Draft: replace/i, 'the draft driver bio ("Draft: replace ...")'],
  [/Placeholder bio/i, 'a placeholder driver bio'],
  [/name: 'Your driver'/, 'a placeholder driver name'],
]) if (re.test(config)) blockers.push(`config.ts contains ${why}`);

// 3. Credentials required before taking paid passengers.
const status = (key) => config.match(new RegExp(`key: '${key}',[^}]*status: '([a-z]+)'`))?.[1];
for (const key of ['adot', 'auto', 'tpt']) {
  if (status(key) !== 'held') blockers.push(`credential "${key}" is not marked held in config.ts`);
}
if (status('gl') !== 'held') warnings.push('general liability insurance ("gl") is not marked held');
const rd = config.match(/readiness: \{([\s\S]*?)\}/);
if (rd) for (const m of rd[1].matchAll(/(\w+): (true|false)/g)) if (m[2] === 'false') blockers.push(`readiness.${m[1]} is not done (see config.ts)`);
if (/verified: false/.test(config)) warnings.push("vehicle facts not yet checked against the actual car: seats (7 with captain's chairs), features list, luggage space (vehicle.verified)");

// 4. Legal drafts and review notes.
for (const f of walk('src/pages/legal')) {
  const s = read(f);
  if (/^draft:\s*true/m.test(s)) blockers.push(`${relative(root, join(root, f))} is still an unreviewed draft (draft: true)`);
  if (/Note for review/i.test(s)) blockers.push(`${f} still contains an internal "Note for review"`);
}

// 5. Content markers anywhere in src.
for (const f of walk('src')) {
  const s = read(f);
  if (/\bTODO\b|PLACEHOLDER(?!S)/.test(s)) blockers.push(`${f} contains TODO or PLACEHOLDER`);
  if (/goes here\./.test(s)) warnings.push(`${f}: a photo placeholder ("goes here") remains`);
}

// 6. Things that are fine to launch with, but worth knowing.
if (/show: false/.test(config.match(/pricing: \{([\s\S]*?)\}/)?.[1] || '')) {
  notes.push('prices are hidden (pricing.show: false); every destination says "Text for a quote"');
}
if (status('fmcsa') !== 'held') {
  const interstate = walk('src/content/destinations').filter((f) => /^interstate:\s*true/m.test(read(f)));
  if (interstate.length) notes.push(`interstate destinations stay "coming soon" until fmcsa is held: ${interstate.map((f) => f.split('/').pop().replace('.md', '')).join(', ')}`);
}

const launched = /launched: true/.test(config);
const line = (s) => console.log('  - ' + s);
console.log('\nThree Tickets to Adventure — launch check\n');
if (blockers.length) { console.log(`BLOCKERS (${blockers.length})`); blockers.forEach(line); }
if (warnings.length) { console.log(`\nWARNINGS (${warnings.length})`); [...new Set(warnings)].forEach(line); }
if (notes.length) { console.log(`\nNOTES`); notes.forEach(line); }
if (!blockers.length) console.log('\nNo blockers. Set `launched: true` in src/config.ts, rebuild and deploy.');
if (launched && blockers.length) console.log('\n!! launched is true but blockers remain. Set it back to false.');
console.log('');
process.exit(blockers.length ? 1 : 0);
