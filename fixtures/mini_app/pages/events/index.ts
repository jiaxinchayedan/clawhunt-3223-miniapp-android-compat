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
import { EVENTS, type EventItem } from '../../utils/mock';

interface EventsData extends CompatPageData {
  leftCol: EventItem[];
  rightCol: EventItem[];
}

function split(list: EventItem[]): { leftCol: EventItem[]; rightCol: EventItem[] } {
  const left: EventItem[] = [];
  const right: EventItem[] = [];
  let lh = 0;
  let rh = 0;
  list.forEach((it) => {
    if (lh <= rh) {
      left.push(it);
      lh += it.height;
    } else {
      right.push(it);
      rh += it.height;
    }
  });
  return { leftCol: left, rightCol: right };
}

Page({
  data: {
    ...compatDefaults(),
    ...split(EVENTS)
  } as EventsData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'events');
  },

  onPullDownRefresh() {
    const rotated = EVENTS.slice(1).concat(EVENTS.slice(0, 1));
    this.setData({
      ...split(rotated),
      refreshCount: num(this.data.refreshCount) + 1,
      lastRefreshAt: nowText()
    });
    setTimeout(() => {
      wx.stopPullDownRefresh();
    }, 300);
  },

  goDetail(e: any) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({ url: '/pages/event-detail/index?id=' + id });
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
      pageName: '活动瀑布流',
      slug: 'events',
      path: 'pages/events/index',
      pullDown: true,
      fluency: { canvasId: 'fps-canvas' }
    });
  }
});
