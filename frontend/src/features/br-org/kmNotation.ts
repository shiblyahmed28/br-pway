/** Kilometres as railwaymen write them: `298/1` is km 298 plus kilometre post 1 (1/10 km), stored `298.100`
 *  (D-BR-048 (2)). Anything that is not a whole tenth is shown and kept as a plain decimal. */
export function formatKm(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '';
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  const whole = Math.trunc(n);
  const tenths = Math.round((n - whole) * 1000) / 100; // 0.1 km = 1 post
  return Number.isInteger(tenths) && tenths >= 0 && tenths <= 9
    ? `${whole}/${tenths}`
    : n.toFixed(3);
}

/** `298/1` or `298.100` or `298`, in Bangla digits too, to the stored decimal text; blank stays blank; junk comes back unchanged. */
export function parseKm(text: unknown): unknown {
  if (typeof text !== 'string') return text;
  const t = text
    .trim()
    .replace(',', '.')
    .replace(/[০-৯]/g, (d) => String('০১২৩৪৫৬৭৮৯'.indexOf(d)));
  if (t === '') return '';
  const m = /^(\d+)\s*\/\s*(\d)$/.exec(t);
  if (m) return `${m[1]}.${m[2]}00`;
  return /^\d+(\.\d+)?$/.test(t) ? t : text;
}
