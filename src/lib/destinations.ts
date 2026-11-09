import { getCollection, type CollectionEntry } from 'astro:content';
import { site, credentialKeys, isHeld } from '../config';

type Entry = CollectionEntry<'destinations'>;
export type Option = Entry['data']['options'][number] & { open: boolean; needs: string[] };
export type Destination = Entry & { open: boolean; options: Option[] };

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/**
 * All destinations, sorted, with availability computed from the credentials in
 * src/config.ts. Every page loads destinations through this function, so a
 * typo in a credential key fails the build instead of silently opening a trip.
 */
export async function getDestinations(): Promise<Destination[]> {
  const entries = await getCollection('destinations');
  const problems: string[] = [];
  const out = entries.map((e) => {
    const options = e.data.options.map((o) => {
      const needs = [...new Set([...(e.data.interstate ? ['fmcsa'] : []), ...o.requires])];
      for (const k of needs) if (!credentialKeys.has(k)) problems.push(`"${e.id}" option "${o.name}" needs unknown credential "${k}"`);
      return { ...o, needs, open: needs.every(isHeld) };
    });
    return { ...e, options, open: options.some((o) => o.open) } as Destination;
  });
  if (problems.length) throw new Error('Destination content failed validation:\n- ' + problems.join('\n- '));
  return out.sort((a, b) => a.data.order - b.data.order);
}

export const destinationHref = (d: Destination) => `/destinations/${d.id}/`;

export function seasonLabel(months: number[]): string {
  if (months.length === 12) return 'Year-round';
  const s = [...months].sort((a, b) => a - b);
  return `${MONTHS[s[0] - 1]} to ${MONTHS[s[s.length - 1] - 1]}`;
}

export const usd = (n: number) => '$' + n.toLocaleString('en-US');

export const priceLabel = (d: Destination) =>
  site.pricing.show && d.data.priceFrom ? `From ${usd(d.data.priceFrom)}` : site.pricing.quoteLabel;

export const rideTypeLabel: Record<string, string> = {
  'one-way': 'One-way ride',
  'round-trip': 'Round trip, driver waits',
  'full-day': 'Full day with a driver',
  'multi-day': 'Multi-day trip',
  airport: 'Airport pickup or drop-off',
  evening: 'Evening out',
};

export const statusLabel = (d: Destination) => (d.open ? 'Available' : 'Coming soon');
