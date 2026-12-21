/**
 * 兼容自检与导出的固定配置。
 *
 * 两个仓库（3225 iOS / 3223 安卓）的 fixtures/mini_app 必须逐字节相同，
 * 因此这里不写仓库名：订单号默认 3225，导出 3223 时在自检页切换到 3223，
 * 或直接改 COMPAT_ORDER_ID。
 */

export const COMPAT_SCHEMA = 'clawhunt-compat-device-export/1';

/** 默认订单号（iOS 单 3225）。 */
export const COMPAT_ORDER_ID = 3225;

/** 自检页可切换的订单号。 */
export const ORDER_ID_OPTIONS: number[] = [3225, 3223];

/** 整页截图文件名后缀（与采集管线一致）。 */
export const SCREENSHOT_SUFFIX = '整页';

/** 流畅度判定阈值（fps），低于该值判 fail。 */
export const FLUENCY_MIN_FPS = 30;

/**
 * 流畅度采样时长（ms）。
 * 采集合同要求低配机首页与活动瀑布流的采样时长 ≥ 10 秒（导出 sample_ms ≥ 10000）。
 */
export const FLUENCY_SAMPLE_MS = 10000;

/**
 * 本地存储键：自检结果、字体缩放基线、字体放大档结果。
 * 字体缩放要在「标准字号 → 放大字号 → 恢复标准字号」之间跨小程序重启保留，
 * 所以这三类数据必须落存储，不能只放 globalData。
 */
export const CHECKS_STORAGE_KEY = 'clawhunt_compat_checks';
export const FONT_BASELINE_KEY = 'clawhunt_compat_font_baseline';
export const FONT_SCALE_KEY = 'clawhunt_compat_font_scale';
export const APP_HIDE_KEY = 'clawhunt_compat_app_hide';
export const COMPAT_STORAGE_KEY = 'clawhunt_compat_settings';

/** 12 个被测页面：中文页名 / slug / 路径与矩阵、测试保持一致。 */
export interface CompatPageMeta {
  page: string;
  slug: string;
  path: string;
}

export const COMPAT_PAGES: CompatPageMeta[] = [
  { page: '首页', slug: 'home', path: 'pages/home/index' },
  { page: '资源大厅', slug: 'resources', path: 'pages/resources/index' },
  { page: '资源地图', slug: 'map', path: 'pages/map/index' },
  { page: '发布供需', slug: 'publish', path: 'pages/publish/index' },
  { page: '活动瀑布流', slug: 'events', path: 'pages/events/index' },
  { page: '活动详情与报名', slug: 'event-detail', path: 'pages/event-detail/index' },
  { page: '电子票', slug: 'ticket', path: 'pages/ticket/index' },
  { page: '会员动态', slug: 'feed', path: 'pages/feed/index' },
  { page: '学院', slug: 'academy', path: 'pages/academy/index' },
  { page: '我的', slug: 'mine', path: 'pages/mine/index' },
  { page: '认证', slug: 'verify', path: 'pages/verify/index' },
  { page: '管家对话', slug: 'steward', path: 'pages/steward/index' }
];

export interface DeviceLabelOption {
  label: string;
  name: string;
  platform: 'ios' | 'android';
}

/** 机型档位：iOS 用 se / 13 / 15pm，安卓用 mi / hw / ov / sam。 */
export const DEVICE_LABELS: DeviceLabelOption[] = [
  { label: 'se', name: 'iPhone SE', platform: 'ios' },
  { label: '13', name: 'iPhone 13', platform: 'ios' },
  { label: '15pm', name: 'iPhone 15 Pro Max', platform: 'ios' },
  { label: 'mi', name: '小米', platform: 'android' },
  { label: 'hw', name: '华为 / 荣耀', platform: 'android' },
  { label: 'ov', name: 'OPPO / vivo', platform: 'android' },
  { label: 'sam', name: '三星', platform: 'android' }
];

/** runChecks 固定返回的 13 个检查项键（顺序即导出顺序）。 */
export const CHECK_KEYS = [
  'safe_area',
  'keyboard',
  'pull_down',
  'map_gesture',
  'map_load',
  'share_card',
  'font_scale',
  'back_behavior',
  'fullscreen_gesture',
  'upload',
  'scan_code',
  'subscribe_msg',
  'fluency'
] as const;

export type CheckKey = typeof CHECK_KEYS[number];

export const CHECK_NAMES: Record<CheckKey, string> = {
  safe_area: '安全区',
  keyboard: '键盘遮挡',
  pull_down: '下拉刷新',
  map_gesture: '地图手势',
  map_load: '地图加载',
  share_card: '分享卡片',
  font_scale: '字体缩放',
  back_behavior: '返回键行为',
  fullscreen_gesture: '全面屏手势冲突',
  upload: '图片上传与压缩',
  scan_code: '扫码签到',
  subscribe_msg: '订阅消息授权弹窗',
  fluency: '流畅度'
};
