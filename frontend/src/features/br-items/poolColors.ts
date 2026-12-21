/** The CSS variable of each stock category colour (set from theme/br/tokens.ts). */
export const POOL_COLOR: Record<string, string> = {
  IMP: 'var(--pool-imp)',
  SAR: 'var(--pool-sar)',
  CON: 'var(--pool-con)',
  PET: 'var(--pool-pet)',
  RLF: 'var(--pool-rlf)',
};
export const POOLS = ['IMP', 'SAR', 'CON', 'PET', 'RLF'] as const;
export const GAUGES = ['MG', 'BG', 'DG', 'NA'] as const;
export const GROUPS = ['RAIL', 'SLPR', 'FISH', 'PNC', 'FAST', 'MISC'] as const;
export const UNITS = ['NOS', 'SET', 'DOZEN', 'LITRE', 'POUND', 'GALLON', 'CUFT', 'FT'] as const;
