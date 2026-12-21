import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  recordShare,
  recordShareAttempt,
  num,
  nowText,
  type CompatPageData,
  type PageCheckResult,
  type SharePayload
} from '../../utils/checks';
import { FEED, type FeedItem } from '../../utils/mock';

interface FeedData extends CompatPageData {
  list: FeedItem[];
  comment: string;
}

Page({
  data: {
    ...compatDefaults(),
    list: FEED,
    comment: ''
  } as FeedData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'feed');
  },

  onComment(e: any) {
    this.setData({ comment: (e && e.detail && e.detail.value) || '' });
  },

  onSend() {
    const text = (this.data.comment || '').trim();
    if (!text) return;
    const item: FeedItem = {
      id: 'f' + (this.data.list.length + 1) + '-' + Date.now(),
      author: '我（虚构）',
      time: '刚刚',
      content: text,
      likes: 0,
      image: '/assets/share-ticket.png'
    };
    this.setData({ list: [item].concat(this.data.list), comment: '' });
  },

  onLike(e: any) {
    const id = e.currentTarget.dataset.id;
    const list = this.data.list.map((it) => (it.id === id ? { ...it, likes: it.likes + 1 } : it));
    this.setData({ list: list });
  },

  onPullDownRefresh() {
    const list = this.data.list;
    const rotated = list.slice(1).concat(list.slice(0, 1));
    this.setData({
      list: rotated,
      refreshCount: num(this.data.refreshCount) + 1,
      lastRefreshAt: nowText()
    });
    setTimeout(() => {
      wx.stopPullDownRefresh();
    }, 300);
  },

  onShareAppMessage() {
    const payload: SharePayload = {
      title: '【会员动态】' + this.data.list[0].author + ' 的最新分享',
      path: '/pages/feed/index',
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
      pageName: '会员动态',
      slug: 'feed',
      path: 'pages/feed/index',
      inputSelector: '#feed-comment',
      pullDown: true,
      share: true
    });
  }
});
