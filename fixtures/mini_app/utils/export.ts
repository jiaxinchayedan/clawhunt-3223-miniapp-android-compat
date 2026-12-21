/**
 * 导出 JSON：字段名与结构固定为 clawhunt-compat-device-export/1，采集管线按它解析。
 * 未自检的页面不补通过：13 个检查项一律 pending 并写明「未采集」。
 * device.rom 为自检页手填值（微信 API 不提供系统 ROM 版本）：未填时写空串；
 * 管线对缺少 rom 字段的 iOS 导出同样不报错。
 */
import { COMPAT_PAGES, COMPAT_SCHEMA, SCREENSHOT_SUFFIX } from './compat-config';
import { readDeviceSnapshot } from './device';
import { getCompatApp } from './app-state';
import { readFontScaleMap } from './checks';
import type { CheckResult, FontScaleRecord, PageChecks, PageCheckResult, Rect } from './checks';

type Bag = Record<string, any>;

export interface CompatExportDevice {
  label: string;
  model: string;
  brand: string;
  platform: string;
  system: string;
  /** 系统 ROM 版本：微信 API 不提供，由自检页手填后写入（未填为空串）。 */
  rom: string;
  wechat_version: string;
  sdk_version: string;
  pixel_ratio: number;
  window: { width: number; height: number };
  screen: { width: number; height: number };
  safe_area: { top: number; left: number; right: number; bottom: number; width: number; height: number };
  font_size_setting: number;
  font_size_scale_factor: number;
}

export interface CompatExportPage {
  page: string;
  slug: string;
  path: string;
  checks: PageChecks;
  screenshot: string;
}

export interface CompatExport {
  schema: string;
  order_id: number;
  exported_at: string;
  device: CompatExportDevice;
  pages: CompatExportPage[];
  /** 字体放大档的汇总（只在跑过放大字号那一轮之后才有）。 */
  font_scale_pass?: {
    baseline_font_size: number;
    baseline_scale_factor: number;
    enlarged_font_size: number;
    enlarged_scale_factor: number;
    recorded_at: string;
    pages: number;
  };
}

export interface PageSummaryRow {
  page: string;
  slug: string;
  path: string;
  ran: boolean;
  pass: number;
  fail: number;
  pending: number;
  na: number;
}

/** 固定输出 +08:00 偏移的 ISO 8601 时间。 */
export function formatExportedAt(d: Date): string {
  const shifted = new Date(d.getTime() + 8 * 3600 * 1000);
  const p = (n: number): string => (n < 10 ? '0' + n : String(n));
  return (
    shifted.getUTCFullYear() +
    '-' + p(shifted.getUTCMonth() + 1) +
    '-' + p(shifted.getUTCDate()) +
    'T' + p(shifted.getUTCHours()) +
    ':' + p(shifted.getUTCMinutes()) +
    ':' + p(shifted.getUTCSeconds()) +
    '+08:00'
  );
}

function asResult(v: unknown): CheckResult {
  return v === 'pass' || v === 'fail' || v === 'na' || v === 'pending' ? v : 'pending';
}

function asText(v: unknown, fallback: string): string {
  return typeof v === 'string' && v ? v : fallback;
}

