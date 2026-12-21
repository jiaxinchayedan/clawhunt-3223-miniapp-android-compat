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
import { STEWARD_REPLIES } from '../../utils/mock';

interface ChatMessage {
  id: string;
  self: boolean;
  text: string;
  time: string;
}

interface StewardData extends CompatPageData {
  messages: ChatMessage[];
  draft: string;
  toView: string;
}

let seq = 0;
function mid(): string {
  seq += 1;
  return 'm' + seq;
}

Page({
  data: {
    ...compatDefaults(),
    messages: [
      {
        id: mid(),
        self: false,
        text: '您好，我是会员管家（虚构演示）。需要对接资源或报名活动都可以问我。',
        time: '刚刚'
      }
    ],
    draft: '',
    toView: ''
  } as StewardData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'steward');
  },

  onDraft(e: any) {
    this.setData({ draft: (e && e.detail && e.detail.value) || '' });
  },

  push(isSelf: boolean, text: string) {
    const id = mid();
    const list = this.data.messages.concat([{ id: id, self: isSelf, text: text, time: nowText() }]);
    this.setData({ messages: list, toView: id });
  },

  onSend() {
    const text = (this.data.draft || '').trim();
    if (!text) return;
    const self = this;
    this.push(true, text);
    this.setData({ draft: '' });
    setTimeout(() => {
      const reply = STEWARD_REPLIES[self.data.messages.length % STEWARD_REPLIES.length];
      self.push(false, reply);
    }, 300);
  },

  onQuick() {
    this.setData({ draft: '帮我找一家能做合同审阅的服务商' });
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
      pageName: '管家对话',
      slug: 'steward',
      path: 'pages/steward/index',
      inputSelector: '#st-input'
    });
  }
});
