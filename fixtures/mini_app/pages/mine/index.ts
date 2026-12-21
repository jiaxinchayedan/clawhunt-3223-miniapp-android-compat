import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  type CompatPageData,
  type PageCheckResult
} from '../../utils/checks';
import { getCompatApp } from '../../utils/app-state';

interface MineData extends CompatPageData {
  nickname: string;
  company: string;
  verified: boolean;
}

Page({
  data: {
    ...compatDefaults(),
    nickname: '演示会员',
    company: '栖云咨询',
    verified: false
  } as MineData,

  onLoad() {
    initCompatPage(this);
  },

  onShow() {
    const app = getCompatApp();
    if (app) {
      this.setData({ verified: !!app.globalData.verified });
    }
  },

  onUnload() {
    disposeCompatPage(this, 'mine');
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
      pageName: '我的',
      slug: 'mine',
      path: 'pages/mine/index',
      tab: true
    });
  }
});
