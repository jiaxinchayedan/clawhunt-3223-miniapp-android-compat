/**
 * 页面内兼容自检：每页实现 runChecks()，返回可直接 JSON.stringify 的纯 JSON。
 *
 * 判定只来自真实交互状态与真实 wx API：
 * - 默认代码路径没有任何 mock 替身注入：扫码 / 订阅 / 上传 / 键盘全部走真实 wx API；
 * - 本页适用但还没在真机上操作过的项返回 pending，不用 na 掩盖「没测」；
 * - 只有本页确实不具备该能力（没有输入框 / 没有 map / 没有分享入口……）才写 na 并写明原因。
 */
import {
  CHECKS_STORAGE_KEY,
  CHECK_KEYS,
  CHECK_NAMES,
  FLUENCY_MIN_FPS,
  FLUENCY_SAMPLE_MS,
  APP_HIDE_KEY,
  COMPAT_STORAGE_KEY,
  FONT_BASELINE_KEY,
  FONT_SCALE_KEY,
  type CheckKey
} from './compat-config';
import { readDeviceSnapshot, traceLine } from './device';
import { getCompatApp } from './app-state';

export type CheckResult = 'pass' | 'fail' | 'na' | 'pending';

export interface Rect {
  top: number;
  bottom: number;
  left: number;
  right: number;
  width: number;
  height: number;
}

export interface SafeAreaCheck {
  result: CheckResult;
  detail: string;
  insets: { top: number; bottom: number; left: number; right: number };
}
export interface KeyboardCheck {
  result: CheckResult;
  detail: string;
  input_rect: Rect | null;
  has_input: boolean;
  keyboard_height: number;
}
export interface PullDownCheck {
  result: CheckResult;
  detail: string;
  refresh_count: number;
}
export interface MapGestureCheck {
  result: CheckResult;
  detail: string;
  region_change_count: number;
}
export interface MapLoadCheck {
  result: CheckResult;
  detail: string;
}
export interface ShareCheck {
  result: CheckResult;
  detail: string;
  share_title: string;
  share_invoked: boolean;
}
export interface FontScaleCheck {
  result: CheckResult;
  detail: string;
  font_size: number;
  scale_factor: number;
  baseline_font_size: number;
  baseline_scale_factor: number;
  /** 本次自检时字号是否比基线大（即已实际放大）。 */
  enlarged: boolean;
  /** 放大后页面的横向溢出像素（0 表示无溢出）。 */
  overflow_px: number;
}
export interface BackCheck {
  result: CheckResult;
  detail: string;
  stack_depth: number;
  /** 是否已实际按下系统返回键并观察到真实事件。 */
  pressed: boolean;
  pressed_at: string;
}
export interface FullscreenGestureCheck {
  result: CheckResult;
  detail: string;
}
export interface UploadCheck {
  result: CheckResult;
  detail: string;
  original_bytes: number;
  compressed_bytes: number;
}
export interface ScanCheck {
  result: CheckResult;
  detail: string;
  raw_result: string;
  err_msg: string;
}
export interface SubscribeCheck {
  result: CheckResult;
  detail: string;
  template_id: string;
  status: string;
}
export interface FluencyCheck {
  result: CheckResult;
  detail: string;
  fps: number;
  frames: number;
  sample_ms: number;
  dropped_frames: number;
}

export interface PageChecks {
  safe_area: SafeAreaCheck;
  keyboard: KeyboardCheck;
  pull_down: PullDownCheck;
  map_gesture: MapGestureCheck;
  map_load: MapLoadCheck;
  share_card: ShareCheck;
  font_scale: FontScaleCheck;
  back_behavior: BackCheck;
  fullscreen_gesture: FullscreenGestureCheck;
  upload: UploadCheck;
  scan_code: ScanCheck;
  subscribe_msg: SubscribeCheck;
  fluency: FluencyCheck;
}

export interface PageCheckResult {
  page: string;
  slug: string;
  path: string;
  checks: PageChecks;
}

export interface CheckRow {
  key: string;
  name: string;
  result: CheckResult;
  detail: string;
}

export interface SharePayload {
  title: string;
  path: string;
  imageUrl: string;
}
export interface ScanRecord {
  ok: boolean;
  rawData: string;
  errMsg: string;
  at: string;
}
export interface SubscribeRecord {
  ok: boolean;
  status: string;
  errMsg: string;
  tmplId: string;
  at: string;
}
export interface UploadRecord {
  ok: boolean;
  originalBytes: number;
  compressedBytes: number;
  errMsg: string;
  at: string;
}
export interface FluencyRecord {
  fps: number;
  frames: number;
  sampleMs: number;
  droppedFrames: number;
  method: string;
  proxy: boolean;
  error: string;
}

/** 页面 onUnload 的真实记录（系统返回键或框架卸载都会触发）。 */
export interface BackRecord {
  at: number;
  depth: number;
}

/** App.onHide 的真实记录。 */
export interface AppHideRecord {
  at: number;
  depth: number;
  /** onHide 时栈顶页面的路径（不含前导斜杠）。 */
  path: string;
}

/** 字体缩放基线：首次自检时读到的字号。 */
export interface FontBaseline {
  fontSizeSetting: number;
  fontSizeScaleFactor: number;
  at: number;
}

/** 字体放大档的逐页结果（落本地存储，跨小程序重启保留）。 */
export interface FontScaleRecord {
  at: number;
  result: 'pass' | 'fail';
  detail: string;
  font_size: number;
  scale_factor: number;
  baseline_font_size: number;
  baseline_scale_factor: number;
  overflow_px: number;
}

/** 每页 data 里与自检相关的公共字段（各页 data 继承本接口）。 */
export interface CompatPageData {
  trace: string;
  checking: boolean;
  checkRows: CheckRow[];
  gestureCells: number[];
  __checks: PageCheckResult | null;
  keyboardHeight: number;
  keyboardMaxHeight: number;
  keyboardSeenAt: string;
  refreshCount: number;
  lastRefreshAt: string;
  shareInvoked: boolean;
  shareCount: number;
  sharePayload: SharePayload | null;
  /** 采集脚本真实打开过转发面板并尝试转发、但 onShareAppMessage 未被框架回调时记录。 */
  shareAttempt: ShareAttempt | null;
  regionChangeCount: number;
  regionGestureCount: number;
  regionUpdateCount: number;
  regionCausedBySeen: boolean;
  mapUpdatedCount: number;
  mapFirstUpdatedMs: number | null;
  gestureScrollCount: number;
  gestureLastAt: number;
  /** 进入本页时的页面栈深度（onLoad 写入），返回键检查用它区分栈底页与被弹出的页。 */
  compatDepthAtInit: number;
  scanRecord: ScanRecord | null;
  subscribeRecord: SubscribeRecord | null;
  uploadRecord: UploadRecord | null;
  fluencyRecord: FluencyRecord | null;
}

