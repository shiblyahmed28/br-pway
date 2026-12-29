import { reloadOnUpdate } from './reloadOnUpdate';

const fail = () => window.dispatchEvent(new Event('vite:preloadError'));

describe('a part of the page that is gone after an update (BUG-216)', () => {
  let stop = () => {};
  beforeEach(() => sessionStorage.clear());
  afterEach(() => {
    stop();
    vi.restoreAllMocks();
  });

  it('loads the page again, once', () => {
    const reload = vi.fn();
    stop = reloadOnUpdate(reload);
    fail();
    fail(); // still failing right after: no endless loop
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('loads again at the next update', () => {
    const reload = vi.fn();
    stop = reloadOnUpdate(reload);
    fail();
    vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 120_000);
    fail();
    expect(reload).toHaveBeenCalledTimes(2);
  });

  it('leaves the page alone without a connection', () => {
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    const reload = vi.fn();
    stop = reloadOnUpdate(reload);
    fail();
    expect(reload).not.toHaveBeenCalled();
  });
});
