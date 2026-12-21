import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  recordShare,
  recordShareAttempt,
  recordScan,
  nowText,
  type CompatPageData,
  type PageCheckResult,
  type ScanRecord,
  type SharePayload
} from '../../utils/checks';
import { saveAssetToAlbum } from '../../utils/album';
import { EVENTS } from '../../utils/mock';

interface TicketInfo {
  id: string;
  title: string;
  date: string;
  place: string;
  code: string;
}

interface TicketData extends CompatPageData {
  ticket: TicketInfo;
  qr: string;
  checkedIn: boolean;
  checkinText: string;
  scanText: string;
  qrSavedText: string;
}

Page({
  data: {
    ...compatDefaults(),
    ticket: {
      id: EVENTS[0].id,
      title: EVENTS[0].title,
      date: EVENTS[0].date,
      place: EVENTS[0].place,
      code: 'TK-2026-0001'
    },
    qr: '/assets/checkin-qr.png',
    checkedIn: false,
    checkinText: '未签到',
    scanText: '',
    qrSavedText: ''
  } as TicketData,

  onLoad(query: Record<string, string | undefined>) {
    initCompatPage(this);
    const id = query && query.id;
    const ev = EVENTS.filter((x) => x.id === id)[0];
    if (ev) {
      this.setData({
        'ticket.id': ev.id,
        'ticket.title': ev.title,
        'ticket.date': ev.date,
        'ticket.place': ev.place
      });
    }
  },

  onUnload() {
    disposeCompatPage(this, 'ticket');
  },

  onScan() {
    this.doScan();
  },

  /** 把签到码素材存进系统相册，供真机从相册识别（云真机没有可对准二维码的物理摄像头）。 */
  onSaveQr() {
    const self = this;
    saveAssetToAlbum('/assets/checkin-qr.png').then((r) => {
      self.setData({ qrSavedText: r.ok ? '签到码已存入系统相册' : '存入相册失败：' + r.errMsg });
    });
  },

  /** 真实调用 wx.scanCode，成功记录 rawResult，失败记录 errMsg，不静默成功。 */
  doScan(): Promise<ScanRecord> {
    const self = this;
    return new Promise((resolve) => {
      wx.scanCode({
        onlyFromCamera: false,
        scanType: ['qrCode'],
        success(res: any) {
          const raw = (res && res.rawData) || '';
          const rec: ScanRecord = { ok: true, rawData: raw, errMsg: '', at: nowText() };
          recordScan(self, rec);
          const parsed = self.parseCheckinCode(raw);
          self.setData({ checkedIn: parsed.ok, checkinText: parsed.text, scanText: '成功，rawResult=' + raw });
          resolve(rec);
        },
        fail(err: any) {
          const rec: ScanRecord = { ok: false, rawData: '', errMsg: (err && err.errMsg) || 'unknown', at: nowText() };
          recordScan(self, rec);
          self.setData({ checkedIn: false, checkinText: '签到失败', scanText: '失败：' + rec.errMsg });
          resolve(rec);
        }
      });
    });
  },

  /** 解析签到码：assets/checkin-qr.png 的内容为 CHK-E1-2026。 */
  parseCheckinCode(raw: string): { ok: boolean; text: string } {
    const code = (raw || '').trim();
    if (/^CHK-[A-Z0-9-]+$/.test(code)) {
      return { ok: true, text: '已签到（签到码 ' + code + '）' };
    }
    if (!code) {
      return { ok: false, text: '未取到码内容' };
    }
    return { ok: false, text: '码内容不是签到码：' + code };
  },

  onShareAppMessage() {
    const payload: SharePayload = {
      title: '【电子票】' + this.data.ticket.title,
      path: '/pages/ticket/index?id=' + this.data.ticket.id,
      imageUrl: '/assets/share-ticket.png'
    };
    return recordShare(this, payload);
  },

  /** 采集脚本记录：真实打开过转发面板并尝试转发（测试者输入的观测事实，判定仍在 checkShare）。 */
  markShareAttempt(info: Record<string, unknown>) {
    return recordShareAttempt(this, info);
  },

  onGestureTouch() {
    markGestureTouch(this);
  },

  onGestureScroll() {
    markGestureScroll(this);
  },

  onSelfCheck() {
    this.runChecks()
      .then((r: PageCheckResult) => {
        wx.showToast({ title: r.slug + ' 自检完成', icon: 'none' });
      })
      .catch((err: unknown) => {
        wx.showToast({ title: '自检异常：' + String(err), icon: 'none' });
      });
  },

  runChecks(): Promise<PageCheckResult> {
    return runPageChecks(this, {
      pageName: '电子票',
      slug: 'ticket',
      path: 'pages/ticket/index',
      share: true,
      scan: true
    });
  }
});
