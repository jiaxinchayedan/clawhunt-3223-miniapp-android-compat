import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  measureFps,
  fluencySampleMs,
  num,
  nowText,
  type CompatPageData,
  type PageCheckResult,
  type FluencyRecord
} from '../../utils/checks';
import { HOME_ENTRIES, RESOURCES, type HomeEntry, type ResourceItem } from '../../utils/mock';

interface HomeData extends CompatPageData {
  banners: string[];
  entries: HomeEntry[];
  list: ResourceItem[];
  keyword: string;
}

Page({
  data: {
    ...compatDefaults(),
    banners: ['/assets/share-event.png', '/assets/share-ticket.png'],
    entries: HOME_ENTRIES,
    list: RESOURCES.slice(0, 4),
    keyword: ''
  } as HomeData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'home');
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

  onKeyword(e: any) {
    this.setData({ keyword: (e && e.detail && e.detail.value) || '' });
  },

  onSearchSubmit(e: any) {
    const kw = (e && e.detail && e.detail.value) || this.data.keyword || '';
    wx.showToast({ title: '搜索：' + (kw || '空'), icon: 'none' });
  },

  onMeasureFps() {
    measureFps(this, 'fps-canvas', fluencySampleMs()).then((rec: FluencyRecord) => {
      this.setData({ fluencyRecord: rec });
      wx.showToast({ title: 'fps ' + rec.fps, icon: 'none' });
    });
  },

  onGestureTouch() {
    markGestureTouch(this);
  },

  onGestureScroll() {
    markGestureScroll(this);
  },

  onSelfCheck() {
    this.runChecks()
      .then((r) => {
        wx.showToast({ title: r.slug + ' 自检完成', icon: 'none' });
      })
      .catch((err) => {
        wx.showToast({ title: '自检异常：' + String(err), icon: 'none' });
      });
  },

  runChecks(): Promise<PageCheckResult> {
    return runPageChecks(this, {
      pageName: '首页',
      slug: 'home',
      path: 'pages/home/index',
      tab: true,
      inputSelector: '#home-search',
      pullDown: true,
      fluency: { canvasId: 'fps-canvas' }
    });
  }
});
