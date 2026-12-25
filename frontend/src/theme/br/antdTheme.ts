import { theme as antdTheme } from 'antd';
import type { ThemeConfig } from 'antd';
import {
  BR_CONTROL_HEIGHT,
  BR_FONT_FAMILY,
  BR_RADIUS,
  BR_RADIUS_SM,
  BR_TOKENS as T,
} from './tokens';

/** Ant Design draws a preset tag with shades 1 (background), 3 (border) and 7 (text) of its colour. */
const chip = (name: string, back: string, text: string) => ({
  [`${name}1`]: back,
  [`${name}3`]: back,
  [`${name}7`]: text,
});

/** Ant Design theme for `br-gov` (docs/mockup/README.md): primary #006A4E, radius 12/8, Hind Siliguri, 44 px controls. */
export function brAntdTheme(): ThemeConfig {
  return {
    cssVar: { key: 'br' },
    hashed: false,
    algorithm: antdTheme.defaultAlgorithm,
    token: {
      colorPrimary: T.g700,
      colorPrimaryHover: T.g800,
      colorPrimaryBg: T.g50,
      colorSuccess: T.g700,
      colorWarning: T.gold600,
      colorError: T.red600,
      colorInfo: T.blue600,
      // <Tag color="green"> and so on: the chip colours of the mockup (background, border, text)
      ...chip('green', T.g50, T.g700),
      ...chip('red', T.red50, T.red700),
      ...chip('gold', T.gold50, T.gold700),
      ...chip('blue', T.blue50, T.blue600),
      ...chip('purple', T.violet50, T.violet600),
      ...chip('orange', T.orange50, T.orange600),
      colorBgLayout: T.bg,
      colorBgContainer: T.card,
      colorBgElevated: T.card,
      colorText: T.ink,
      colorTextSecondary: T.muted,
      colorBorder: T.line,
      colorSplit: T.line,
      fontFamily: BR_FONT_FAMILY,
      fontSize: 15,
      borderRadius: BR_RADIUS_SM,
      borderRadiusLG: BR_RADIUS,
      controlHeight: BR_CONTROL_HEIGHT,
    },
    components: {
      Layout: { siderBg: T.card, headerBg: T.card, bodyBg: T.bg },
      Table: { headerBg: T.g50 },
    },
  };
}
