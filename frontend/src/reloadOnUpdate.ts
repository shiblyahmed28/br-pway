const KEY = 'br-reloaded-at';
const PAUSE = 60_000; // a second failure within a minute is not an update: then the error page is right

/** After an update the files of the old version are gone, so a page that was still open cannot load its next part
 *  (BUG-216). Loading the whole page again brings the new version. */
export function reloadOnUpdate(reload: () => void = () => window.location.reload()): () => void {
  const onFailure = () => {
    try {
      if (!navigator.onLine) return; // no connection: loading again would lose the page too
      if (Date.now() - Number(sessionStorage.getItem(KEY) ?? 0) < PAUSE) return;
      sessionStorage.setItem(KEY, String(Date.now()));
    } catch {
      return; // without a memory it could go on for ever
    }
    reload();
  };
  window.addEventListener('vite:preloadError', onFailure);
  return () => window.removeEventListener('vite:preloadError', onFailure);
}