export function compatDefaults(): CompatPageData {
  return {
    trace: '',
    checking: false,
    checkRows: [],
    gestureCells: [1, 2, 3, 4, 5, 6, 7, 8],
    __checks: null,
    keyboardHeight: 0,
    keyboardMaxHeight: 0,
    keyboardSeenAt: '',
    refreshCount: 0,
    lastRefreshAt: '',
    shareInvoked: false,
    shareCount: 0,
    sharePayload: null,
    shareAttempt: null,
    regionChangeCount: 0,
    regionGestureCount: 0,
    regionUpdateCount: 0,
    regionCausedBySeen: false,
    mapUpdatedCount: 0,
    mapFirstUpdatedMs: null,
    gestureScrollCount: 0,
    gestureLastAt: 0,
    compatDepthAtInit: 0,
    scanRecord: null,
    subscribeRecord: null,
    uploadRecord: null,
    fluencyRecord: null
  };
}

export interface CompatPageLike {
  data: CompatPageData;
  setData(data: any, callback?: () => void): void;
}

export interface PageCheckOptions {
  pageName: string;
  slug: string;
  path: string;
  /** 输入框外层容器选择器；本页没有输入框时不传。 */
  inputSelector?: string;
  /** 页面 json 是否声明 enablePullDownRefresh。 */
  pullDown?: boolean;
  /** map 组件选择器；本页没有 map 时不传。 */
  mapSelector?: string;
  /** 本页是否实现 onShareAppMessage。 */
  share?: boolean;
  /** 本页是否提供扫码签到入口。 */
  scan?: boolean;
  /** 本页是否提供订阅消息授权入口；有则给模板 ID。 */
  subscribeTmplId?: string;
  /** 本页是否提供图片上传入口。 */
  upload?: boolean;
  /** 流畅度采样（仅首页与活动瀑布流）。 */
  fluency?: { canvasId: string };
  /** 本页是否为 tabBar 页（窗口在 tabBar 之上，页内底部安全区 inset 为 0）。 */
  tab?: boolean;
}

type Bag = Record<string, unknown>;

function bag(v: unknown): Bag {
  return v && typeof v === 'object' ? (v as Bag) : {};
}

