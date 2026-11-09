# Questions for Creators: where each answer goes

The questions live in the shared doc **Three Tickets: Questions for Creators**
(https://claude.ai/artifact/LJfTu8g3kPS1k8g6154hGp). The family types answers into its
Answer column. This file tells you, Claude Code, where each answer changes the site.

How to use it: read the doc (or ask the user to paste the answers), then for every answered
row make the change listed here, run `npm run build && npm run audit`, and commit. A blank
answer means "keep the default"; the site already works with every default.

Rules that still apply to every answer: change facts in `src/config.ts` or the destination
Markdown, never hard-code them in pages; never show a credential that is not `held`; never
invent reviews, numbers or photos.

## From the flyer

| Question | Default now | Where to change |
| --- | --- | --- |
| Logo | Badge cut from the flyer (`public/brand/`) | Replace `logo.png`/`.webp` (full logo, 265×280 now), `badge.png`/`.webp` (round part only), `icon-32.png`, `icon-180.png`. Keep the file names. Then `node scripts/make-og.mjs` |
| Colors | Flyer teal, cream, navy, sun yellow | Tokens at the top of `src/styles/global.css`. Keep text on teal at `--teal-deep` or darker (contrast) |
| Headline | "Let us take you on an adventure, big or small!" | `site.headline` |
| Line under it | Flyer wording | `site.tagline`, `site.callToAction` |
| Konstantin named | Yes, as the driver | `site.driver.name` |
| Phone (text) | 213.285.8521, text only | `site.contact.phoneDisplay`, `phoneHref` (E.164), `textOnly` (false adds a call link) |
| Email and web | info@threetickets.com, threetickets.com | `site.contact.email`, `site.url` **and** `site` in `astro.config.mjs` |
| Destinations on the flyer | 6 + airport pickups | `featured: true` in `src/content/destinations/*.md`; the strip order is `site.strip` |
| Up to 6 passengers | 6 | `site.trips.maxPassengers` |
| Car photo | Cut from the flyer | Replace `public/brand/car-round.png`/`.webp` (a square crop, circle applied by CSS is fine) |

## Before launch

| Question | Default now | Where to change |
| --- | --- | --- |
| Domain bought? | Not confirmed | `site.readiness.domainRegistered = true` once bought. If a different domain: `site.url`, `astro.config.mjs`, `site.contact.email`, `scripts/make-og.mjs` text, then rerun it |
| Las Vegas and Monument Valley | Shown as "Coming soon" (interstate) | Apply for FMCSA authority → set credential `fmcsa` to `held` with the MC number in `detail`. Drop them → delete `las-vegas.md`, `monument-valley.md`, remove their ids from `site.strip`, remove the LAS option in `airport-pickups.md` |
| Phone hours | Texts 7am to 8pm, Arizona time | `site.contact.hours` |
| Who reads email | Forward to Gmail (Cloudflare Email Routing) | `site.readiness.emailWorking = true` once a test email arrives |
| Prices on the site? | Hidden, "Text for a quote" | `site.pricing.show = true` and `priceFrom` (whole dollars, per car) in each destination file |
| ADOT permit, auto insurance, TPT | Pending | Credentials `adot`, `auto`, `tpt` → `held`, permit or policy numbers in `detail`. All three are required before `launched: true` |
| Grand Canyon permit | Pending | Credential `grca` → `held` when issued |
| Airport pickups | All three airports "Coming soon" | Credentials `flg-airport`, `skyharbor`, `fmcsa`. An airport they will not serve → delete its option in `airport-pickups.md` |

## Destinations and trip types

| Question | Default now | Where to change |
| --- | --- | --- |
| Six destinations on the home page | The flyer's six + airport pickups | `featured` and `order` in each destination file; `size: small | big` decides the home page group |
| "And more" | Wine and Jerome, Lowell, Page, Sunset Crater | Add or delete files in `src/content/destinations/` (schema in `src/content.config.ts`). A new file needs `map.lat`/`lon`; set `map.show: false` for places too close to Flagstaff to draw |
| Ways to ride | All four | `rideTypes` per destination |
| Pricing model | Quoted each time | FAQ "How much does a trip cost?" in `src/pages/faq.astro`; `site.pricing` |
| Where trips start | Flagstaff and Sedona; anywhere else on request | `site.trips.pickupArea` |
| Narrates or mainly drives | "A local who knows the roads", not a guided tour | Copy only. If he narrates, the Grand Canyon permit type changes (Guided Interpretive Tours) |
| Name story | Not explained | Add a short section to `src/pages/about.astro` with the family's words |

## Konstantin and the car

| Question | Default now | Where to change |
| --- | --- | --- |
| Bio (3 or 4 true sentences) | Draft placeholder | `site.driver.bio`, then remove `'driver.bio'` from `PLACEHOLDERS` |
| Languages | English | `site.driver.languages` (not shown yet; add to About if more than English) |
| Photo of Konstantin | Logo stands in, caption "goes here" | Put the photo in `public/brand/`, swap the figure in `src/pages/about.astro`, remove the caption |
| Is the car photo his real car? | Described as his car | If not: change the alt text in `src/pages/index.astro` and `src/pages/the-car.astro`, or replace the photo |
| Seats | 7 (6 passengers + driver) | `site.vehicle.seatsTotal`, `site.trips.maxPassengers`, `src/components/SeatPlan.astro` |
| Luggage | Carry-ons only with 5 or 6 | FAQ "How much luggage fits?", `the-car.astro`, the bag notes in destination files |
| Child seats | Families bring their own | FAQ "Can we bring children?", `the-car.astro` |
| Pets | Service animals only | FAQ "Can we bring a pet?" |
| On board | Water and phone chargers | `site.vehicle.features` |
| Driving experience | Nothing claimed | Only with a true number from the family; never name Uber |
| Car facts checked | Not yet | `site.vehicle.verified = true` after checking features against the real car |

## Booking, payment and policies

| Question | Default now | Where to change |
| --- | --- | --- |
| Notice needed | 24 hours | `site.trips.minNoticeHours` (the planner's earliest date follows it) |
| Earliest and latest pickup | Any time, by arrangement | FAQ "How early or late can you pick up?" |
| How guests pay | Card link after confirming | FAQ "How do I pay?", `src/pages/legal/terms.md`. Never add card fields to this site |
| Deposit | None | Not on the site; add to terms and FAQ if they want one |
| Cancellation | Free to 72 h, 50% after, no-show 0% | `site.cancellation` and the table in `src/pages/legal/cancellation.md` |
| Weather | Full refund or new date | `src/pages/legal/cancellation.md` |
| Tips | Not mentioned | Leave out unless asked |
| Attorney review | Drafts | After review, set `draft: false` in each `src/pages/legal/*.md` and delete the "Note for review" in `release.md` |
| Reviews | Google first | `site.social.googleBusiness` once the profile exists; show only real reviews, with permission |

## Files and photos

| File | Goes to |
| --- | --- |
| Original logo (PNG ≥ 1,000 px, or SVG/PDF) | `public/brand/` as above, then `node scripts/make-og.mjs` |
| Flyer source (Canva link) | Keep in `docs/` for reference |
| Full-size car photo | `public/brand/car-round.*` |
| Photo of Konstantin | About page |
| His destination photos | Replace `<Landscape>` on cards and destination pages (keep `alt` text true to the photo) |
| Guest reviews with written permission | A reviews section; never invented |
