import { COMPAT_ORDER_ID } from './utils/compat-config';
import { readDeviceSnapshot } from './utils/device';
import {
  checkBack,
  clearAppHide,
  clearCompatStorage,
  persistChecks,
  readAppHide,
  readCompatSettings,
  readPersistedChecks,
  writeCompatSettings,
  writeAppHide,
  writeFontBaseline
} from './utils/checks';
import { buildExport } from './utils/export';
import type { CompatGlobalData } from './utils/app-state';

/** 被测小程序 App 入口。全部数据为虚构测试数据。 */
App({
  globalData: {
    checks: {},
    records: {
      scan: null,
      subscribe: null,
      upload: null,
      gesturePop: {},
      back: {},
      appHide: null,
      fontBaseline: null,
      fontScale: {}
    },
    compat: { orderId: COMPAT_ORDER_ID, deviceLabel: '', rom: '', fluencySampleMs: 0, fontPassOnly: false },
    verified: false,
    baseInfo: null
  } as CompatGlobalData,

  onLaunch() {
    try {
      this.globalData.baseInfo = readDeviceSnapshot();
    } catch (e) {
      this.globalData.baseInfo = null;
    }
    // 自检结果跨重启保留：字体缩放要在标准字号与放大字号之间切换，每一步都会重启小程序。
    this.globalData.checks = readPersistedChecks();
    this.globalData.records.appHide = readAppHide();
    // 采集参数同样跨重启保留：字体缩放流程会多次重启小程序。
    const saved = readCompatSettings();
    if (saved && typeof saved === 'object') {
      const c = this.globalData.compat;
      if (saved.orderId !== undefined) c.orderId = Number(saved.orderId);
      if (saved.deviceLabel !== undefined) c.deviceLabel = String(saved.deviceLabel);
      if (saved.rom !== undefined) c.rom = String(saved.rom);
      if (saved.fluencySampleMs !== undefined) c.fluencySampleMs = Number(saved.fluencySampleMs);
      if (saved.fontPassOnly !== undefined) c.fontPassOnly = !!saved.fontPassOnly;
    }
  },

  onHide() {
    let depth = 0;
    let path = '';
    try {
      depth = getCurrentPages().length;
      const pages = getCurrentPages() as Array<{ route?: string }>;
      if (pages.length) path = String(pages[pages.length - 1].route || '');
    } catch (e) {
      depth = 0;
    }
    // 真实事件：栈底页按系统返回键后小程序退到后台。返回键检查按它判定。
    const rec = { at: Date.now(), depth: depth, path: path };
    this.globalData.records.appHide = rec;
    writeAppHide(rec);
  },

  // ---- 以下方法只给真机采集脚本用（通过 getApp() 调用），页面本身不依赖 ----

  /** 清空返回键 / onHide / 手势抢占的记录：每次按返回键之前调用。 */
  resetRecords() {
    const r = this.globalData.records;
    r.back = {};
    r.appHide = null;
    r.gesturePop = {};
    clearAppHide();
    return true;
  },

  /** 清空全部兼容自检存储并复位记录：每台机型开测前调用。 */
  clearCompat() {
    clearCompatStorage();
    this.globalData.checks = {};
    const r = this.globalData.records;
    r.back = {};
    r.appHide = null;
    r.gesturePop = {};
    r.fontBaseline = null;
    r.fontScale = {};
    return true;
  },

  /** 页面已被返回键卸载后，按同一套 checkBack 重新判定该页的返回键项并写回结果。 */
  refreshBackCheck(slug: string) {
    const stored = this.globalData.checks[slug];
    if (!stored || !stored.checks) return '';
    const r = checkBack({ slug: slug, path: stored.path || '' });
    stored.checks.back_behavior = r;
    persistChecks();
    return JSON.stringify(r);
  },

  /** 写入订单号 / 机型档位 / ROM / 流畅度采样时长（测试者输入，不是被测能力）。 */
  setCompat(cfg: Record<string, unknown>) {
    const c = this.globalData.compat;
    if (cfg && typeof cfg === 'object') {
      if (cfg.orderId !== undefined) c.orderId = Number(cfg.orderId);
      if (cfg.deviceLabel !== undefined) c.deviceLabel = String(cfg.deviceLabel);
      if (cfg.rom !== undefined) c.rom = String(cfg.rom);
      if (cfg.fluencySampleMs !== undefined) c.fluencySampleMs = Number(cfg.fluencySampleMs);
      if (cfg.fontPassOnly !== undefined) c.fontPassOnly = !!cfg.fontPassOnly;
    }
    writeCompatSettings(c);
    return JSON.stringify(c);
  },

  /**
   * 回填字体缩放基线（测试者输入）：基线是标准字号那一轮真实读到的 fontSizeSetting。
   * 云端每次重启小程序都会清本地存储，放大字号那一轮重启后需要把基线重新写回去。
   */
  setFontBaseline(base: Record<string, unknown>) {
    const b = {
      fontSizeSetting: Number(base && base.fontSizeSetting),
      fontSizeScaleFactor: Number(base && base.fontSizeScaleFactor),
      at: Number(base && base.at) || Date.now()
    };
    writeFontBaseline(b);
    this.globalData.records.fontBaseline = b;
    return JSON.stringify(b);
  },

  /** 导出 JSON 字符串（schema：clawhunt-compat-device-export/1）。 */
  exportJson() {
    const c = this.globalData.compat;
    return JSON.stringify(buildExport(c.orderId, c.deviceLabel, new Date(), c.rom));
  }
});
