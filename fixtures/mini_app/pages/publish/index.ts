import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  nowText,
  type CompatPageData,
  type PageCheckResult
} from '../../utils/checks';
import { PUBLISH_TYPES } from '../../utils/mock';

interface PublishForm {
  title: string;
  type: string;
  desc: string;
  budget: string;
}

interface PublishData extends CompatPageData {
  types: string[];
  typeIndex: number;
  formData: PublishForm;
  rules: Record<string, Array<Record<string, unknown>>>;
  submitted: boolean;
  submittedAt: string;
}

const RULES: Record<string, Array<Record<string, unknown>>> = {
  title: [{ required: true, message: '请填写标题' }],
  desc: [{ required: true, message: '请填写详细描述' }]
};

function emptyForm(): PublishForm {
  return { title: '', type: PUBLISH_TYPES[0], desc: '', budget: '' };
}

Page({
  data: {
    ...compatDefaults(),
    types: PUBLISH_TYPES,
    typeIndex: 0,
    formData: emptyForm(),
    rules: RULES,
    submitted: false,
    submittedAt: ''
  } as PublishData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'publish');
  },

  onTitle(e: any) {
    this.setData({ 'formData.title': (e && e.detail && e.detail.value) || '' });
  },

  onDesc(e: any) {
    this.setData({ 'formData.desc': (e && e.detail && e.detail.value) || '' });
  },

  onBudget(e: any) {
    this.setData({ 'formData.budget': (e && e.detail && e.detail.value) || '' });
  },

  onType(e: any) {
    const idx = Number((e && e.detail && e.detail.value) || 0);
    const safe = idx >= 0 && idx < this.data.types.length ? idx : 0;
    this.setData({ typeIndex: safe, 'formData.type': this.data.types[safe] });
  },

  submitForm() {
    const self = this;
    const form: any = (this as any).selectComponent ? (this as any).selectComponent('#pub-form') : null;
    if (form && typeof form.submit === 'function') {
      try {
        const ret = form.submit();
        if (ret && typeof ret.then === 'function') {
          ret.catch(() => {
            self.doSubmit();
          });
          return;
        }
      } catch (e) {
        /* 组件提交不可用时退回本地校验 */
      }
    }
    this.doSubmit();
  },

  onFormSubmit(e: any) {
    const d = (e && e.detail) || {};
    if (d.validateResult === true) {
      this.doSubmit();
      return;
    }
    wx.showToast({ title: d.firstError || '请检查表单', icon: 'none' });
  },

  doSubmit() {
    if (!this.data.formData.title) {
      wx.showToast({ title: '请填写标题', icon: 'none' });
      return;
    }
    this.setData({ submitted: true, submittedAt: nowText() });
    wx.showToast({ title: '已提交（本地 mock）', icon: 'none' });
  },

  resetForm() {
    this.setData({ formData: emptyForm(), typeIndex: 0, submitted: false, submittedAt: '' });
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
      pageName: '发布供需',
      slug: 'publish',
      path: 'pages/publish/index',
      inputSelector: '#pub-desc'
    });
  }
});
