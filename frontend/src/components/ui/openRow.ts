import type { HTMLAttributes, KeyboardEvent } from 'react';

/** A table row that opens something: by a click, and by Enter when the keyboard is on it. For `onRow`. */
export function openRow(open: () => void, picked = false): HTMLAttributes<HTMLElement> {
  return {
    className: 'ui-row',
    tabIndex: 0,
    onClick: open,
    onKeyDown: (e: KeyboardEvent) => {
      if (e.key === 'Enter' && e.target === e.currentTarget) open();
    },
    ...(picked ? { 'aria-current': true } : {}),
  };
}
