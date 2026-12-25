import { theme as antdTheme } from 'antd';
import type { ThemeConfig } from 'antd';
import {
  BR_CONTROL_HEIGHT,
  BR_FONT_FAMILY,
  BR_RADIUS,
  BR_RADIUS_SM,
  BR_TOKENS as T,
} from './tokens';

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
      // the preset colours of <Tag>: the mockup's palette, not Ant Design's own
      green: T.g700,
      gold: T.gold600,
      red: T.red600,
      blue: T.blue600,
      purple: T.violet600,
      orange: T.orange600,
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
