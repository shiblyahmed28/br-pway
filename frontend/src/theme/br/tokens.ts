// BR government theme tokens ("br-gov"). Source: docs/mockup/README.md. The only place BR colour values live.
import { cssVariables } from '../tokens';
export const BR_TOKENS = {
  g50: '#EEF8F3',
  g100: '#D7F0E5',
  g700: '#006A4E',
  g800: '#00553D',
  g900: '#00412F',
  red50: '#FDECEE',
  red600: '#D7263D',
  red700: '#B3122B',
  gold600: '#C98A00',
  gold700: '#8F6200',
  gold50: '#FFF6DB',
  blue50: '#EAF1FD',
  blue600: '#1D63D8',
  violet50: '#F1ECFD',
  violet600: '#6D3FD6',
  orange50: '#FEF0E6',
  orange600: '#E0610F',
  // stock category colours (docs/mockup/theme.html DEMO.categories)
  poolImp: '#0F766E',
  poolSar: '#7C3AED',
  poolCon: '#D97706',
  poolPet: '#2563EB',
  poolRlf: '#DC2626',
  ink: '#1C2430',
  muted: '#6B7584',
  bg: '#F3F6F4',
  card: '#FFFFFF',
  line: '#E3E8E5',
  gaugeMetre: '#1F5FAD',
  gaugeDual: '#7A3FD1',
  gaugeBroad: '#D9480F',
} as const;

export const BR_POOL_COLORS = {
  imprest: '#0F766E',
  sa_return: '#7C3AED',
  consumable: '#D97706',
  petty: '#2563EB',
  relief_train: '#DC2626',
} as const;

export const BR_OFFICE_STATUS_COLORS = {
  existing: '#BFE3FA',
  proposed: '#F59E0B',
  piloted: '#D7263D',
} as const;

/** Organogram drawing colours that are not office-level data (the level and status colours come from the API and above). */
export const BR_ORG_COLORS = {
  link: '#5B6573',
  inactive: '#D5D9DD',
  onDark: '#FFFFFF',
  onLight: '#1C2430',
} as const;

export const BR_RADIUS = 12;
export const BR_RADIUS_SM = 8;
export const BR_FONT_SIZE = { default: 15, min: 13, max: 19 } as const;
export const BR_CONTROL_HEIGHT = 44;
export const BR_CONTROL_HEIGHT_MAIN = 48;
export const BR_FONT_FAMILY =
  "'Hind Siliguri', 'Noto Sans Bengali', system-ui, -apple-system, 'Segoe UI', sans-serif";

/** CSS custom properties set on the shell root, named like the mockup. */
export function brCssVariables(): Record<string, string> {
  const t = BR_TOKENS;
  return {
    '--g-50': t.g50,
    '--g-100': t.g100,
    '--g-700': t.g700,
    '--g-800': t.g800,
    '--g-900': t.g900,
    '--red-600': t.red600,
    '--gold-600': t.gold600,
    '--gold-50': t.gold50,
    '--gold-700': t.gold700,
    '--blue-50': t.blue50,
    '--blue-600': t.blue600,
    '--violet-600': t.violet600,
    '--orange-600': t.orange600,
    '--pool-imp': t.poolImp,
    '--pool-sar': t.poolSar,
    '--pool-con': t.poolCon,
    '--pool-pet': t.poolPet,
    '--pool-rlf': t.poolRlf,
    '--ink': t.ink,
    '--muted': t.muted,
    '--bg': t.bg,
    '--card': t.card,
    '--line': t.line,
    '--org-shadow': 'rgba(0, 0, 0, 0.08)',
    '--org-shadow-hover': 'rgba(0, 0, 0, 0.14)',
    '--radius': `${BR_RADIUS}px`,
    '--radius-sm': `${BR_RADIUS_SM}px`,
  };
}

/** SI's own CSS variable names (`--color-primary`…) filled with BR values, so core pages inside BrShell look BR. */
export function brSiVariables(): Record<string, string> {
  const t = BR_TOKENS;
  const tint = (c: string) => `color-mix(in srgb, ${c} 10%, ${t.card})`;
  const vars = cssVariables({
    primary: t.g700,
    primaryDark: t.g800,
    primarySoft: t.g50,
    secondary: t.red600,
    bg: t.bg,
    surface: t.card,
    surface2: t.g50,
    text: t.ink,
    muted: t.muted,
    border: t.line,
    sidebarBg: t.card,
    sidebarText: t.ink,
    sidebarActive: t.card,
    sidebarActiveBg: t.g700,
    success: t.g700,
    warning: t.gold600,
    danger: t.red600,
    info: t.blue600,
    successSoft: t.g50,
    warningSoft: t.gold50,
    dangerSoft: tint(t.red600),
    infoSoft: tint(t.blue600),
    chart: [t.g700, t.blue600, t.gold600, t.violet600, t.orange600],
  });
  vars['--font-sans'] = BR_FONT_FAMILY;
  return vars;
}

/** Base map colours (docs/prompts/phase-08-02): land, water and neighbouring countries; roads and boundaries use the
 *  theme greys. */
export const BR_MAP_COLORS = {
  land: '#F6F3EA',
  water: '#CFE3EC',
  neighbours: '#E7EBE3',
  road: BR_TOKENS.line,
  roadCase: '#D3D9D5',
  boundary: BR_TOKENS.muted,
  /** Bangladesh itself: a light green fill and a green outline, so the border is easy to see (D-BR-111). */
  bangladesh: BR_TOKENS.g100,
  bangladeshEdge: BR_TOKENS.g700,
} as const;
