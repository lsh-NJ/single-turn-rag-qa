import type { ThemeConfig } from 'antd'
import { theme as antdTheme } from 'antd'

import { layout, primitive, semantic } from './tokens'

const fontUi =
  "'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', 'Segoe UI', sans-serif"
const fontMono =
  "'JetBrains Mono', 'SFMono-Regular', Menlo, Consolas, 'Liberation Mono', monospace"

/**
 * Ant Design 主题集中管理。
 * 业务组件不写 raw hex，全部通过这里和后端一致的设计令牌控制。
 */
export const appTheme: ThemeConfig = {
  algorithm: antdTheme.darkAlgorithm,
  token: {
    colorPrimary: semantic.primary,
    colorInfo: semantic.primary,
    colorSuccess: semantic.success,
    colorWarning: semantic.warning,
    colorError: semantic.error,
    colorBgLayout: semantic.bgApp,
    colorBgContainer: semantic.bgPanel,
    colorBgElevated: semantic.bgElevated,
    colorBorder: semantic.border,
    colorBorderSecondary: semantic.border,
    colorText: semantic.text,
    colorTextSecondary: semantic.textSecondary,
    colorTextTertiary: semantic.textSecondary,
    colorTextPlaceholder: primitive.slate400,
    colorLink: semantic.primary,
    colorLinkHover: primitive.blue600,
    borderRadius: 2,
    borderRadiusLG: 4,
    borderRadiusSM: 2,
    fontFamily: fontUi,
    fontSize: 14,
    controlHeight: 36,
    controlHeightLG: 44,
    wireframe: false,
    motionDurationFast: '0.12s',
    motionDurationMid: '0.16s',
    boxShadow: 'none',
    boxShadowSecondary: 'none',
  },
  components: {
    Layout: {
      headerBg: semantic.bgApp,
      headerHeight: layout.topbarHeight,
      headerPadding: '0 16px',
      siderBg: semantic.bgPanel,
      bodyBg: semantic.bgApp,
      footerBg: semantic.bgApp,
    },
    Menu: {
      darkItemBg: semantic.bgPanel,
      darkSubMenuItemBg: semantic.bgPanel,
      darkItemSelectedBg: semantic.bgHover,
      darkItemSelectedColor: semantic.primary,
      darkItemColor: semantic.textSecondary,
      darkItemHoverBg: semantic.bgHover,
      darkItemHoverColor: semantic.text,
      itemBorderRadius: 0,
      itemMarginInline: 0,
      itemHeight: 44,
    },
    Table: {
      headerBg: semantic.bgElevated,
      headerColor: semantic.textSecondary,
      rowHoverBg: semantic.bgHover,
      borderColor: semantic.border,
      headerSplitColor: 'transparent',
      cellPaddingBlock: 8,
      cellPaddingInline: 12,
      fontSize: 13,
    },
    Card: {
      colorBgContainer: semantic.bgPanel,
      colorBorderSecondary: semantic.border,
      borderRadiusLG: 4,
      paddingLG: 20,
    },
    Button: {
      primaryShadow: `2px 2px 0 ${primitive.blue600}`,
      defaultShadow: 'none',
      dangerShadow: `2px 2px 0 ${primitive.red500}`,
      fontWeight: 600,
    },
    Input: {
      colorBgContainer: semantic.bgElevated,
      activeBorderColor: semantic.primary,
      hoverBorderColor: semantic.borderStrong,
      activeShadow: 'none',
    },
    Select: {
      colorBgContainer: semantic.bgElevated,
      optionSelectedBg: semantic.bgHover,
    },
    Tag: {
      defaultBg: 'transparent',
      defaultColor: semantic.textSecondary,
    },
    Progress: {
      defaultColor: semantic.primary,
      remainingColor: semantic.bgHover,
    },
    Modal: {
      contentBg: semantic.bgPanel,
      headerBg: semantic.bgPanel,
    },
    Segmented: {
      itemSelectedBg: semantic.primary,
      itemSelectedColor: semantic.textOnPrimary,
      itemColor: semantic.textSecondary,
      trackBg: semantic.bgElevated,
    },
    Descriptions: {
      labelBg: semantic.bgElevated,
      titleColor: semantic.text,
    },
    Alert: {
      colorInfoBg: semantic.bgElevated,
      colorErrorBg: semantic.bgElevated,
      colorWarningBg: semantic.bgElevated,
      colorSuccessBg: semantic.bgElevated,
    },
    Empty: {
      colorTextDescription: semantic.textSecondary,
    },
  },
}

export { fontMono, fontUi }
