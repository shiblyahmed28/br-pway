import { describe, expect, it } from 'vitest';
import { PUBLIC_ROUTES } from '@/routes/router';

describe('the public set-password routes (UPSTREAM-002)', () => {
  it('are mounted outside the signed-in shell, with and without the token', () => {
    expect(PUBLIC_ROUTES.map((r) => r.path)).toEqual([
      '/m/start', // the front door of the phone app (9.1): a sign-in button, no data
      '/br/set-password',
      '/br/set-password/:token',
    ]);
  });
});
