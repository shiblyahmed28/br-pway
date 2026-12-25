// The outline icons of docs/mockup/mobile.html (24 x 24), as plain paths.
const PATHS = {
  home: 'M3 11l9-7 9 7M5 10v10h14V10M10 20v-6h4v6',
  req: 'M5 3h14v18h-14zM9 8h6M9 12h6M9 16h3',
  bell: 'M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 01-3.4 0',
  users:
    'M5.5 8a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0 -7 0M2 21a7 7 0 0114 0M14.5 9a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0 -5 0M17 14a5 5 0 015 5',
  plus: 'M12 5v14M5 12h14',
  ret: 'M9 14L4 9l5-5M4 9h11a5 5 0 010 10h-3',
  box: 'M21 8l-9-5-9 5 9 5 9-5zM3 8v8l9 5 9-5V8M12 13v8',
  back: 'M15 18l-6-6 6-6',
  search: 'M4 11a7 7 0 1 0 14 0a7 7 0 1 0 -14 0M21 21l-4.3-4.3',
  scan: 'M3 7V5a2 2 0 012-2h2M17 3h2a2 2 0 012 2v2M21 17v2a2 2 0 01-2 2h-2M7 21H5a2 2 0 01-2-2v-2M7 12h10',
  alert: 'M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0M12 8v5M12 16h.01',
  send: 'M22 2L11 13M22 2l-7 20-4-9-9-4z',
  check: 'M20 6L9 17l-5-5',
  clock: 'M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0M12 7v5l3 3',
  swap: 'M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7',
  phone: 'M6 2h12v20h-12zM11 18h2',
  out: 'M12 15V3M7 8l5-5 5 5M4 17v3h16v-3',
  chev: 'M9 6l6 6-6 6',
  cal: 'M3 5h18v16h-18zM16 3v4M8 3v4M3 10h18',
  lock: 'M4 11h16v10h-16zM8 11V7a4 4 0 018 0v4',
  map: 'M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14',
} as const;

export type MIconName = keyof typeof PATHS;

export function MIcon({ name, size = 20 }: { name: MIconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
