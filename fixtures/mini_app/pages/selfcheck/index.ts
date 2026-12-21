import { COMPAT_ORDER_ID, DEVICE_LABELS, ORDER_ID_OPTIONS, type DeviceLabelOption } from '../../utils/compat-config';
import { buildExport, summarizePages, type PageSummaryRow } from '../../utils/export';
import { getCompatApp } from '../../utils/app-state';
import { readDeviceSnapshot, traceLine } from '../../utils/device';

interface SelfcheckData {
  labels: DeviceLabelOption[];
  label: string;
  orderIds: number[];
  orderId: number;
  /** 手填的系统 ROM 版本，写进导出 JSON 的 device.rom。 */
  rom: string;
  rows: PageSummaryRow[];
  trace: string;
  jsonPreview: string;
  exportedAt: string;
  copied: boolean;
}

Page({
  data: {
    labels: DEVICE_LABELS,
    label: DEVICE_LABELS[0].label,
    orderIds: ORDER_ID_OPTIONS,
    orderId: COMPAT_ORDER_ID,
    rom: '',
    rows: [],
    trace: '',
    jsonPreview: '',
    exportedAt: '',
    copied: false
  } as SelfcheckData,

  onLoad() {
    let trace = '';
    try {
      trace = traceLine(readDeviceSnapshot());
    } catch (e) {
      trace = '机型留痕读取失败';
    }
    this.setData({ trace: trace });
  },

  onShow() {
    this.refresh();
  },

  refresh() {
    const app = getCompatApp();
    const label = (app && app.globalData.compat.deviceLabel) || this.data.label || DEVICE_LABELS[0].label;
    const orderId = (app && app.globalData.compat.orderId) || this.data.orderId || COMPAT_ORDER_ID;
    const rom = (app && app.globalData.compat.rom) || this.data.rom || '';
    this.setData({ label: label, orderId: orderId, rom: rom, rows: summarizePages() });
  },

  onLabelChange(e: any) {
    const v = (e && e.detail && e.detail.value) || '';
    if (!v) return;
    this.setData({ label: v });
    const app = getCompatApp();
    if (app) app.globalData.compat.deviceLabel = v;
  },

  onOrderChange(e: any) {
    const v = Number((e && e.detail && e.detail.value) || COMPAT_ORDER_ID);
    this.setData({ orderId: v });
    const app = getCompatApp();
    if (app) app.globalData.compat.orderId = v;
  },

  /** ROM 手填：微信 API 不提供系统 ROM 版本，值原样写进导出 JSON 的 device.rom。 */
  onRomChange(e: any) {
    const v = String((e && e.detail && e.detail.value) || '');
    this.setData({ rom: v });
    const app = getCompatApp();
    if (app) app.globalData.compat.rom = v;
  },

  onRefresh() {
    this.refresh();
    wx.showToast({ title: '已刷新汇总', icon: 'none' });
  },

  /** 复制导出 JSON（schema：clawhunt-compat-device-export/1）。 */
  onCopy() {
    const self = this;
    const payload = buildExport(this.data.orderId, this.data.label, new Date(), this.data.rom);
    const json = JSON.stringify(payload);
    wx.setClipboardData({
      data: json,
      success() {
        self.setData({ jsonPreview: json, exportedAt: payload.exported_at, copied: true });
        wx.showToast({ title: '已复制 JSON', icon: 'none' });
      },
      fail(err: any) {
        self.setData({ jsonPreview: json, exportedAt: payload.exported_at, copied: false });
        wx.showToast({ title: '复制失败：' + ((err && err.errMsg) || 'unknown'), icon: 'none' });
      }
    });
  }
});
