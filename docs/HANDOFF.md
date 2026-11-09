# Handoff: finish and launch the Three Tickets to Adventure site

You are Claude Code, continuing a build started in a claude.ai planning chat. The user wants to do as little as possible until the website is ready. Work through the tasks below **in order, without stopping for approval**, ticking each box in this file as you finish it and committing after each task. Only stop when a task needs something only the user can provide; collect those needs and ask once (see "Asking the user").

Background lives in two claude.ai docs: **"Three Tickets to Adventure: Master Plan"** (permits, insurance, pricing, roadmap) and **"Three Tickets: Questions for Creators"** (https://claude.ai/artifact/LJfTu8g3kPS1k8g6154hGp), where the family answers content questions. `docs/QUESTIONS-FOR-CREATORS.md` says where each answer goes.

## What already exists (November 2026 redesign)

- Astro 5 static site modeled on the printed flyer (`docs/flyer.png`): teal, cream and navy, Montserrat, the logo, the round car photo, a flyer-style map and the destination strip.
- 25 pages: home; destinations index with the full map; 11 destination pages; the trip planner (`/plan/`); the car; about; FAQ; contact; hotel concierges; 6 legal drafts; 404; robots.txt; sitemap.xml.
- Destination model with build-time rules: each option lists the credentials it needs; options and destinations open automatically when those credentials are `held`. Interstate destinations also need `fmcsa`.
- Available in the preview: Sedona (town rides), Meteor Crater, Phoenix (Valley rides), wine country and Jerome, Lowell Observatory. Coming soon: Grand Canyon, Monument Valley, Las Vegas, airport pickups, Page and Antelope Canyon, Sunset Crater and Wupatki, Sedona trailheads, Sky Harbor.
- Text-first contact: every page has "Text Konstantin" (an `sms:` link with a pre-filled message). The planner builds a full message and hands it to the guest's messages or email app. Tested in a headless browser.
- `npm run audit` (25 pages × 5 widths, alt text, duplicate ids), `npm run check:launch` (go-live gate), axe-core WCAG 2.1 AA check clean on the main pages.
- Security headers in `public/_headers` (CSP, HSTS, no framing); old preview URLs redirect in `public/_redirects`; link preview image `public/brand/og.jpg`.

## Decisions already made (do not re-ask)

| Topic | Decision |
| --- | --- |
| Brand | The flyer: name, logo, wording, colors, "up to 6 passengers per trip" |
| Domain | threetickets.com (the flyer prints it; purchase still to confirm) |
| Contact | Text 213.285.8521 (text only), email info@threetickets.com |
| Base | Flagstaff, AZ; pickups in Flagstaff and Sedona, anywhere else on request |
| Vehicle | 2021 Toyota Highlander Platinum Hybrid, FWD; 7 seats, 6 passengers |
| Booking | By text or email; Konstantin replies with the plan and one price for the car; payment link after confirming |
| Prices | Hidden until the family confirms them ("Text for a quote") |
| Interstate | Las Vegas and Monument Valley stay on the site as "coming soon" until federal authority is held |
| Hosting | Cloudflare Pages (reads `_headers` and `_redirects`); Cloudflare Registrar for the domain; Cloudflare Email Routing for info@ |
| Analytics | Cookieless only (Cloudflare Web Analytics) |

## Phase 1: code tasks you can finish alone (no accounts needed)

- [ ] **1. Repo hygiene.** This code is on the `claude/three-tickets-site` branch of the public `Personal-Projects` repo. Ask (in the batched question) whether to move it to its own private repo; keep working on this branch until then.
- [ ] **2. CI.** `.github/workflows/ci.yml` runs build, audit and the launch check. Push, confirm it passes, fix anything that fails.
- [ ] **3. Unit tests.** Add Vitest. Move the planner's message building from `src/pages/plan.astro` into `src/lib/plan.ts` (keep behavior identical) and test it; test `smsHref`/`mailtoHref` encoding, `seasonLabel`, and that availability opens only when every needed credential is held (interstate adds `fmcsa`; unknown keys throw). Add `npm test` and run it in CI.
- [ ] **4. Printable driver trip sheet.** `/trip-sheet/[slug]/` per destination (noindex, not in nav, not in the sitemap): stops, drive times, emergency numbers, blank lines for guest details, styled for print.
- [ ] **5. Search pages.** Three short, useful pages linked from the FAQ, each pointing to an available destination: "Phoenix to Flagstaff without a car", "Flagstaff to Sedona without a car", "Flagstaff at night: Lowell Observatory". Plain and factual. Add them to the sitemap.
- [ ] **6. Accessibility pass.** Keyboard-walk every page (menu, map links, planner), check focus order and visible focus. Keep the audit clean.

## Asking the user (one message, then keep going)

When Phase 1 is done, send **one** message with only what is still missing, and continue with anything that does not depend on the answers:

1. Answer what you can in the Questions for Creators doc (link above); I will wire in every answer.
2. Buy **threetickets.com** on Cloudflare Registrar (dash.cloudflare.com → Domain Registration), or tell me which domain you bought.
3. Log in to Cloudflare once from this machine: `npx wrangler login`.
4. Move the code to its own private GitHub repo: yes or no.

## Phase 2: wire in what the user provides

- [ ] **7.** Apply every answer from the Questions doc using `docs/QUESTIONS-FOR-CREATORS.md`; remove each fixed item from `PLACEHOLDERS`.
- [ ] **8.** Deploy a **preview**: `npx wrangler pages project create three-tickets --production-branch main` (first time), then `npm run build && npx wrangler pages deploy dist --project-name three-tickets`. Check that `_headers` and `_redirects` are served, and send the user the preview URL.
- [ ] **9.** Once the domain is on the account: add `threetickets.com` and `www` as custom domains of the Pages project (dashboard), and set up Email Routing so info@threetickets.com forwards to the inbox the family names. Send a test email; set `readiness.domainRegistered` and `readiness.emailWorking`.
- [ ] **10.** Add Cloudflare Web Analytics (cookieless) and extend the CSP for its beacon only.

## Phase 3: launch (blocked on the real world, not on code)

`npm run check:launch` lists what is left. The non-code blockers, for the family:

- ADOT Vehicle for Hire permit; commercial auto insurance with the LLC as named insured; Arizona TPT license. Mark each `held` with its number in `detail`.
- An Arizona attorney reviews the six legal pages; then `draft: false`, and delete the "Note for review" in `release.md`.
- Vehicle readiness in `config.readiness`: open Toyota recalls done (26V128000 2nd-row seat recliner and 23V865000 passenger airbag sensor affect passengers), yearly brake and tire inspection, background check, zero-tolerance policy adopted, first-aid kit and water.
- Real photos: Konstantin with the car for About; the full-size car photo; his own destination photos.

When `npm run check:launch` exits 0: set `launched: true`, build, audit, deploy, submit the sitemap in Google Search Console, and tell the user it is live.

## Phase 4: after launch (as permits arrive)

- Permit issued → set that credential `held` and rebuild; the matching destinations open by themselves. Grand Canyon CUA applications for 2027 close April 30, 2027.
- Federal authority (`fmcsa`) held → Las Vegas, Monument Valley and Las Vegas airport runs open.
- Prices confirmed → `pricing.show: true` and `priceFrom` per destination.
- Then: Google Business Profile in `config.social`, real reviews with permission.

## Definition of done for "website ready"

Deployed on threetickets.com over HTTPS with security headers; `npm run build`, `npm run audit`, `npm test` and `npm run check:launch` all pass; a test text and a test email reach Konstantin; the user has the URL.
