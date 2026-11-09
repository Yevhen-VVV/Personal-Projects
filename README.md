# Three Tickets to Adventure

Website for Three Tickets to Adventure LLC: comfortable, private rides from Flagstaff, Arizona to the Grand Canyon, Sedona, Meteor Crater, Phoenix and beyond, up to 6 passengers per trip. Guests text or email Konstantin to arrange a trip. Designed after the printed flyer (`docs/flyer.png`).

```bash
npm install
npm run dev            # http://localhost:4321
npm run build
npm run audit          # needs: npx playwright install chromium
npm run check:launch   # what still blocks going live
```

- **Continuing in Claude Code?** Open this folder and say: *"Read CLAUDE.md and docs/HANDOFF.md, then work through the handoff."*
- Facts (contact, vehicle, credentials, flyer wording) live in `src/config.ts`.
- Destinations are Markdown files in `src/content/destinations/`; they open by themselves when the permits they need are marked held.
- Content answers from the family: `docs/QUESTIONS-FOR-CREATORS.md` says where each one goes.
- The site stays in preview (noindex, banner) until `launched: true`, which should only happen once `npm run check:launch` passes.
