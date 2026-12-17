import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '@/test/server';
import { renderApp } from '@/test/render';
import { Component as Dashboard } from './DashboardPage';
import { Component as NotFound } from './NotFoundPage';
import { Component as Placeholder } from './PlaceholderPage';

const me = {
  id: '1',
  username: 'alice',
  email: '',
  display_name: '',
  is_active: true,
  is_super_admin: false,
  last_login_at: null,
  profile: { designation: '', phone: '', photo_path: '', org_unit: null },
  preferences: {
    language: 'en',
    theme: 'classic',
    primary_color: '',
    background_color: '',
    text_color: '',
    density: 'comfortable',
    saved_filters: {},
    dashboard_layout_id: '',
  },
  organizations: [],
  permissions: [],
  permissions_organization: null,
};

describe('Dashboard placeholder', () => {
  it('shows loading, then the empty state with the signed-in user', async () => {
    server.use(http.get('*/api/v1/me/', () => HttpResponse.json(me)));
    renderApp(<Dashboard />);
    expect(screen.getByRole('status', { name: 'Loading…' })).toBeInTheDocument();
    expect(await screen.findByText('Welcome, alice')).toBeInTheDocument();
    expect(screen.getByText('Nothing to show yet')).toBeInTheDocument();
  });

  it('shows an error state with retry when the API fails', async () => {
    server.use(
      http.get('*/api/v1/me/', () =>
        HttpResponse.json({ error: { code: 'server_error', message: 'x' } }, { status: 500 }),
      ),
    );
    renderApp(<Dashboard />);
    expect(
      await screen.findByText('Could not load your profile', undefined, { timeout: 5000 }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  });
});

describe('other pages', () => {
  it('404 page offers a way back', () => {
    renderApp(<NotFound />);
    expect(screen.getByText('Page not found')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /back to the dashboard/i })).toHaveAttribute(
      'href',
      '/',
    );
  });

  it('placeholder pages say they are coming', () => {
    renderApp(<Placeholder />, '/stock');
    expect(screen.getByText('Stock enquiry')).toBeInTheDocument();
    expect(screen.getAllByText('Coming soon').length).toBeGreaterThan(0);
  });
});
