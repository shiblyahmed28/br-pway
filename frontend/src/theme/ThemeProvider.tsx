import { ConfigProvider } from 'antd';
import bnBD from 'antd/locale/bn_BD';
import enGB from 'antd/locale/en_GB';
import { useLayoutEffect, useMemo } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { brAntdTheme } from './br/antdTheme';
import { brCssVariables } from './br/tokens';

/** The one theme of the system (docs/mockup/theme.html): its colours as CSS variables, and Ant Design in the same look. */
export function ThemeProvider({ children }: { children: ReactNode }) {
  const { i18n } = useTranslation();
  useLayoutEffect(() => {
    for (const [name, value] of Object.entries(brCssVariables()))
      document.documentElement.style.setProperty(name, value);
  }, []);
  // dialogs and menus appear at once for a person whose browser asks for less motion
  const theme = useMemo(
    () => brAntdTheme(!window.matchMedia('(prefers-reduced-motion: reduce)').matches),
    [],
  );
  return (
    <ConfigProvider theme={theme} locale={i18n.language === 'bn' ? bnBD : enGB}>
      {children}
    </ConfigProvider>
  );
}
