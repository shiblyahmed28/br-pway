import { describe, expect, it } from 'vitest';
import { toInput, type FormState } from './direct-out/state';

describe('what the direct stock-out form sends', () => {
  it('takes kilometres as railwaymen write them', () => {
    // the demo script says 298/1 to 301/9; the server takes decimals and refused it
    const form = { kind: 'OFFICE_USE', kmFrom: '298/1', kmTo: '৩০১/৯', lines: [] };
    const { work } = toInput(form as unknown as FormState);
    expect([work.km_from, work.km_to]).toEqual(['298.100', '301.900']);
  });
});
