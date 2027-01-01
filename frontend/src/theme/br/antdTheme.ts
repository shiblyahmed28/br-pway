import { theme as antdTheme } from 'antd';
import type { ThemeConfig } from 'antd';
import { BR_CONTROL_HEIGHT, BR_FONT_FAMILY, BR_RADIUS, BR_TOKENS as T } from './tokens';

/** Ant Design draws a preset tag with shades 1 (background), 3 (border) and 7 (text) of its colour. It knows each shade
 *  by two names, `gold7` and `gold-7`, and writes both to one CSS variable: the last one wins, so both are set. */
const chip = (name: string, back: string, text: string) =>
  Object.fromEntries(
    [
      [1, back],
      [3, back],
      [7, text],
    ].flatMap(([shade, colour]) => [
      [`${name}${shade}`, colour],
      [`${name}-${shade}`, colour],
    ]),
  );

/** Ant Design made to look like docs/mockup/theme.html: `.btn`, `.f`, `table`, `.tabs`. */
export function brAntdTheme(motion = true): ThemeConfig {
  return {
    cssVar: { key: 'br' },
    hashed: false,
    algorithm: antdTheme.defaultAlgorithm,
    token: {
      motion,
      colorPrimary: T.loco,
      colorPrimaryHover: T.locoD,
      colorPrimaryActive: T.locoD,
      colorPrimaryBg: T.tint,
      colorPrimaryBgHover: T.tint,
      colorSuccess: T.rail,
      colorSuccessBg: T.tint,
      colorSuccessBorder: T.tint,
      colorWarning: T.yel,
      colorWarningBg: T.warnBg,
      colorWarningBorder: T.yel,
      colorWarningText: T.amber,
      colorError: T.red,
      colorErrorBg: T.badBg,
      colorErrorBorder: T.red,
      colorInfo: T.rail,
      colorInfoBg: T.tint,
      colorInfoBorder: T.tint,
      colorLink: T.rail,
      colorLinkHover: T.loco,
      // the names a page may give a tag: blue is good, gold is waiting, red is a problem
      ...chip('green', T.tint, T.rail),
      ...chip('blue', T.tint, T.rail),
      ...chip('purple', T.bg, T.mut),
      ...chip('red', T.badBg, T.badInk),
      ...chip('gold', T.warnBg, T.amber),
      ...chip('orange', T.warnBg, T.amber),
      colorBgLayout: T.bg,
      colorBgContainer: T.white,
      colorBgElevated: T.white,
      colorText: T.ink,
      colorTextSecondary: T.mut,
      colorTextDescription: T.mut,
      colorTextPlaceholder: T.mut,
      colorBorder: T.field,
      colorBorderSecondary: T.ln,
      colorSplit: T.ln2,
      fontFamily: BR_FONT_FAMILY,
      fontSize: 15,
      borderRadius: BR_RADIUS,
      borderRadiusLG: BR_RADIUS,
      borderRadiusSM: BR_RADIUS,
      borderRadiusXS: BR_RADIUS,
      controlHeight: BR_CONTROL_HEIGHT,
      controlHeightSM: 34,
      boxShadow: 'none',
      boxShadowTertiary: 'none',
      // a menu or dialog lies above the page: a line, and the soft edge of the mockup's list of screens
      boxShadowSecondary: `0 0 0 1px ${T.ln}, 0 8px 30px rgba(0, 0, 0, 0.2)`,
      controlOutline: T.yel,
      controlOutlineWidth: 2,
    },
    components: {
      Button: {
        fontWeight: 650,
        defaultBorderColor: T.loco,
        defaultColor: T.loco,
        defaultHoverBg: T.tint,
        defaultHoverColor: T.loco,
        defaultHoverBorderColor: T.loco,
        primaryShadow: 'none',
        defaultShadow: 'none',
        dangerShadow: 'none',
      },
      Card: { borderRadiusLG: 0, colorBorderSecondary: T.ln },
      Table: {
        headerBg: T.white,
        headerColor: T.head,
        headerSplitColor: 'transparent',
        headerBorderRadius: 0,
        borderColor: T.ln2,
        rowHoverBg: T.hover,
        rowSelectedBg: T.tint,
        rowSelectedHoverBg: T.tint,
        cellPaddingBlock: 9,
        cellPaddingInline: 10,
      },
      Tabs: {
        inkBarColor: T.loco,
        itemSelectedColor: T.loco,
        itemHoverColor: T.loco,
        horizontalItemPadding: '10px 16px',
        horizontalItemGutter: 0,
      },
      Switch: { colorPrimary: T.rail, colorPrimaryHover: T.rail },
      Modal: { titleFontSize: 20 },
    },
  };
}
