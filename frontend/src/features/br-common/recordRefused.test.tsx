import { act, screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { Route, Routes } from 'react-router';
import PrDetailPage from '@/features/br-purchase/PrDetailPage';
import TransferDetailPage from '@/features/br-transfer/TransferDetailPage';
import i18n from '@/i18n';
import { renderApp } from '@/test/render';
import { server } from '@/test/server';

const REFUSED = { error: { code: 'not_found', message: 'Not found.', message_en: 'Not found.' } };

// BUG-212: a record of another office left an empty page behind.
describe('a record the server does not show', () => {
  it.each([
    ['transfer', <TransferDetailPage key="t" />],
    ['purchase requisition', <PrDetailPage key="p" />],
  ])('says so on the page of a %s', async (_name, page) => {
    await act(() => i18n.changeLanguage('en'));
    server.use(http.get('*/api/v1/br/*', () => HttpResponse.json(REFUSED, { status: 404 })));
    renderApp(
      <Routes>
        <Route path="/x/:id" element={page} />
      </Routes>,
      '/x/unknown',
    );
    expect(await screen.findByRole('alert')).toHaveTextContent('Not found.');
  });
});
