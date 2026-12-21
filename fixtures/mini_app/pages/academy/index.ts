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
import { COURSES, COURSE_CATEGORIES, type CourseItem } from '../../utils/mock';

interface CourseTab {
  label: string;
  value: string;
  items: CourseItem[];
}

interface AcademyData extends CompatPageData {
  activeCategory: string;
  tabs: CourseTab[];
}

function buildTabs(): CourseTab[] {
  return COURSE_CATEGORIES.map((c) => ({
    label: c,
    value: c,
    items: c === '全部' ? COURSES : COURSES.filter((x) => x.category === c)
  }));
}

Page({
  data: {
    ...compatDefaults(),
    activeCategory: '全部',
    tabs: buildTabs()
  } as AcademyData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'academy');
  },

  onCategoryChange(e: any) {
    const v = (e && e.detail && e.detail.value) || '全部';
    this.setData({ activeCategory: v });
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
      pageName: '学院',
      slug: 'academy',
      path: 'pages/academy/index'
    });
  }
});
