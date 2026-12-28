/** The login page that brings the person back to `path` afterwards. */
export const loginPath = (path = '/') =>
  path === '/' ? '/login' : `/login?next=${encodeURIComponent(path)}`;

/** Where to go after the login: a page of ours only (`//host` and `/\host` would be another website). */
export function returnTo(search: string): string {
  const next = new URLSearchParams(search).get('next') ?? '/';
  return /^\/(?![/\\])/.test(next) && !next.startsWith('/login') ? next : '/';
}
