import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

/**
 * One Markdown file per destination in src/content/destinations. Required
 * fields fail the build when missing.
 *
 * Availability is never set by hand. Each option lists the credential keys it
 * needs (`requires`, keys from src/config.ts); an option opens when all of
 * them are held, and a destination opens when any option does. Destinations
 * marked `interstate: true` also need the federal `fmcsa` credential.
 */
const destinations = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/destinations' }),
  schema: z.object({
    name: z.string(),
    /** How a guest asks for it in a text: "I'd like <askFor>". Default: "a ride to <name>". */
    askFor: z.string().optional(),
    title: z.string(),
    tagline: z.string(),
    summary: z.string().max(240),
    description: z.string().max(170),
    order: z.number(),
    featured: z.boolean(),
    size: z.enum(['small', 'big']),
    art: z.enum(['canyon', 'canyon-sunset', 'redrock', 'wine', 'night', 'transfer', 'heritage', 'horseshoe', 'crater', 'mittens', 'vegas', 'airport']),
    map: z.object({
      lat: z.number(),
      lon: z.number(),
      label: z.enum(['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw']),
      show: z.boolean().default(true),
    }),
    miles: z.number().int().nonnegative(),
    drive: z.string(),
    tripLength: z.string(),
    rideTypes: z.array(z.enum(['one-way', 'round-trip', 'full-day', 'multi-day', 'airport', 'evening'])).min(1),
    interstate: z.boolean().default(false),
    options: z.array(z.object({ name: z.string(), note: z.string(), requires: z.array(z.string()).default([]) })).min(1),
    launchNote: z.string(),
    priceFrom: z.number().int().positive().optional(),
    months: z.array(z.number().int().min(1).max(12)).min(1),
    seasonNote: z.string(),
    highlights: z.array(z.object({ name: z.string(), note: z.string() })).min(1),
    goodToKnow: z.array(z.string()).min(1),
    faqs: z.array(z.object({ q: z.string(), a: z.string() })).default([]),
  }),
});

export const collections = { destinations };
