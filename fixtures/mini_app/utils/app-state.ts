import type {
  AppHideRecord,
  BackRecord,
  FontBaseline,
  FontScaleRecord,
  PageCheckResult,
  ScanRecord,
  SubscribeRecord,
  UploadRecord
} from './checks';

/** app.globalData 的兼容自检相关字段。 */
export interface CompatGlobalData {
  /** 每个页面 runChecks() 的最近一次结果，键为 slug（同时落本地存储，跨重启保留）。 */
  checks: Record<string, PageCheckResult>;
  /** 扫码 / 订阅 / 上传 / 手势卸载 / 返回键 / 字体缩放 的原始记录。 */
  records: {
    scan: ScanRecord | null;
    subscribe: SubscribeRecord | null;
    upload: UploadRecord | null;
    gesturePop: Record<string, { at: number; count: number }>;
    /** 页面 onUnload 的真实记录（由系统返回键或框架卸载触发）。 */
    back: Record<string, BackRecord>;
    /** App.onHide 的真实记录（栈底页按返回键后小程序退到后台）。 */
    appHide: AppHideRecord | null;
    /** 字体缩放基线（首次自检时的字号）。 */
    fontBaseline: FontBaseline | null;
    /** 字体放大档逐页结果。 */
    fontScale: Record<string, FontScaleRecord>;
  };
  /**
   * 导出用：订单号、机型档位、手填的系统 ROM 版本、流畅度采样时长（0 表示用默认值）。
   * fontPassOnly：字体放大那一轮只记字体缩放结果，不覆盖标准字号那一轮的自检结果。
   */
  compat: { orderId: number; deviceLabel: string; rom: string; fluencySampleMs: number; fontPassOnly: boolean };
  verified: boolean;
  baseInfo: unknown;
}

export function getCompatApp(): { globalData: CompatGlobalData } | null {
  try {
    const app = getApp() as unknown as { globalData?: CompatGlobalData } | undefined;
    if (app && app.globalData) return app as { globalData: CompatGlobalData };
    return null;
  } catch (e) {
    return null;
  }
}
