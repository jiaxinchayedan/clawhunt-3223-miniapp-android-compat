import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  recordShare,
  recordShareAttempt,
  recordSubscribe,
  nowText,
  type CompatPageData,
  type PageCheckResult,
  type SharePayload,
  type SubscribeRecord
} from '../../utils/checks';
import { EVENTS, type EventItem } from '../../utils/mock';

/**
 * 订阅消息模板 ID：页面常量。
 * 真机测试前替换为客户小程序的真实模板 ID（替换位置与步骤见 README）。
 */
export const SUBSCRIBE_TMPL_ID = 'YQk-xHo_id1K_jaUwV9mw9qnzLJNp0yaSInTyIXmDLE';

interface EventDetailData extends CompatPageData {
  event: EventItem;
  joined: boolean;
  joinedAt: string;
  contact: string;
  tmplId: string;
  subscribeText: string;
}

Page({
  data: {
    ...compatDefaults(),
    event: EVENTS[0],
    joined: false,
    joinedAt: '',
    contact: '',
    tmplId: SUBSCRIBE_TMPL_ID,
    subscribeText: ''
  } as EventDetailData,

  onLoad(query: Record<string, string | undefined>) {
    initCompatPage(this);
    const id = query && query.id;
    const ev = EVENTS.filter((x) => x.id === id)[0] || EVENTS[0];
    this.setData({ event: ev });
  },

  onUnload() {
    disposeCompatPage(this, 'event-detail');
  },

  onContact(e: any) {
    this.setData({ contact: (e && e.detail && e.detail.value) || '' });
  },

  onJoin() {
    if (this.data.joined) return;
    this.setData({ joined: true, joinedAt: nowText() });
    wx.showToast({ title: '报名成功（本地 mock）', icon: 'none' });
  },

  goTicket() {
    wx.navigateTo({ url: '/pages/ticket/index?id=' + this.data.event.id });
  },

  onSubscribe() {
    this.requestSubscribe();
  },

  /** 真实调用 wx.requestSubscribeMessage，必须由用户点击手势触发。 */
  requestSubscribe(): Promise<SubscribeRecord> {
    const self = this;
    return new Promise((resolve) => {
      wx.requestSubscribeMessage({
        tmplIds: [SUBSCRIBE_TMPL_ID],
        success(res: any) {
          const r = res || {};
          const status = r[SUBSCRIBE_TMPL_ID] || 'unknown';
          const rec: SubscribeRecord = { ok: true, status: status, errMsg: '', tmplId: SUBSCRIBE_TMPL_ID, at: nowText() };
          recordSubscribe(self, rec);
          self.setData({ subscribeText: '模板 ' + SUBSCRIBE_TMPL_ID + ' -> ' + status });
          resolve(rec);
        },
        fail(err: any) {
          const rec: SubscribeRecord = {
            ok: false,
            status: '',
            errMsg: (err && err.errMsg) || 'unknown',
            tmplId: SUBSCRIBE_TMPL_ID,
            at: nowText()
          };
          recordSubscribe(self, rec);
          self.setData({ subscribeText: '失败：' + rec.errMsg });
          resolve(rec);
        }
      });
    });
  },

  onShareAppMessage() {
    const ev = this.data.event;
    const payload: SharePayload = {
      title: '【会员活动】' + ev.title + ' 报名开启',
      path: '/pages/event-detail/index?id=' + ev.id,
      imageUrl: '/assets/share-event.png'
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
      pageName: '活动详情与报名',
      slug: 'event-detail',
      path: 'pages/event-detail/index',
      inputSelector: '#ed-contact',
      share: true,
      subscribeTmplId: SUBSCRIBE_TMPL_ID
    });
  }
});
