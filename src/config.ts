/**
 * One file drives the name, contact details, vehicle facts, credentials and
 * readiness shown or checked across the whole site. Change facts here, never
 * in pages. Design source of truth: the printed flyer (docs/flyer.png).
 *
 * Anything listed in PLACEHOLDERS is invented or unconfirmed. `npm run
 * check:launch` fails until every entry is replaced and removed from the list.
 */

export type CredentialStatus = 'held' | 'applied' | 'pending';

export const site = {
  name: 'Three Tickets to Adventure',
  shortName: 'Three Tickets',
  legalName: 'Three Tickets to Adventure LLC',
  // Words from the flyer.
  headline: 'Let us take you on an adventure, big or small!',
  tagline: 'Comfortable, private transportation in Northern Arizona and beyond.',
  callToAction: 'Text or email to arrange your trip.',
  url: 'https://threetickets.com',
  // false = preview: every page is noindex, robots.txt blocks crawlers and a
  // preview banner shows. Flip to true only when `npm run check:launch` passes.
  launched: false,
  base: { city: 'Flagstaff', state: 'AZ', county: 'Coconino County', lat: 35.1983, lon: -111.6513 },
  timezone: 'America/Phoenix',

  contact: {
    phoneDisplay: '213.285.8521',
    phoneHref: '+12132858521',
    // The flyer says "(text)". Set false to also offer a Call button.
    textOnly: true,
    email: 'info@threetickets.com',
    mailingAddress: 'Flagstaff, Arizona',
    hours: 'Texts answered 7am to 8pm, Arizona time',
  },

  driver: {
    name: 'Konstantin',
    bio: [
      'Konstantin lives in Flagstaff and drives these roads every week, in every season.',
      'Draft: replace with three or four true sentences in his own words (see the Questions for Creators doc).',
    ],
    languages: ['English'],
  },

  trips: {
    maxPassengers: 6,
    minNoticeHours: 24,
    pickupArea: 'Flagstaff and Sedona; anywhere else on request',
  },

  // The flyer's bottom strip, line by line, as destination ids. The last one
  // gets "& more!". Unknown ids fail the build.
  strip: [
    ['grand-canyon', 'meteor-crater', 'monument-valley'],
    ['sedona', 'phoenix', 'las-vegas', 'airport-pickups'],
  ],

  pricing: {
    // Prices stay hidden until the creators confirm them. When true, each
    // destination with `priceFrom` shows "From $X per trip".
    show: false,
    quoteLabel: 'Text for a quote',
  },

  cancellation: {
    freeUntilHours: 72,
    lateRefundPercent: 50,
    noShowRefundPercent: 0,
  },

  vehicle: {
    model: '2021 Toyota Highlander Platinum Hybrid',
    shortModel: 'Highlander Platinum Hybrid',
    color: 'White',
    drive: 'Front-wheel drive',
    seatsTotal: 7,
    // Set true once seats, features and luggage are checked against the car.
    verified: false,
    features: [
      'Leather seats, heated and ventilated up front',
      'Second-row captain\'s chairs',
      'Panoramic glass roof for red rock and night-sky views',
      'Quiet hybrid drive on the long climbs',
      'Phone chargers for every row',
      'Cold water on every trip',
    ],
    wheelchairAccessible: false,
  },

  /**
   * Credentials decide which destinations can be booked. A destination option
   * lists the keys it needs in `requires`; it opens when every one is 'held'.
   * Only 'held' credentials are ever shown publicly. The launch check also
   * requires adot, auto and tpt before the site goes live.
   */
  credentials: [
    { key: 'adot', label: 'ADOT Vehicle for Hire permit', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'auto', label: 'Commercial auto insurance', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'tpt', label: 'Arizona TPT license', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'gl', label: 'General liability insurance', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'fmcsa', label: 'Federal interstate operating authority (USDOT and MC numbers)', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'grca', label: 'Grand Canyon National Park Commercial Use Authorization', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'skyharbor', label: 'Phoenix Sky Harbor ground transportation permit', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'flg-airport', label: 'Flagstaff Pulliam Airport pickup clearance', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'navajo', label: 'Navajo Nation Parks commercial permit', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'nps-flagstaff', label: 'Flagstaff-area national monuments Commercial Use Authorization', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'glen-canyon', label: 'Glen Canyon and Horseshoe Bend commercial access', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'fs-red-rock', label: 'Coconino National Forest trailhead permit (Sedona)', status: 'pending' as CredentialStatus, detail: '' },
    { key: 'cpr', label: 'First aid and CPR certified driver', status: 'pending' as CredentialStatus, detail: '' },
  ],

  /**
   * Real-world readiness. Never shown on the site; the launch check blocks
   * until every item is true. The family's purchase research found four open
   * Toyota recalls on the 2021 Highlander Hybrid Platinum they priced in Mesa
   * (VIN ending 4679): 23V865000 passenger airbag sensor, 26V128000 2nd-row
   * seat recliner, 23V720000 front bumper cover, 24V452000 20-inch accessory
   * tires. Check the actual car's VIN at nhtsa.gov/recalls.
   */
  readiness: {
    domainRegistered: false,
    emailWorking: false,
    recallsCompleted: false,
    brakeTireInspection: false,
    driverBackgroundCheck: false,
    zeroTolerancePolicyAdopted: false,
    firstAidKitAndWater: false,
  },

  social: {
    instagram: '',
    facebook: '',
    googleBusiness: '',
  },
} as const;

/** Dotted paths in `site` that still hold invented or unconfirmed values. */
export const PLACEHOLDERS: string[] = ['driver.bio'];

export const nav = [
  { href: '/destinations/', label: 'Destinations' },
  { href: '/the-car/', label: 'The car' },
  { href: '/about/', label: 'About' },
  { href: '/faq/', label: 'FAQ' },
  { href: '/contact/', label: 'Contact' },
];

export const legalPages = [
  { href: '/legal/terms/', label: 'Trip terms' },
  { href: '/legal/cancellation/', label: 'Cancellation and weather' },
  { href: '/legal/release/', label: 'Release and assumption of risk' },
  { href: '/legal/safety/', label: 'Safety and zero-tolerance policy' },
  { href: '/legal/privacy/', label: 'Privacy' },
  { href: '/legal/accessibility/', label: 'Accessibility' },
];

export type Credential = (typeof site.credentials)[number];
export const credentialKeys = new Set<string>(site.credentials.map((c) => c.key));
export const isHeld = (key: string) => site.credentials.some((c) => c.key === key && c.status === 'held');
export const heldCredentials = () => site.credentials.filter((c) => c.status === 'held');
