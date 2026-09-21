/**
 * 设计令牌：三层结构 primitive -> semantic -> component。
 *
 * 这里是前端颜色的唯一事实来源：
 * - `primitive` 只描述“是什么颜色”，不含用途；
 * - `semantic` 把原始色映射到用途，业务组件只能引用语义令牌；
 * - `applyCssVariables` 在应用启动时把语义令牌写入 `:root`，
 *   业务组件通过 `var(--color-*)` 使用，避免在组件里散落 raw hex。
 *
 * Ant Design 需要真实色值来生成色阶，因此 `theme.ts` 也直接引用本文件。
 */

export const primitive = {
  graphite950: '#0B0F14',
  graphite900: '#111827',
  graphite850: '#151C26',
  graphite800: '#1F2937',
  graphite700: '#334155',
  slate400: '#94A3B8',
  slate300: '#CBD5E1',
  gray200: '#E5E7EB',
  gray050: '#F8FAFC',
  blue400: '#38BDF8',
  blue600: '#0284C7',
  blue700: '#0369A1',
  orange500: '#F97316',
  green500: '#22C55E',
  amber500: '#F59E0B',
  red500: '#EF4444',
  red400: '#F87171',
  white: '#FFFFFF',
  black: '#000000',
} as const

export const semantic = {
  bgApp: primitive.graphite950,
  bgPanel: primitive.graphite900,
  bgElevated: primitive.graphite850,
  bgHover: primitive.graphite800,
  border: primitive.graphite800,
  borderStrong: primitive.graphite700,
  text: primitive.gray200,
  textSecondary: primitive.slate400,
  textOnPrimary: '#04141D',
  primary: primitive.blue400,
  primaryStrong: primitive.blue600,
  accent: primitive.orange500,
  success: primitive.green500,
  warning: primitive.amber500,
  error: primitive.red500,
  focusRing: primitive.blue400,
} as const

/** 语义令牌名 -> CSS 变量名。业务组件使用 CSS 变量而非直接 import 颜色。 */
const CSS_VARIABLES: Record<keyof typeof semantic, string> = {
  bgApp: '--color-bg-app',
  bgPanel: '--color-bg-panel',
  bgElevated: '--color-bg-elevated',
  bgHover: '--color-bg-hover',
  border: '--color-border',
  borderStrong: '--color-border-strong',
  text: '--color-text',
  textSecondary: '--color-text-secondary',
  textOnPrimary: '--color-text-on-primary',
  primary: '--color-primary',
  primaryStrong: '--color-primary-strong',
  accent: '--color-accent',
  success: '--color-success',
  warning: '--color-warning',
  error: '--color-error',
  focusRing: '--color-focus-ring',
}

export function applyCssVariables(root: HTMLElement = document.documentElement) {
  for (const [key, cssName] of Object.entries(CSS_VARIABLES)) {
    root.style.setProperty(cssName, semantic[key as keyof typeof semantic])
  }
}

export const layout = {
  topbarHeight: 56,
  sidebarWidth: 216,
  sidebarCollapsedWidth: 64,
  contentMaxWidth: 1280,
  answerMaxWidth: '70ch',
} as const
