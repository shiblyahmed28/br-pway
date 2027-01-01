// The theme of docs/mockup/theme.html (tokens: docs/mockup/README.md). The only place where colour values live.
// The names are those of the mockup; there is no green in the interface.
export const BR_TOKENS = {
  loco: '#0F3B5C',
  locoD: '#0A2A43',
  rail: '#1C6796',
  yel: '#E3A32B',
  yelD: '#C98A14',
  red: '#B5341C',
  ink: '#17212A',
  mut: '#54616C',
  ln: '#CBD2D8',
  ln2: '#E3E7EA',
  bg: '#EFF1F3',
  tint: '#E8F0F5',
  white: '#FFFFFF',
  /** Text of a table head and of small headings. */
  head: '#33404B',
  /** Border of an input. */
  field: '#8996A1',
  hover: '#F5F8FA',
  track: '#E4E8EB',
  /** Text on the blue bar that is not the main text. */
  onLoco: '#C8D8E3',
  locoLine: '#4A7393',
  /** Yellow as text: the yellow of the stripe cannot be read on white. */
  amber: '#8A5A00',
  warnBg: '#FCF1DA',
  warnInk: '#4F3500',
  badBg: '#F9E9E5',
  badInk: '#7A2010',
  /** Charts (docs/KPI.md): issued. Received is `received`, West is `rail`, East is `yelD`. */
  issued: '#4C9FD1',
  received: '#1B5A8E',
  gaugeBroad: '#B5341C',
  gaugeMetre: '#26323B',
  gaugeDual: '#1C6796',
  poolImp: '#0F3B5C',
  poolSar: '#1C6796',
  poolCon: '#C98A14',
  poolPet: '#4C9FD1',
  poolRlf: '#B5341C',
} as const;
export type BrToken = keyof typeof BR_TOKENS;
const T = BR_TOKENS;

/** Every pair of text and background that the theme uses; a test holds each at 4.5:1 or more. */
export const BR_TEXT_PAIRS: readonly (readonly [text: BrToken, background: BrToken])[] = [
  ['ink', 'white'],
  ['ink', 'bg'],
  ['ink', 'tint'],
  ['ink', 'hover'],
  ['ink', 'yel'],
  ['mut', 'white'],
  ['mut', 'bg'],
  ['mut', 'tint'],
  ['mut', 'hover'],
  ['head', 'white'],
  ['loco', 'white'],
  ['loco', 'tint'],
  ['rail', 'white'],
  ['rail', 'bg'],
  ['rail', 'tint'],
  ['red', 'white'],
  ['red', 'bg'],
  ['amber', 'white'],
  ['amber', 'warnBg'],
  ['warnInk', 'warnBg'],
  ['badInk', 'badBg'],
  ['white', 'loco'],
  ['white', 'locoD'],
  ['white', 'rail'],
  ['white', 'red'],
  ['onLoco', 'loco'],
  ['onLoco', 'locoD'],
];

export const BR_CHART_COLORS = [T.rail, T.yelD, T.received, T.issued, T.mut] as const;

export const BR_OFFICE_STATUS_COLORS = {
  live: T.tint,
  proposed: T.yel,
  preparing: T.warnBg,
} as const;

/** Organogram drawing colours that are not office-level data (the level and status colours come from the API and above). */
export const BR_ORG_COLORS = {
  link: T.mut,
  inactive: T.ln,
  onDark: T.white,
  onLight: T.ink,
} as const;
/** The organogram, from the headquarters down to the store: each level a step lighter. */
export const BR_LEVEL_COLORS: readonly string[] = [T.loco, T.rail, T.issued, T.onLoco, T.tint];
export const BR_LEVEL_BANDS: readonly string[] = [T.white, T.hover];

/** Buttons and inputs; sheets have square corners. */
export const BR_RADIUS = 2;
export const BR_FONT_SIZE = { default: 15, min: 13, max: 19 } as const;
export const BR_CONTROL_HEIGHT = 42;
export const BR_FONT_FAMILY = "'Noto Sans Bengali Variable', system-ui, sans-serif";

const kebab = (s: string) =>
  s.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`).replace(/(\d)$/, '$1');

/** CSS custom properties, set once on the document: `--loco`, `--loco-d`, `--warn-bg` … */
export function brCssVariables(): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const [name, value] of Object.entries(T)) vars[`--${kebab(name)}`] = value;
  BR_CHART_COLORS.forEach((c, i) => (vars[`--chart-${i + 1}`] = c));
  vars['--radius'] = `${BR_RADIUS}px`;
  vars['--font'] = BR_FONT_FAMILY;
  vars['--scrim'] = 'rgba(23, 33, 42, 0.45)';
  vars['--tip-shadow'] = 'rgba(0, 0, 0, 0.2)';
  return vars;
}

/** The base map: water and neighbours as in the mockup, the country white with a blue outline. */
export const BR_MAP_COLORS = {
  land: '#F6F3EA',
  water: '#D3DFE6',
  neighbours: T.ln2,
  road: T.ln,
  roadCase: T.ln,
  boundary: T.mut,
  bangladesh: T.white,
  bangladeshEdge: T.loco,
} as const;
