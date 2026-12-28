import { screen } from '@testing-library/react';
import { renderApp } from '@/test/render';
import { Component as NotFound } from './NotFoundPage';

describe('other pages', () => {
  it('404 page offers a way back', () => {
    renderApp(<NotFound />);
    expect(screen.getByText('Page not found')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /back to the dashboard/i })).toHaveAttribute(
      'href',
      '/',
    );
  });
});
