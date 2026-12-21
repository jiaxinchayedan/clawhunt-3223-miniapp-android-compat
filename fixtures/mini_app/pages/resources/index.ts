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
import { RESOURCES, RESOURCE_TYPES, type ResourceItem } from '../../utils/mock';

interface ResourceTab {
  label: string;
  value: string;
  items: ResourceItem[];
}

interface ResourcesData extends CompatPageData {
  keyword: string;
  activeType: string;
  tabs: ResourceTab[];
}

function filterList(type: string, keyword: string): ResourceItem[] {
  const kw = (keyword || '').trim();
  return RESOURCES.filter((r) => {
    const typeOk = type === '全部' || r.type === type;
    const kwOk = !kw || r.name.indexOf(kw) >= 0 || r.desc.indexOf(kw) >= 0;
    return typeOk && kwOk;
  });
}

function buildTabs(keyword: string): ResourceTab[] {
  return RESOURCE_TYPES.map((t) => ({ label: t, value: t, items: filterList(t, keyword) }));
}

Page({
  data: {
    ...compatDefaults(),
    keyword: '',
    activeType: '全部',
    tabs: buildTabs('')
  } as ResourcesData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'resources');
  },

  onKeyword(e: any) {
    const kw = (e && e.detail && e.detail.value) || '';
    this.setData({ keyword: kw, tabs: buildTabs(kw) });
  },

  onTypeChange(e: any) {
    const v = (e && e.detail && e.detail.value) || '全部';
    this.setData({ activeType: v });
  },

  goPublish() {
    wx.navigateTo({ url: '/pages/publish/index' });
  },

  goMap() {
    wx.navigateTo({ url: '/pages/map/index' });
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
      pageName: '资源大厅',
      slug: 'resources',
      path: 'pages/resources/index',
      tab: true,
      inputSelector: '#res-search'
    });
  }
});
