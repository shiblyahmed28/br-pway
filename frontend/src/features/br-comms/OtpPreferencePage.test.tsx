import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';
import OtpPreferencePage from './OtpPreferencePage';

beforeEach(() => act(() => i18n.changeLanguage('en')).then(() => undefined));

describe('OtpPreferencePage', () => {
  const pref = (over: object) => ({
    mode: 'user_choice',
    can_choose: true,
    channel: 'email',
    has_email: true,
    has_mobile: true,
    ...over,
  });

  it('lets the person choose when the setting is user_choice and saves it', async () => {
    let saved: unknown;
    server.use(
      http.get('*/api/v1/br/otp/preference/', () => HttpResponse.json(pref({}))),
      http.patch('*/api/v1/br/otp/preference/', async ({ request }) => {
        saved = await request.json();
        return HttpResponse.json(pref({ channel: 'sms' }));
      }),
    );
    renderApp(<OtpPreferencePage />);
    await userEvent.click(await screen.findByLabelText('SMS'));
    await waitFor(() => expect(saved).toEqual({ channel: 'sms' }));
  });

  it('only says how codes are sent when the administrator fixed it', async () => {
    server.use(
      http.get('*/api/v1/br/otp/preference/', () =>
        HttpResponse.json(pref({ mode: 'both', can_choose: false })),
      ),
    );
    renderApp(<OtpPreferencePage />);
    expect(
      await screen.findByText(/set how codes are sent: by e-mail and SMS/),
    ).toBeInTheDocument();
    expect(screen.queryByRole('radio')).toBeNull();
  });
});
