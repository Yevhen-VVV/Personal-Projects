# Three Tickets to Adventure — website

Site for **Three Tickets to Adventure LLC**: comfortable, private rides from Flagstaff, Arizona to the Grand Canyon, Sedona, Meteor Crater, Phoenix and beyond, up to 6 passengers per trip, in a 2021 Toyota Highlander Platinum Hybrid. The driver is **Konstantin**; guests arrange trips **by text or email** (213.285.8521, info@threetickets.com). Domain: **threetickets.com**. Static Astro 5 site. The person you are working with is Konstantin's son.

**Start every session by reading `docs/HANDOFF.md`** and continuing from the first unchecked task. Work autonomously; batch every question for the user into one message (see "Asking the user" in HANDOFF). The family answers content questions in a shared doc; `docs/QUESTIONS-FOR-CREATORS.md` maps each answer to the file it changes.

## Design source

The printed flyer, `docs/flyer.png`. Teal panels, cream ground, navy type, Montserrat in tracked capitals for headings, a map with dashed red routes out of Flagstaff, the round car photo, and the bottom strip of destination names. Tokens are at the top of `src/styles/global.css`. Sun yellow (`.btn-text`) is reserved for the one main action: texting Konstantin.

## Commands

```bash
npm install
npm run dev            # http://localhost:4321
npm run build          # must pass; destination rules are enforced at build time
npm run audit          # every page × 5 widths: overflow, links, titles, alt text, duplicate ids; screenshots in audit/
npm run check:launch   # go-live gate; exits 1 while anything blocks launch
npm run og             # re-render public/brand/og.jpg (link preview image)
```

`npm run audit` and `npm run og` need Chromium: `npx playwright install chromium` once (or set `CHROMIUM_PATH`).

## Where things live

- `src/config.ts`: name, flyer wording, contact, driver, trips (max passengers, notice), pricing switch, cancellation, vehicle facts, credentials, readiness, the flyer strip. Change facts here, never hard-code them in pages.
- `src/content/destinations/*.md`: one file per destination; schema in `src/content.config.ts`. Each option lists the credentials it `requires`.
- `src/lib/destinations.ts`: `getDestinations()` computes availability from credentials and fails the build on unknown keys. Every page must load destinations through it.
- `src/lib/contact.ts`: `smsHref`, `mailtoHref`, message templates. Every text or email link goes through it.
- `src/pages/plan.astro`: the trip planner. It writes a message in the browser and hands it to the guest's own messages or email app; nothing is sent to a server.
- `src/components/DestinationMap.astro`: the flyer-style map, drawn from real coordinates; numbered markers plus a list on phones.
- `src/pages/legal/*.md`: legal drafts, `draft: true` until an Arizona attorney reviews them.
- `scripts/prelaunch-check.mjs`, `scripts/audit.mjs`: the two gates. `scripts/make-og.mjs`: the link preview image.

## Hard rules (do not break, even if asked casually; confirm with the user first)

1. **Availability is computed, never hand-set.** A destination or option opens only when every credential it needs is `held`. Never mark a credential `held` unless the user confirms it was issued.
2. **Never show a permit, license or insurance that is not held.** Credentials render only when `status: 'held'`.
3. **Interstate trips stay "coming soon" until `fmcsa` is held** (USDOT and MC numbers, $1.5M insurance). Las Vegas, Monument Valley (its visitor center is in Utah) and Las Vegas airport runs are interstate. Mark any new out-of-state destination `interstate: true`.
4. **No invented reviews, testimonials, ratings, guest counts, experience claims or photos presented as real.** Illustrated landscapes are fine until real photos arrive.
5. **Prices are hidden** (`pricing.show: false`, "Text for a quote") until the family confirms them. Quotes are per vehicle, Arizona tax included; park fees, tours and tastings are passed on at cost.
6. **Text first.** The primary action on every page is texting Konstantin. Do not add a form that sends guest data to a server without the user's approval.
7. **Card data never touches this site.** Payment is a link sent after a trip is confirmed.
8. **No cookies, no ad pixels, no third-party trackers.** Cookieless analytics only. Self-hosted fonts.
9. **`launched: false` until `npm run check:launch` exits 0.** Preview builds are noindex and block crawlers.
10. Keep copy plain and specific: short sentences, real numbers, no hype words. Mark anything unverified in `PLACEHOLDERS` or `readiness`, never present it as fact.
11. Accessibility: WCAG 2.1 AA. Text on teal sits on `--teal-deep` or darker; the bright flyer teal (`--teal`) carries navy text or decoration only. Keep `npm run audit` clean.

## Before every commit

`npm run build && npm run audit` must pass. Commit in small steps with clear messages.