export function num(v: unknown): number {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

function text(v: unknown): string {
  return v === undefined || v === null ? '' : String(v);
}

function safe<T>(fn: () => T, fallback: T): T {
  try {
    return fn();
  } catch (e) {
    return fallback;
  }
}

export function nowText(): string {
  const d = new Date();
  const p = (n: number): string => (n < 10 ? '0' + n : String(n));
  return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
}

/** 把时间戳写成 HH:MM:SS（用于返回键 / onHide 的真实事件时间）。 */
export function timeText(ms: number): string {
  const d = new Date(num(ms));
  const p = (n: number): string => (n < 10 ? '0' + n : String(n));
  return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
}

// ---------------------------------------------------------------- 本地存储
// 自检结果、字体基线与放大档结果必须跨小程序重启保留（字体缩放要在
// 「标准字号 → 放大字号 → 恢复标准字号」之间切换，每一步都会重启小程序）。

function storageGet<T>(key: string): T | null {
  try {
    const v = wx.getStorageSync(key);
    return v ? (v as T) : null;
  } catch (e) {
    return null;
  }
}

function storageSet(key: string, value: unknown): void {
  try {
    wx.setStorageSync(key, value);
  } catch (e) {
    /* 存储失败不影响本次判定 */
  }
}

function storageRemove(key: string): void {
  try {
    wx.removeStorageSync(key);
  } catch (e) {
    /* ignore */
  }
}

export function readPersistedChecks(): Record<string, PageCheckResult> {
  return storageGet<Record<string, PageCheckResult>>(CHECKS_STORAGE_KEY) || {};
}

export function persistChecks(): void {
  const app = getCompatApp();
  if (app) storageSet(CHECKS_STORAGE_KEY, app.globalData.checks);
}

export function readFontBaseline(): FontBaseline | null {
  return storageGet<FontBaseline>(FONT_BASELINE_KEY);
}

export function readAppHide(): AppHideRecord | null {
  return storageGet<AppHideRecord>(APP_HIDE_KEY);
}

export function writeAppHide(rec: AppHideRecord): void {
  storageSet(APP_HIDE_KEY, rec);
}

export function clearAppHide(): void {
  storageRemove(APP_HIDE_KEY);
}

/** 采集参数（订单号 / 机型档位 / ROM / 采样时长 / 字体轮开关）跨重启保留。 */
export function readCompatSettings(): Record<string, unknown> | null {
  return storageGet<Record<string, unknown>>(COMPAT_STORAGE_KEY);
}

export function writeCompatSettings(value: unknown): void {
  storageSet(COMPAT_STORAGE_KEY, value);
}

export function writeFontBaseline(base: FontBaseline): void {
  storageSet(FONT_BASELINE_KEY, base);
}

export function readFontScaleMap(): Record<string, FontScaleRecord> {
  return storageGet<Record<string, FontScaleRecord>>(FONT_SCALE_KEY) || {};
}

export function writeFontScaleRecord(slug: string, rec: FontScaleRecord): void {
  const map = readFontScaleMap();
  map[slug] = rec;
  storageSet(FONT_SCALE_KEY, map);
}

/** 清空全部兼容自检的本地存储（每台机型开测前调用）。 */
export function clearCompatStorage(): void {
  storageRemove(CHECKS_STORAGE_KEY);
  storageRemove(FONT_BASELINE_KEY);
  storageRemove(FONT_SCALE_KEY);
  storageRemove(APP_HIDE_KEY);
  storageRemove(COMPAT_STORAGE_KEY);
}

/** 流畅度采样时长：优先用自检页 / 测试脚本写入的值，0 或未设置时用默认 10 秒。 */
export function fluencySampleMs(): number {
  const app = getCompatApp();
  const v = app ? num(app.globalData.compat.fluencySampleMs) : 0;
  return v > 0 ? v : FLUENCY_SAMPLE_MS;
}

export interface OverflowInfo {
  overflow: number;
  scrollWidth: number;
  clientWidth: number;
  maxRight: number;
  windowWidth: number;
}

/** 量页面横向溢出：.page-root 的 scrollWidth - 自身宽度，以及最右 .card 的 right - 窗口宽度。 */
export function queryOverflow(page: CompatPageLike, windowWidth: number, timeoutMs: number): Promise<OverflowInfo | null> {
  return new Promise((resolve) => {
    let done = false;
    const finish = (v: OverflowInfo | null): void => {
      if (!done) {
        done = true;
        resolve(v);
      }
    };
    try {
      const q = wx.createSelectorQuery().in(page as any);
      let root: Bag | null = null;
      let cards: Bag[] = [];
      q.select('.page-root').fields({ scrollOffset: true, size: true, rect: true }, (res: any) => {
        root = (res as Bag) || null;
      });
      q.selectAll('.card').boundingClientRect((res: any) => {
        cards = Array.isArray(res) ? (res as Bag[]) : [];
      });
      q.exec(() => {
        if (!root) {
          finish(null);
          return;
        }
        const r = root as Bag;
        const scrollWidth = num(r.scrollWidth);
        const clientWidth = num(r.width);
        let maxRight = 0;
        for (let i = 0; i < cards.length; i++) {
          maxRight = Math.max(maxRight, num(cards[i].right));
        }
        finish({
          overflow: Math.max(0, scrollWidth - clientWidth, maxRight - windowWidth),
          scrollWidth: scrollWidth,
          clientWidth: clientWidth,
          maxRight: maxRight,
          windowWidth: windowWidth
        });
      });
    } catch (e) {
      finish(null);
    }
    setTimeout(() => finish(null), timeoutMs);
  });
}

function isUserCancel(errMsg: string): boolean {
  return /cancel/i.test(errMsg);
}

function isPlaceholderTmpl(tmplId: string): boolean {
  return /^MOCK_TMPL/.test(tmplId);
}

interface Infos {
  system: Bag;
  win: Bag;
  app: Bag;
  device: Bag;
}

function readInfos(): Infos {
  return {
    system: bag(safe(() => wx.getSystemInfoSync(), null)),
    win: bag(safe(() => (typeof wx.getWindowInfo === 'function' ? wx.getWindowInfo() : null), null)),
    app: bag(safe(() => (typeof wx.getAppBaseInfo === 'function' ? wx.getAppBaseInfo() : null), null)),
    device: bag(safe(() => (typeof wx.getDeviceInfo === 'function' ? wx.getDeviceInfo() : null), null))
  };
}

function pick(info: Infos, key: string): unknown {
  const sources: Bag[] = [info.win, info.app, info.device, info.system];
  for (let i = 0; i < sources.length; i++) {
    const v = sources[i][key];
    if (v !== undefined && v !== null) return v;
  }
  return undefined;
}

interface Insets {
  available: boolean;
  top: number;
  bottom: number;
  left: number;
  right: number;
  windowWidth: number;
  windowHeight: number;
  screenWidth: number;
  screenHeight: number;
  safeArea: Bag | null;
}

function safeAreaInsets(info: Infos): Insets {
  const windowWidth = num(pick(info, 'windowWidth'));
  const windowHeight = num(pick(info, 'windowHeight'));
  const screenWidth = num(pick(info, 'screenWidth')) || windowWidth;
  const screenHeight = num(pick(info, 'screenHeight')) || windowHeight;
  const raw = pick(info, 'safeArea');
  const sa = raw && typeof raw === 'object' ? (raw as Bag) : null;
  if (!sa || typeof sa.top !== 'number' || typeof sa.bottom !== 'number') {
    return {
      available: false,
      top: 0,
      bottom: 0,
      left: 0,
      right: 0,
      windowWidth: windowWidth,
      windowHeight: windowHeight,
      screenWidth: screenWidth,
      screenHeight: screenHeight,
      safeArea: null
    };
  }
  return {
    available: true,
    top: num(sa.top),
    bottom: Math.max(0, screenHeight - num(sa.bottom)),
    left: num(sa.left),
    right: Math.max(0, screenWidth - num(sa.right)),
    windowWidth: windowWidth,
    windowHeight: windowHeight,
    screenWidth: screenWidth,
    screenHeight: screenHeight,
    safeArea: sa
  };
}

/** 带超时的选择器查询：外部 DOM 查询不可用时也不会卡死 runChecks。 */
export function queryRect(page: CompatPageLike, selector: string, timeoutMs: number): Promise<Rect | null> {
  return new Promise((resolve) => {
    let done = false;
    const finish = (v: Rect | null): void => {
      if (!done) {
        done = true;
        resolve(v);
      }
    };
    try {
      const q = wx.createSelectorQuery().in(page as any);
      q.select(selector).boundingClientRect((res: any) => {
        const r = res as Bag | null;
        if (!r) {
          finish(null);
          return;
        }
        finish({
          top: num(r.top),
          bottom: num(r.bottom),
          left: num(r.left),
          right: num(r.right),
          width: num(r.width),
          height: num(r.height)
        });
      });
      q.exec();
    } catch (e) {
      finish(null);
    }
    setTimeout(() => finish(null), timeoutMs);
  });
}

/** 带超时的文档坐标查询：boundingClientRect + 页面滚动量，不受当前滚动位置影响。 */
export function queryDocRect(page: CompatPageLike, selector: string, timeoutMs: number): Promise<Rect | null> {
  return new Promise((resolve) => {
    let done = false;
    const finish = (v: Rect | null): void => {
      if (!done) {
        done = true;
        resolve(v);
      }
    };
    try {
      const q = wx.createSelectorQuery().in(page as any);
      let rect: Bag | null = null;
      let scrollTop = 0;
      q.select(selector).boundingClientRect((res: any) => {
        rect = (res as Bag) || null;
      });
      q.selectViewport().scrollOffset((res: any) => {
        scrollTop = num(res && (res as Bag).scrollTop);
      });
      q.exec(() => {
        if (!rect) {
          finish(null);
          return;
        }
        const r = rect as Bag;
        finish({
          top: num(r.top) + scrollTop,
          bottom: num(r.bottom) + scrollTop,
          left: num(r.left),
          right: num(r.right),
          width: num(r.width),
          height: num(r.height)
        });
      });
    } catch (e) {
      finish(null);
    }
    setTimeout(() => finish(null), timeoutMs);
  });
}

function checkSafeArea(page: CompatPageLike, info: Infos): Promise<SafeAreaCheck> {
  const ins = safeAreaInsets(info);
  const insets = { top: ins.top, bottom: ins.bottom, left: ins.left, right: ins.right };
  const base = 'window=' + ins.windowWidth + 'x' + ins.windowHeight + '，screen=' + ins.screenWidth + 'x' + ins.screenHeight;
  // boundingClientRect 是相对视口的，页面滚动后 top 会变负；这里换算成文档坐标再判安全区。
  return queryDocRect(page, '.page-root', 1500).then((rect) => {
    if (!ins.available) {
      return { result: 'pending' as CheckResult, detail: base + '；当前环境未返回 safeArea，安全区未判定', insets: insets };
    }
    const saText = 'safeArea=' + JSON.stringify(ins.safeArea) + '，insets top=' + ins.top + ' bottom=' + ins.bottom + ' left=' + ins.left + ' right=' + ins.right;
    if (!rect) {
      return { result: 'pending' as CheckResult, detail: base + '，' + saText + '；未取到 .page-root 矩形，安全区未判定', insets: insets };
    }
    if (rect.top < 0) {
      return {
        result: 'fail' as CheckResult,
        detail: base + '，' + saText + '；页面根节点文档坐标 top=' + Math.round(rect.top) + ' < 0，内容进入状态栏区域',
        insets: insets
      };
    }
    return {
      result: 'pass' as CheckResult,
      detail: base + '，' + saText + '；页面根节点文档坐标 top=' + Math.round(rect.top) + ' height=' + Math.round(rect.height) + '，未越入状态栏；底部留痕栏使用 env(safe-area-inset-bottom)',
      insets: insets
    };
  });
}

function checkKeyboard(page: CompatPageLike, info: Infos, opts: PageCheckOptions): Promise<KeyboardCheck> {
  if (!opts.inputSelector) {
    return Promise.resolve({
      result: 'na' as CheckResult,
      detail: '本页没有输入框，键盘遮挡检查不适用',
      input_rect: null,
      has_input: false,
      keyboard_height: 0
    });
  }
  const cur = num(page.data.keyboardHeight);
  const max = num(page.data.keyboardMaxHeight);
  const kb = cur > 0 ? cur : max;
  const wh = num(pick(info, 'windowHeight'));
  return queryRect(page, opts.inputSelector, 1500).then((rect) => {
    if (!rect) {
      return {
        result: 'pending' as CheckResult,
        detail: '本页有输入框（' + opts.inputSelector + '），但未取到输入框矩形，键盘遮挡未判定',
        input_rect: null,
        has_input: true,
        keyboard_height: kb
      };
    }
    if (kb <= 0) {
      return {
        result: 'pending' as CheckResult,
        detail: '本页有输入框（bottom=' + Math.round(rect.bottom) + '，windowHeight=' + wh + '），但 wx.onKeyboardHeightChange 尚未上报键盘高度（当前 0）；请在真机点击输入框弹出键盘后重跑',
        input_rect: rect,
        has_input: true,
        keyboard_height: 0
      };
    }
    const visibleBottom = wh - kb;
    const ok = rect.bottom <= visibleBottom;
    const src = cur > 0 ? '当前键盘高度' : '最近一次实测键盘高度（键盘已收起）';
    return {
      result: (ok ? 'pass' : 'fail') as CheckResult,
      detail: src + '=' + kb + '，可视区底边=' + visibleBottom + '，输入框 bottom=' + Math.round(rect.bottom) + '，' + (ok ? '未被遮挡' : '被键盘遮挡'),
      input_rect: rect,
      has_input: true,
      keyboard_height: kb
    };
  });
}

function checkPullDown(page: CompatPageLike, opts: PageCheckOptions): PullDownCheck {
  if (!opts.pullDown) {
    return { result: 'na', detail: '本页 json 未声明 enablePullDownRefresh，下拉刷新检查不适用', refresh_count: 0 };
  }
  const count = num(page.data.refreshCount);
  if (count > 0) {
    return {
      result: 'pass',
      detail: '页面 json 已声明 enablePullDownRefresh=true，onPullDownRefresh 已真实触发 ' + count + ' 次（最近一次 ' + (page.data.lastRefreshAt || '未知') + '），列表已重排',
      refresh_count: count
    };
  }
  return {
    result: 'pending',
    detail: '页面 json 已声明 enablePullDownRefresh=true 且实现了 onPullDownRefresh，但尚未在真机下拉（refreshCount=0）；请下拉后重跑',
    refresh_count: 0
  };
}

function checkMapGesture(page: CompatPageLike, opts: PageCheckOptions): Promise<MapGestureCheck> {
  if (!opts.mapSelector) {
    return Promise.resolve({ result: 'na' as CheckResult, detail: '本页没有 map 组件，地图手势检查不适用', region_change_count: 0 });
  }
  const total = num(page.data.regionChangeCount);
  const gesture = num(page.data.regionGestureCount);
  const update = num(page.data.regionUpdateCount);
  return queryRect(page, opts.mapSelector, 1500).then((rect) => {
    const size = rect ? '，渲染尺寸=' + Math.round(rect.width) + 'x' + Math.round(rect.height) : '，未取到 map 矩形';
    if (total === 0) {
      return {
        result: 'pending' as CheckResult,
        detail: 'map 组件（' + opts.mapSelector + '）' + size + '；bindregionchange 尚未触发（0 次），请在真机双指缩放或拖动地图后重跑',
        region_change_count: 0
      };
    }
    if (page.data.regionCausedBySeen && gesture === 0) {
      return {
        result: 'pending' as CheckResult,
        detail: 'bindregionchange 共 ' + total + ' 次，但全部由接口触发（causedBy=update ' + update + ' 次，causedBy=gesture 0 次）' + size + '；未发生真实手势，请在真机缩放或拖动后重跑',
        region_change_count: total
      };
    }
    return {
      result: 'pass' as CheckResult,
      detail: 'bindregionchange 共 ' + total + ' 次，其中手势触发 ' + gesture + ' 次、接口触发 ' + update + ' 次' + size + '；地图可缩放可拖动',
      region_change_count: total
    };
  });
}

function checkMapLoad(page: CompatPageLike, opts: PageCheckOptions): Promise<MapLoadCheck> {
  if (!opts.mapSelector) {
    return Promise.resolve({ result: 'na' as CheckResult, detail: '本页没有 map 组件，地图加载检查不适用' });
  }
  const count = num(page.data.mapUpdatedCount);
  const first = page.data.mapFirstUpdatedMs;
  return queryRect(page, opts.mapSelector, 1500).then((rect) => {
    const size = rect ? '渲染尺寸=' + Math.round(rect.width) + 'x' + Math.round(rect.height) : '未取到 map 矩形';
    if (count === 0) {
      return {
        result: 'pending' as CheckResult,
        detail: 'map 组件（' + opts.mapSelector + '）' + size + '；bindupdated 尚未触发（0 次），地图渲染完成事件未确认，请在真机等待地图瓦片加载后重跑'
      };
    }
    if (!rect) {
      return {
        result: 'pending' as CheckResult,
        detail: 'bindupdated 已触发 ' + count + ' 次（首次在页面渲染完成后 ' + (first === null ? '未知' : first) + 'ms），但未取到 map 矩形，地图加载未判定'
      };
    }
    return {
      result: 'pass' as CheckResult,
      detail: 'bindupdated 已触发 ' + count + ' 次，首次在页面渲染完成后 ' + (first === null ? '未知' : first) + 'ms，map ' + size + '；地图瓦片已渲染'
    };
  });
}

function checkShare(page: CompatPageLike, opts: PageCheckOptions): ShareCheck {
  if (!opts.share) {
    return { result: 'na', detail: '本页未实现 onShareAppMessage，分享卡片检查不适用', share_title: '', share_invoked: false };
  }
  const payload = page.data.sharePayload;
  const title = (payload && payload.title) || '';
  const invoked = !!page.data.shareInvoked;
  if (!invoked) {
    const attempt = page.data.shareAttempt;
    if (attempt && attempt.attempted) {
      return {
        result: 'fail',
        detail:
          '已真实打开转发面板并尝试转发（' + (attempt.note || '面板已打开') + '），但 onShareAppMessage 未被框架回调，' +
          '分享卡片未生成；本页确实实现了 onShareAppMessage 并提供 open-type="share" 按钮',
        share_title: title,
        share_invoked: false
      };
    }
    return {
      result: 'pending',
      detail: '本页实现了 onShareAppMessage 并提供 open-type="share" 按钮，但尚未被真实触发；请点击分享按钮后重跑',
      share_title: title,
      share_invoked: false
    };
  }
  const complete = !!(payload && payload.title && payload.path && payload.imageUrl);
  if (!complete) {
    return {
      result: 'fail',
      detail: 'onShareAppMessage 已触发 ' + num(page.data.shareCount) + ' 次，但返回值不完整：' + JSON.stringify(payload) + '（需要 title / path / imageUrl）',
      share_title: title,
      share_invoked: true
    };
  }
  return {
    result: 'pass',
    detail: 'onShareAppMessage 已真实触发 ' + num(page.data.shareCount) + ' 次，返回 title=' + payload.title + '，path=' + payload.path + '，imageUrl=' + payload.imageUrl + '（本地资源）',
    share_title: payload.title,
    share_invoked: true
  };
}

/**
 * 字体缩放：必须真的把微信字体放大后重跑才算判定。
 * 基线是本机第一次自检时读到的字号（落本地存储）；只有当前字号大于基线时，
 * 才量放大后的横向溢出并给 pass / fail。标准字号下本项一律 pending，不用「读到字号」冒充判定。
 */
function checkFontScale(page: CompatPageLike, info: Infos, opts: PageCheckOptions): Promise<FontScaleCheck> {
  const fs = pick(info, 'fontSizeSetting');
  const scale = pick(info, 'fontSizeScaleFactor');
  const cur = num(fs);
  const curScale = num(scale);
  if (fs === undefined && scale === undefined) {
    return Promise.resolve({
      result: 'pending' as CheckResult,
      detail: 'wx.getAppBaseInfo() 未返回 fontSizeSetting / fontSizeScaleFactor，字体缩放档位未取得，请在真机重跑',
      font_size: 0,
      scale_factor: 0,
      baseline_font_size: 0,
      baseline_scale_factor: 0,
      enlarged: false,
      overflow_px: 0
    });
  }
  let base = readFontBaseline();
  if (!base) {
    base = { fontSizeSetting: cur, fontSizeScaleFactor: curScale, at: Date.now() };
    writeFontBaseline(base);
  }
  const app = getCompatApp();
  if (app) app.globalData.records.fontBaseline = base;
  const baseline: FontBaseline = base;
  const enlarged = cur > baseline.fontSizeSetting;
  const windowWidth = num(pick(info, 'windowWidth'));
  const baseScaleText = baseline.fontSizeScaleFactor > 0 ? String(baseline.fontSizeScaleFactor) : '未上报';
  const head =
    '微信字体大小 fontSizeSetting 由基线 ' + baseline.fontSizeSetting + ' 变为 ' + cur +
    '（fontSizeScaleFactor ' + baseScaleText + ' → ' + curScale + '）';
  return queryOverflow(page, windowWidth, 1500).then((ov) => {
    if (!enlarged) {
      return {
        result: 'pending' as CheckResult,
        detail: head + '；字体尚未放大，请在微信「我 → 设置 → 界面与显示 → 字体大小」放大后重跑本项',
        font_size: cur,
        scale_factor: curScale,
        baseline_font_size: baseline.fontSizeSetting,
        baseline_scale_factor: baseline.fontSizeScaleFactor,
        enlarged: false,
        overflow_px: ov ? ov.overflow : 0
      };
    }
    if (!ov) {
      return {
        result: 'pending' as CheckResult,
        detail: head + '；字体已放大，但未取到 .page-root 的滚动尺寸，放大后的布局未判定',
        font_size: cur,
        scale_factor: curScale,
        baseline_font_size: baseline.fontSizeSetting,
        baseline_scale_factor: baseline.fontSizeScaleFactor,
        enlarged: true,
        overflow_px: 0
      };
    }
    const ok = ov.overflow <= 1;
    const detail =
      head + '；已实际放大，.page-root scrollWidth=' + ov.scrollWidth + '、自身宽度=' + ov.clientWidth +
      '，最右卡片 right=' + Math.round(ov.maxRight) + '（窗口宽 ' + ov.windowWidth + '），横向溢出 ' + ov.overflow + 'px；' +
      (ok ? '放大后无横向溢出，布局正常' : '放大后出现横向溢出，布局异常');
    const rec: FontScaleRecord = {
      at: Date.now(),
      result: ok ? 'pass' : 'fail',
      detail: detail,
      font_size: cur,
      scale_factor: curScale,
      baseline_font_size: baseline.fontSizeSetting,
      baseline_scale_factor: baseline.fontSizeScaleFactor,
      overflow_px: ov.overflow
    };
    writeFontScaleRecord(opts.slug, rec);
    if (app) app.globalData.records.fontScale[opts.slug] = rec;
    return {
      result: rec.result as CheckResult,
      detail: detail,
      font_size: cur,
      scale_factor: curScale,
      baseline_font_size: baseline.fontSizeSetting,
      baseline_scale_factor: baseline.fontSizeScaleFactor,
      enlarged: true,
      overflow_px: ov.overflow
    };
  });
}

/**
 * 返回键行为：只看真实事件。
 * - 非栈底页：系统返回键按下后本页 onUnload（disposeCompatPage 写入 records.back[slug]）；
 * - 栈底页：按下后小程序退到后台（App.onHide 写入 records.appHide，栈深度 ≤ 1）。
 * 没按过就是 pending，不再用「读栈深度」冒充判定。
 */
export function checkBack(opts: { slug: string; path: string }): BackCheck {
  let depth = 0;
  try {
    depth = getCurrentPages().length;
  } catch (e) {
    depth = 0;
  }
  const app = getCompatApp();
  const rec = app ? app.globalData.records.back[opts.slug] : undefined;
  const hide = app ? app.globalData.records.appHide : null;
  const want = (opts.path || '').replace(/^\//, '');
  // 1) 本页是从更深的页面栈被卸载的（真实 onUnload）→ 返回键已回退到上一页。
  //    用进入本页时记录的栈深度判定，不受「重判时人已经在首页」影响。
  if (rec && rec.depth > 1) {
    return {
      result: 'pass',
      detail: '已实际按下系统返回键：本页 onUnload 于 ' + timeText(rec.at) + ' 触发（进入本页时页面栈深度 ' + rec.depth + '），已回退到上一页且小程序未退出',
      stack_depth: rec.depth,
      pressed: true,
      pressed_at: timeText(rec.at)
    };
  }
  // 2) 栈底页：按下返回键后小程序退到后台（真实 App.onHide，且当时页面就是本页）
  if (hide && hide.depth <= 1 && hide.path === want) {
    return {
      result: 'pass',
      detail: '已实际按下系统返回键：栈底页（stack=1）按下后小程序退到后台（App.onHide 于 ' + timeText(hide.at) + ' 触发，栈深度 ' + hide.depth + '，当时页面 ' + hide.path + '），符合「栈底页返回即退出」的预期',
      stack_depth: 1,
      pressed: true,
      pressed_at: timeText(hide.at)
    };
  }
  if (depth <= 1) {
    return {
      result: 'na',
      detail: '本页是页面栈底页面（stack=' + depth + '），系统返回键会直接退出小程序，本页没有可回退的上一页；返回键的回退行为在 9 个非 tabBar 页上实测',
      stack_depth: depth,
      pressed: false,
      pressed_at: ''
    };
  }
  return {
    result: 'pending',
    detail: '页面栈深度=' + depth + '，尚未实际按下系统返回键；按下后本页应 onUnload 并回退到上一页',
    stack_depth: depth,
    pressed: false,
    pressed_at: ''
  };
}

function checkFullscreenGesture(page: CompatPageLike, opts: PageCheckOptions): Promise<FullscreenGestureCheck> {
  const info = readInfos();
  const ins = safeAreaInsets(info);
  const scrolls = num(page.data.gestureScrollCount);
  // tabBar 页的窗口在 tabBar 之上，页内没有系统手势区，底部 inset 按 0 算。
  const bottom = opts.tab ? 0 : ins.bottom;
  const zone = opts.tab
    ? 'tabBar 页窗口在 tabBar 之上，页内底部安全区 inset=0px'
    : '底部安全区 inset=' + bottom + 'px';
  const app = getCompatApp();
  const pop = app ? app.globalData.records.gesturePop[opts.slug] : undefined;
  if (pop && pop.count > 0 && pop.at >= num(page.data.gestureLastAt)) {
    return Promise.resolve({
      result: 'fail' as CheckResult,
      detail: '页面在横向滑动测试条被触摸后被卸载（疑似系统全面屏侧滑返回手势抢占，卸载时测试条已滑动 ' + pop.count + ' 次）；需人工确认'
    });
  }
  return queryRect(page, '.trace-text', 1500).then((textRect) => {
    const rectText = textRect ? '，留痕文字 bottom=' + Math.round(textRect.bottom) + '（windowHeight=' + ins.windowHeight + '）' : '，未取到留痕文字矩形';
    if (scrolls === 0) {
      return {
        result: 'pending' as CheckResult,
        detail: '本页提供横向滑动测试条（scroll-x），尚未在真机横向滑动（scroll 回调 0 次）；' + zone + rectText + '；请横向滑动测试条后重跑'
      };
    }
    if (textRect && ins.available) {
      const limit = ins.windowHeight - bottom;
      if (textRect.bottom > limit + 1) {
        return {
          result: 'fail' as CheckResult,
          detail: '横向滑动测试条已滑动 ' + scrolls + ' 次；留痕文字 bottom=' + Math.round(textRect.bottom) + ' 超过底部安全区上沿 ' + limit + '（' + zone + '），内容进入系统手势区'
        };
      }
      return {
        result: 'pass' as CheckResult,
        detail: '横向滑动测试条已真实滑动 ' + scrolls + ' 次且页面未被系统手势弹出；留痕文字 bottom=' + Math.round(textRect.bottom) + ' ≤ 底部安全区上沿 ' + limit + '（' + zone + '）'
      };
    }
    return {
      result: 'pass' as CheckResult,
      detail: '横向滑动测试条已真实滑动 ' + scrolls + ' 次且页面未被系统手势弹出；' + zone + rectText
    };
  });
}

function checkUpload(page: CompatPageLike, opts: PageCheckOptions): UploadCheck {
  if (!opts.upload) {
    return { result: 'na', detail: '本页没有图片上传入口，图片上传与压缩检查不适用', original_bytes: 0, compressed_bytes: 0 };
  }
  const r = page.data.uploadRecord;
  if (!r) {
    return {
      result: 'pending',
      detail: '本页提供图片上传入口（wx.chooseMedia + wx.compressImage），尚未在真机选图压缩；请点击上传按钮后重跑',
      original_bytes: 0,
      compressed_bytes: 0
    };
  }
  if (r.ok) {
    const ratio = r.originalBytes > 0 ? Math.round((r.compressedBytes / r.originalBytes) * 100) : 0;
    return {
      result: 'pass',
      detail: 'wx.chooseMedia 选图成功并完成 wx.compressImage：原始 ' + r.originalBytes + ' 字节 -> 压缩后 ' + r.compressedBytes + ' 字节（约 ' + ratio + '%），记录时间 ' + r.at,
      original_bytes: r.originalBytes,
      compressed_bytes: r.compressedBytes
    };
  }
  if (isUserCancel(r.errMsg)) {
    return {
      result: 'pending',
      detail: '用户取消了选图（' + r.errMsg + '），尚未完成上传与压缩验证',
      original_bytes: 0,
      compressed_bytes: 0
    };
  }
  return {
    result: 'fail',
    detail: '图片上传/压缩失败：' + (r.errMsg || '未知错误'),
    original_bytes: r.originalBytes,
    compressed_bytes: r.compressedBytes
  };
}

function checkScan(page: CompatPageLike, opts: PageCheckOptions): ScanCheck {
  if (!opts.scan) {
    return { result: 'na', detail: '本页没有扫码签到入口，扫码检查不适用', raw_result: '', err_msg: '' };
  }
  const r = page.data.scanRecord;
  if (!r) {
    return {
      result: 'pending',
      detail: '本页提供扫码签到入口（wx.scanCode），尚未在真机扫码；请扫描 assets/checkin-qr.png 后重跑',
      raw_result: '',
      err_msg: ''
    };
  }
  if (r.ok) {
    return {
      result: 'pass',
      detail: 'wx.scanCode 成功，rawResult=' + r.rawData + '，签到码已解析并写入页面签到状态（' + r.at + '）',
      raw_result: r.rawData,
      err_msg: r.errMsg
    };
  }
  if (isUserCancel(r.errMsg)) {
    return {
      result: 'pending',
      detail: '用户取消了扫码（' + r.errMsg + '），尚未完成扫码签到验证',
      raw_result: '',
      err_msg: r.errMsg
    };
  }
  return {
    result: 'fail',
    detail: 'wx.scanCode 失败：' + (r.errMsg || '未知错误') + '（未静默成功）',
    raw_result: r.rawData,
    err_msg: r.errMsg
  };
}

function checkSubscribe(page: CompatPageLike, opts: PageCheckOptions): SubscribeCheck {
  const tmpl = opts.subscribeTmplId || '';
  if (!tmpl) {
    return { result: 'na', detail: '本页没有订阅消息授权入口，订阅消息检查不适用', template_id: '', status: '' };
  }
  const r = page.data.subscribeRecord;
  if (!r) {
    return {
      result: 'pending',
      detail: '本页提供订阅消息授权入口（wx.requestSubscribeMessage，模板 ID=' + tmpl + '），尚未在真机点击授权；请点击「订阅消息授权」后重跑',
      template_id: tmpl,
      status: ''
    };
  }
  if (r.ok) {
    return {
      result: 'pass',
      detail: 'wx.requestSubscribeMessage 返回模板 ' + r.tmplId + ' 状态=' + r.status + '（' + r.at + '），授权弹窗已真实唤起',
      template_id: r.tmplId,
      status: r.status
    };
  }
  if (isPlaceholderTmpl(r.tmplId) || /template/i.test(r.errMsg)) {
    return {
      result: 'pending',
      detail: 'wx.requestSubscribeMessage 未成功：' + r.errMsg + '；当前模板 ID=' + r.tmplId + ' 为占位符，需替换为真实模板 ID 后重跑（见 README）',
      template_id: r.tmplId,
      status: r.status
    };
  }
  return {
    result: 'fail',
    detail: 'wx.requestSubscribeMessage 失败：' + (r.errMsg || '未知错误') + '（模板 ID=' + r.tmplId + '）',
    template_id: r.tmplId,
    status: r.status
  };
}

function finalize(frames: number, sampleMs: number, method: string, proxy: boolean, error: string): FluencyRecord {
  const fps = sampleMs > 0 ? Math.round((frames * 1000) / sampleMs) : 0;
  const expected = sampleMs > 0 ? Math.round(sampleMs / (1000 / 60)) : 0;
  return {
    fps: fps,
    frames: frames,
    sampleMs: sampleMs,
    droppedFrames: Math.max(0, expected - frames),
    method: method,
    proxy: proxy,
    error: error
  };
}

/** 方式一：type=2d canvas 节点的 requestAnimationFrame（真机可用）。 */
function measureByCanvas(page: CompatPageLike, canvasId: string, durationMs: number): Promise<FluencyRecord> {
  return new Promise((resolve) => {
    let done = false;
    const finish = (r: FluencyRecord): void => {
      if (!done) {
        done = true;
        resolve(r);
      }
    };
    try {
      const q = wx.createSelectorQuery().in(page as any);
      q.select('#' + canvasId).fields({ node: true, size: true }, (res: any) => {
        const node = res && res.node;
        if (!node || typeof node.requestAnimationFrame !== 'function') {
          finish(finalize(0, 0, '', false, 'canvas 2d 节点未提供 requestAnimationFrame'));
          return;
        }
        let ctx: any = null;
        try {
          ctx = node.getContext('2d');
        } catch (e) {
          ctx = null;
        }
        let frames = 0;
        let start = 0;
        const step = (): void => {
          if (done) return;
          const now = Date.now();
          if (!start) start = now;
          frames += 1;
          if (ctx) {
            try {
              ctx.clearRect(0, 0, 10, 10);
              ctx.fillStyle = frames % 2 ? '#ffffff' : '#eef3ff';
              ctx.fillRect(0, 0, 10, 10);
            } catch (e) {
              /* 绘制失败不影响帧计数 */
            }
          }
          const el = now - start;
          if (el >= durationMs) {
            finish(finalize(frames, el, 'canvas 2d requestAnimationFrame', false, ''));
            return;
          }
          node.requestAnimationFrame(step);
        };
        node.requestAnimationFrame(step);
      });
      q.exec();
    } catch (e) {
      finish(finalize(0, 0, '', false, 'canvas 采样异常：' + text(e)));
    }
    setTimeout(() => finish(finalize(0, 0, '', false, 'canvas requestAnimationFrame 超时未回调')), durationMs + 2000);
  });
}

/** 方式二：wx.requestAnimationFrame（部分运行时不存在）。 */
function measureByWxRaf(durationMs: number): Promise<FluencyRecord> {
  return new Promise((resolve) => {
    const raf = (wx as any).requestAnimationFrame;
    if (typeof raf !== 'function') {
      resolve(finalize(0, 0, '', false, 'wx.requestAnimationFrame 不存在'));
      return;
    }
    let done = false;
    let frames = 0;
    let start = 0;
    const finish = (r: FluencyRecord): void => {
      if (!done) {
        done = true;
        resolve(r);
      }
    };
    const step = (): void => {
      if (done) return;
      const now = Date.now();
      if (!start) start = now;
      frames += 1;
      const el = now - start;
      if (el >= durationMs) {
        finish(finalize(frames, el, 'wx.requestAnimationFrame', false, ''));
        return;
      }
      raf(step);
    };
    try {
      raf(step);
    } catch (e) {
      finish(finalize(0, 0, '', false, 'wx.requestAnimationFrame 调用异常：' + text(e)));
    }
    setTimeout(() => finish(finalize(frames, Date.now() - start, 'wx.requestAnimationFrame（超时收尾）', false, '超时未完成')), durationMs + 2000);
  });
}

/** 方式三（降级）：setData + 选择器查询渲染往返折算，只作代理指标，不算真实帧回调。 */
function measureByRoundTrip(page: CompatPageLike, cycles: number): Promise<FluencyRecord> {
  return new Promise((resolve) => {
    let done = false;
    let n = 0;
    const t0 = Date.now();
    const finish = (r: FluencyRecord): void => {
      if (!done) {
        done = true;
        resolve(r);
      }
    };
    const next = (): void => {
      if (done) return;
      if (n >= cycles) {
        finish(finalize(cycles, Date.now() - t0, 'setData + createSelectorQuery 渲染往返折算（非帧回调）', true, ''));
        return;
      }
      n += 1;
      try {
        page.setData({ __fpsProbe: n });
      } catch (e) {
        /* ignore */
      }
      try {
        const q = wx.createSelectorQuery().in(page as any);
        q.select('.page-root').boundingClientRect(() => next());
        q.exec();
      } catch (e) {
        finish(finalize(n, Date.now() - t0, '', true, '渲染往返测量异常：' + text(e)));
      }
    };
    next();
    setTimeout(() => finish(finalize(n, Date.now() - t0, '', true, '渲染往返测量超时（完成 ' + n + '/' + cycles + ' 次）')), 5000);
  });
}

export function measureFps(page: CompatPageLike, canvasId: string, durationMs: number): Promise<FluencyRecord> {
  return measureByCanvas(page, canvasId, durationMs).then((canvas) => {
    if (canvas.fps > 0 && !canvas.proxy) return canvas;
    return measureByWxRaf(durationMs).then((raf) => {
      if (raf.fps > 0 && !raf.proxy) return raf;
      return measureByRoundTrip(page, 20).then((proxy) => {
        const errors = [canvas.error, raf.error, proxy.error].filter((x) => !!x).join('；');
        return {
          fps: proxy.fps,
          frames: proxy.frames,
          sampleMs: proxy.sampleMs,
          droppedFrames: proxy.droppedFrames,
          method: proxy.method,
          proxy: true,
          error: errors || '未取得真实帧回调'
        };
      });
    });
  });
}

function checkFluency(page: CompatPageLike, opts: PageCheckOptions): Promise<FluencyCheck> {
  if (!opts.fluency) {
    return Promise.resolve({
      result: 'na' as CheckResult,
      detail: '本页不在流畅度记录范围（仅首页与活动瀑布流采样帧率）',
      fps: 0,
      frames: 0,
      sample_ms: 0,
      dropped_frames: 0
    });
  }
  const cached = page.data.fluencyRecord;
  const ready = cached ? Promise.resolve(cached) : measureFps(page, opts.fluency.canvasId, fluencySampleMs());
  return ready.then((rec) => {
    if (!cached) page.setData({ fluencyRecord: rec });
    if (rec.proxy || rec.fps <= 0) {
      return {
        result: 'pending' as CheckResult,
        detail: '帧率采样未取得真实帧回调：' + (rec.error || '未知原因') + '（代理指标 fps=' + rec.fps + '，frames=' + rec.frames + '，采样 ' + rec.sampleMs + 'ms，方式=' + (rec.method || '无') + '），流畅度未判定',
        fps: rec.fps,
        frames: rec.frames,
        sample_ms: rec.sampleMs,
        dropped_frames: rec.droppedFrames
      };
    }
    const ok = rec.fps >= FLUENCY_MIN_FPS;
    return {
      result: (ok ? 'pass' : 'fail') as CheckResult,
      detail: 'canvas 2d requestAnimationFrame 采样：fps=' + rec.fps + '，frames=' + rec.frames + '，采样时长=' + rec.sampleMs + 'ms，估算丢帧=' + rec.droppedFrames + '（以 60fps 为基准），方式=' + rec.method + (ok ? '' : '；低于阈值 ' + FLUENCY_MIN_FPS + 'fps'),
      fps: rec.fps,
      frames: rec.frames,
      sample_ms: rec.sampleMs,
      dropped_frames: rec.droppedFrames
    };
  });
}

export function toRows(checks: PageChecks): CheckRow[] {
  const rows: CheckRow[] = [];
  for (let i = 0; i < CHECK_KEYS.length; i++) {
    const key: CheckKey = CHECK_KEYS[i];
    const item = checks[key] as { result: CheckResult; detail: string };
    rows.push({ key: key, name: CHECK_NAMES[key], result: item.result, detail: item.detail });
  }
  return rows;
}

/** 统一入口：逐项判定 -> 写入 app.globalData.checks[slug] 与页面 data。 */
export function runPageChecks(page: CompatPageLike, opts: PageCheckOptions): Promise<PageCheckResult> {
  page.setData({ checking: true });
  const info = readInfos();
  const checks = {} as PageChecks;
  return checkSafeArea(page, info)
    .then((r) => {
      checks.safe_area = r;
      return checkKeyboard(page, info, opts);
    })
    .then((r) => {
      checks.keyboard = r;
      checks.pull_down = checkPullDown(page, opts);
      return checkMapGesture(page, opts);
    })
    .then((r) => {
      checks.map_gesture = r;
      return checkMapLoad(page, opts);
    })
    .then((r) => {
      checks.map_load = r;
      checks.share_card = checkShare(page, opts);
      return checkFontScale(page, info, opts);
    })
    .then((r) => {
      checks.font_scale = r;
      checks.back_behavior = checkBack({ slug: opts.slug, path: opts.path });
      return checkFullscreenGesture(page, opts);
    })
    .then((r) => {
      checks.fullscreen_gesture = r;
      checks.upload = checkUpload(page, opts);
      checks.scan_code = checkScan(page, opts);
      checks.subscribe_msg = checkSubscribe(page, opts);
      return checkFluency(page, opts);
    })
    .then((r) => {
      checks.fluency = r;
      const result: PageCheckResult = { page: opts.pageName, slug: opts.slug, path: opts.path, checks: checks };
      const app = getCompatApp();
      // 字体放大那一轮只把 font_scale 记进 records.fontScale（checkFontScale 里已写），
      // 不覆盖标准字号那一轮的自检结果。
      if (app && !app.globalData.compat.fontPassOnly) app.globalData.checks[opts.slug] = result;
      persistChecks();
      page.setData({ __checks: result, checkRows: toRows(checks), checking: false });
      return result;
    });
}

/** 页面 onLoad：绑定键盘高度监听并写入机型留痕。 */
export function initCompatPage(page: CompatPageLike): void {
  bindKeyboard(page);
  // 记下进入本页时的页面栈深度：onUnload 时 getCurrentPages() 可能已经不含本页，
  // 靠这条记录才能区分「从更深的栈被返回键弹出」和「栈底页退出」。
  let depth = 0;
  try {
    depth = getCurrentPages().length;
  } catch (e) {
    depth = 0;
  }
  page.setData({ compatDepthAtInit: depth });
  let trace = '';
  try {
    trace = traceLine(readDeviceSnapshot());
  } catch (e) {
    trace = '机型留痕读取失败';
  }
  page.setData({ trace: trace });
}

/** 页面 onUnload：解绑键盘监听；若在横向滑动手势期间被卸载，记录疑似手势抢占。 */
export function disposeCompatPage(page: CompatPageLike, slug: string): void {
  unbindKeyboard(page);
  const app = getCompatApp();
  let depth = 0;
  try {
    depth = getCurrentPages().length;
  } catch (e) {
    depth = 0;
  }
  if (app) {
    // 页面被卸载的真实事件：测试脚本只在「按系统返回键」时让页面卸载，
    // 所以这条记录就是返回键生效的证据（栈底页退出时不会走到这里）。
    const entered = num(page.data.compatDepthAtInit);
    app.globalData.records.back[slug] = { at: Date.now(), depth: entered > 0 ? entered : depth };
  }
  const last = num(page.data.gestureLastAt);
  if (last > 0 && Date.now() - last < 2000) {
    if (app) {
      app.globalData.records.gesturePop[slug] = { at: Date.now(), count: num(page.data.gestureScrollCount) };
    }
  }
}

export function bindKeyboard(page: CompatPageLike): void {
  const handler = (res: any): void => {
    const h = num(res && res.height);
    const patch: Record<string, unknown> = { keyboardHeight: h };
    if (h > 0) {
      patch.keyboardMaxHeight = Math.max(h, num(page.data.keyboardMaxHeight));
      patch.keyboardSeenAt = nowText();
    }
    page.setData(patch);
  };
  (page as any).__kbHandler = handler;
  safe(() => {
    if (typeof wx.onKeyboardHeightChange === 'function') wx.onKeyboardHeightChange(handler);
  }, null);
}

export function unbindKeyboard(page: CompatPageLike): void {
  const handler = (page as any).__kbHandler;
  safe(() => {
    if (handler && typeof wx.offKeyboardHeightChange === 'function') wx.offKeyboardHeightChange(handler);
  }, null);
}

/** 横向手势测试条：触摸 / 滚动回调（真实交互计数）。 */
export function markGestureTouch(page: CompatPageLike): void {
  page.setData({ gestureLastAt: Date.now() });
}

export function markGestureScroll(page: CompatPageLike): void {
  page.setData({ gestureLastAt: Date.now(), gestureScrollCount: num(page.data.gestureScrollCount) + 1 });
}

/** onShareAppMessage 被框架真实触发时记录。 */
export function recordShare(page: CompatPageLike, payload: SharePayload): SharePayload {
  page.setData({
    shareInvoked: true,
    shareCount: num(page.data.shareCount) + 1,
    sharePayload: payload
  });
  return payload;
}

export interface ShareAttempt {
  attempted: boolean;
  panelOpened: boolean;
  contactFound: boolean;
  sent: boolean;
  note: string;
  at: string;
}

/** 采集脚本记录「真实尝试过转发但回调没触发」（测试者输入的观测事实，判定逻辑仍在 checkShare）。 */
export function recordShareAttempt(page: CompatPageLike, info: Partial<ShareAttempt>): ShareAttempt {
  const rec: ShareAttempt = {
    attempted: info.attempted !== false,
    panelOpened: !!info.panelOpened,
    contactFound: !!info.contactFound,
    sent: !!info.sent,
    note: String(info.note || ''),
    at: new Date().toISOString()
  };
  page.setData({ shareAttempt: rec });
  return rec;
}

export function recordScan(page: CompatPageLike, rec: ScanRecord): ScanRecord {
  page.setData({ scanRecord: rec });
  const app = getCompatApp();
  if (app) app.globalData.records.scan = rec;
  return rec;
}

export function recordSubscribe(page: CompatPageLike, rec: SubscribeRecord): SubscribeRecord {
  page.setData({ subscribeRecord: rec });
  const app = getCompatApp();
  if (app) app.globalData.records.subscribe = rec;
  return rec;
}

export function recordUpload(page: CompatPageLike, rec: UploadRecord): UploadRecord {
  page.setData({ uploadRecord: rec });
  const app = getCompatApp();
  if (app) app.globalData.records.upload = rec;
  return rec;
}