function asNum(v: unknown): number {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

function asBool(v: unknown): boolean {
  return !!v;
}

function asRect(v: unknown): Rect | null {
  if (!v || typeof v !== 'object') return null;
  const r = v as Bag;
  return {
    top: asNum(r.top),
    bottom: asNum(r.bottom),
    left: asNum(r.left),
    right: asNum(r.right),
    width: asNum(r.width),
    height: asNum(r.height)
  };
}

/**
 * 把某页最近一次自检结果规整成导出 schema 的固定字段（缺项不补通过）。
 * fontOverride：字体放大档那一轮的逐页结果；有则用它覆盖标准字号那一轮的 font_scale。
 */
export function normalizeChecks(stored: PageCheckResult | null | undefined, fontOverride?: FontScaleRecord | null): PageChecks {
  const src: Bag = stored && stored.checks ? (stored.checks as unknown as Bag) : {};
  const missing = stored ? '该页自检结果缺少此项（未采集）' : '该页尚未运行兼容自检（未采集）';
  const pick = (key: string): Bag => (src[key] && typeof src[key] === 'object' ? (src[key] as Bag) : {});

  const safe = pick('safe_area');
  const ins = safe.insets && typeof safe.insets === 'object' ? (safe.insets as Bag) : {};
  const kb = pick('keyboard');
  const pull = pick('pull_down');
  const gesture = pick('map_gesture');
  const mapLoad = pick('map_load');
  const share = pick('share_card');
  const font: Bag = fontOverride
    ? {
        result: fontOverride.result,
        detail: fontOverride.detail,
        font_size: fontOverride.font_size,
        scale_factor: fontOverride.scale_factor,
        baseline_font_size: fontOverride.baseline_font_size,
        baseline_scale_factor: fontOverride.baseline_scale_factor,
        enlarged: true,
        overflow_px: fontOverride.overflow_px
      }
    : pick('font_scale');
  const back = pick('back_behavior');
  const full = pick('fullscreen_gesture');
  const upload = pick('upload');
  const scan = pick('scan_code');
  const sub = pick('subscribe_msg');
  const fluency = pick('fluency');

  return {
    safe_area: {
      result: asResult(safe.result),
      detail: asText(safe.detail, missing),
      insets: { top: asNum(ins.top), bottom: asNum(ins.bottom), left: asNum(ins.left), right: asNum(ins.right) }
    },
    keyboard: {
      result: asResult(kb.result),
      detail: asText(kb.detail, missing),
      input_rect: asRect(kb.input_rect),
      has_input: asBool(kb.has_input),
      keyboard_height: asNum(kb.keyboard_height)
    },
    pull_down: {
      result: asResult(pull.result),
      detail: asText(pull.detail, missing),
      refresh_count: asNum(pull.refresh_count)
    },
    map_gesture: {
      result: asResult(gesture.result),
      detail: asText(gesture.detail, missing),
      region_change_count: asNum(gesture.region_change_count)
    },
    map_load: {
      result: asResult(mapLoad.result),
      detail: asText(mapLoad.detail, missing)
    },
    share_card: {
      result: asResult(share.result),
      detail: asText(share.detail, missing),
      share_title: asText(share.share_title, ''),
      share_invoked: asBool(share.share_invoked)
    },
    font_scale: {
      result: asResult(font.result),
      detail: asText(font.detail, missing),
      font_size: asNum(font.font_size),
      scale_factor: asNum(font.scale_factor),
      baseline_font_size: asNum(font.baseline_font_size),
      baseline_scale_factor: asNum(font.baseline_scale_factor),
      enlarged: asBool(font.enlarged),
      overflow_px: asNum(font.overflow_px)
    },
    back_behavior: {
      result: asResult(back.result),
      detail: asText(back.detail, missing),
      stack_depth: asNum(back.stack_depth),
      pressed: asBool(back.pressed),
      pressed_at: asText(back.pressed_at, '')
    },
    fullscreen_gesture: {
      result: asResult(full.result),
      detail: asText(full.detail, missing)
    },
    upload: {
      result: asResult(upload.result),
      detail: asText(upload.detail, missing),
      original_bytes: asNum(upload.original_bytes),
      compressed_bytes: asNum(upload.compressed_bytes)
    },
    scan_code: {
      result: asResult(scan.result),
      detail: asText(scan.detail, missing),
      raw_result: asText(scan.raw_result, ''),
      err_msg: asText(scan.err_msg, '')
    },
    subscribe_msg: {
      result: asResult(sub.result),
      detail: asText(sub.detail, missing),
      template_id: asText(sub.template_id, ''),
      status: asText(sub.status, '')
    },
    fluency: {
      result: asResult(fluency.result),
      detail: asText(fluency.detail, missing),
      fps: asNum(fluency.fps),
      frames: asNum(fluency.frames),
      sample_ms: asNum(fluency.sample_ms),
      dropped_frames: asNum(fluency.dropped_frames)
    }
  };
}

/** 汇总 12 页最近一次自检结果（app.globalData.checks）。 */
export function summarizePages(): PageSummaryRow[] {
  const app = getCompatApp();
  const stored: Record<string, PageCheckResult> = app ? app.globalData.checks : {};
  const rows: PageSummaryRow[] = [];
  for (let i = 0; i < COMPAT_PAGES.length; i++) {
    const meta = COMPAT_PAGES[i];
    const result = stored[meta.slug];
    const row: PageSummaryRow = { page: meta.page, slug: meta.slug, path: meta.path, ran: !!result, pass: 0, fail: 0, pending: 0, na: 0 };
    if (result && result.checks) {
      const checks = normalizeChecks(result);
      const keys = Object.keys(checks) as Array<keyof PageChecks>;
      for (let k = 0; k < keys.length; k++) {
        const r = checks[keys[k]].result;
        if (r === 'pass') row.pass += 1;
        else if (r === 'fail') row.fail += 1;
        else if (r === 'na') row.na += 1;
        else row.pending += 1;
      }
    }
    rows.push(row);
  }
  return rows;
}

export function buildExport(orderId: number, label: string, now: Date, rom?: string): CompatExport {
  const snap = readDeviceSnapshot();
  const app = getCompatApp();
  const stored: Record<string, PageCheckResult> = app ? app.globalData.checks : {};
  const fontMap = readFontScaleMap();
  const pages: CompatExportPage[] = [];
  for (let i = 0; i < COMPAT_PAGES.length; i++) {
    const meta = COMPAT_PAGES[i];
    pages.push({
      page: meta.page,
      slug: meta.slug,
      path: meta.path,
      checks: normalizeChecks(stored[meta.slug], fontMap[meta.slug] || null),
      screenshot: label + '-' + meta.slug + '-' + SCREENSHOT_SUFFIX + '.png'
    });
  }
  const result: CompatExport = {
    schema: COMPAT_SCHEMA,
    order_id: orderId,
    exported_at: formatExportedAt(now || new Date()),
    device: {
      label: label,
      model: snap.model,
      brand: snap.brand,
      platform: snap.platform,
      system: snap.system,
      rom: typeof rom === 'string' ? rom.trim() : '',
      wechat_version: snap.wechatVersion,
      sdk_version: snap.sdkVersion,
      pixel_ratio: snap.pixelRatio,
      window: snap.window,
      screen: snap.screen,
      safe_area: snap.safeArea,
      font_size_setting: snap.fontSizeSetting,
      font_size_scale_factor: snap.fontSizeScaleFactor
    },
    pages: pages
  };
  const fontSlugs = Object.keys(fontMap);
  if (fontSlugs.length > 0) {
    const first = fontMap[fontSlugs[0]];
    result.font_scale_pass = {
      baseline_font_size: first.baseline_font_size,
      baseline_scale_factor: first.baseline_scale_factor,
      enlarged_font_size: first.font_size,
      enlarged_scale_factor: first.scale_factor,
      recorded_at: formatExportedAt(new Date(first.at)),
      pages: fontSlugs.length
    };
  }
  return result;
}
