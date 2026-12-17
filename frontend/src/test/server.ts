import { setupServer } from 'msw/node';

/** MSW server shared by the unit tests. Handlers are added per test; unhandled requests fail the test. */
export const server = setupServer();
