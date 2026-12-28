// The server makes the name of a store (backend/apps/br_org/naming.py). No screen puts the prefix before a name itself.
const sources = import.meta.glob<string>('/src/**/*.{ts,tsx}', {
  query: '?raw',
  import: 'default',
  eager: true,
});

it('no screen builds the name of a store', () => {
  const files = Object.entries(sources).filter(([path]) => !path.includes('.test.'));
  expect(files.length).toBeGreaterThan(200);
  const builds = /SSAE\/WAY[-/ ]?(\$\{|\{|['"`]\s*\+)/;
  expect(files.filter(([, text]) => builds.test(text)).map(([path]) => path)).toEqual([]);
});
