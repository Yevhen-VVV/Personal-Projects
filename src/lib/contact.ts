import { site } from '../config';

/**
 * Text-message link that works on iPhone and Android. The `?&body=` form is
 * read correctly by both.
 */
export function smsHref(body?: string): string {
  const base = `sms:${site.contact.phoneHref}`;
  return body ? `${base}?&body=${encodeURIComponent(body)}` : base;
}

export function mailtoHref(subject?: string, body?: string): string {
  const q = new URLSearchParams();
  if (subject) q.set('subject', subject);
  if (body) q.set('body', body);
  const qs = q.toString().replace(/\+/g, '%20');
  return `mailto:${site.contact.email}${qs ? `?${qs}` : ''}`;
}

export const telHref = () => `tel:${site.contact.phoneHref}`;

/** A friendly first text, with blanks for the guest to fill in. */
export const textAbout = (name?: string, askFor?: string) =>
  name
    ? `Hi ${site.driver.name}, I'd like ${askFor ?? `a ride to ${name}`}. Date: , passengers: , pickup: `
    : `Hi ${site.driver.name}, I'd like to arrange a trip. Where to: , date: , passengers: , pickup: `;

export const askWhenOpen = (name: string) =>
  `Hi ${site.driver.name}, please tell me when you open bookings for ${name}. My dates: , passengers: `;
