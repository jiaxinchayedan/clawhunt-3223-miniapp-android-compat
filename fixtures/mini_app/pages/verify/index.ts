import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  recordUpload,
  num,
  nowText,
  type CompatPageData,
  type PageCheckResult,
  type UploadRecord
} from '../../utils/checks';
import { saveAssetToAlbum } from '../../utils/album';
import { getCompatApp } from '../../utils/app-state';

interface VerifyForm {
  company: string;
  contact: string;
  phone: string;
  note: string;
}

interface VerifyData extends CompatPageData {
  formData: VerifyForm;
  rules: Record<string, Array<Record<string, unknown>>>;
  submitText: string;
  uploadText: string;
  previewPath: string;
  sampleSavedText: string;
}

const RULES: Record<string, Array<Record<string, unknown>>> = {
  company: [{ required: true, message: '请填写企业名称' }],
  contact: [{ required: true, message: '请填写联系人' }],
  phone: [{ required: true, message: '请填写手机号' }]
};

function emptyForm(): VerifyForm {
  return { company: '', contact: '', phone: '', note: '' };
}

Page({
  data: {
    ...compatDefaults(),
    formData: emptyForm(),
    rules: RULES,
    submitText: '',
    uploadText: '',
    previewPath: '',
    sampleSavedText: ''
  } as VerifyData,

  onLoad() {
    initCompatPage(this);
  },

  onUnload() {
    disposeCompatPage(this, 'verify');
  },

  onCompany(e: any) {
    this.setData({ 'formData.company': (e && e.detail && e.detail.value) || '' });
  },

  onContact(e: any) {
    this.setData({ 'formData.contact': (e && e.detail && e.detail.value) || '' });
  },

  onPhone(e: any) {
    this.setData({ 'formData.phone': (e && e.detail && e.detail.value) || '' });
  },

  onNote(e: any) {
    this.setData({ 'formData.note': (e && e.detail && e.detail.value) || '' });
  },

  submitForm() {
    const self = this;
    const form: any = (this as any).selectComponent ? (this as any).selectComponent('#vf-form') : null;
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
    if (!this.data.formData.company) {
      wx.showToast({ title: '请填写企业名称', icon: 'none' });
      return;
    }
    const app = getCompatApp();
    if (app) app.globalData.verified = true;
    this.setData({ submitText: '已提交（本地 mock）：' + nowText() });
  },

  /** 真实选图 + 真实压缩：wx.chooseMedia -> wx.compressImage -> 读取压缩后字节数。 */
  onUpload() {
    const self = this;
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sizeType: ['original'],
      success(res: any) {
        const file = res && res.tempFiles && res.tempFiles[0];
        if (!file) {
          const rec: UploadRecord = { ok: false, originalBytes: 0, compressedBytes: 0, errMsg: '未取到文件', at: nowText() };
          recordUpload(self, rec);
          self.setData({ uploadText: '失败：未取到文件' });
          return;
        }
        const originalBytes = num(file.size);
        wx.compressImage({
          src: file.tempFilePath,
          quality: 60,
          success(c: any) {
            const fs = wx.getFileSystemManager();
            fs.getFileInfo({
              filePath: c.tempFilePath,
              success(info: any) {
                const rec: UploadRecord = {
                  ok: true,
                  originalBytes: originalBytes,
                  compressedBytes: num(info && info.size),
                  errMsg: '',
                  at: nowText()
                };
                recordUpload(self, rec);
                self.setData({
                  previewPath: c.tempFilePath,
                  uploadText: '已压缩：原 ' + rec.originalBytes + ' 字节 -> 压缩后 ' + rec.compressedBytes + ' 字节'
                });
              },
              fail(err: any) {
                const rec: UploadRecord = {
                  ok: false,
                  originalBytes: originalBytes,
                  compressedBytes: 0,
                  errMsg: '压缩完成但未取到压缩后大小：' + ((err && err.errMsg) || 'unknown'),
                  at: nowText()
                };
                recordUpload(self, rec);
                self.setData({ uploadText: rec.errMsg });
              }
            });
          },
          fail(err: any) {
            const rec: UploadRecord = {
              ok: false,
              originalBytes: originalBytes,
              compressedBytes: 0,
              errMsg: (err && err.errMsg) || 'unknown',
              at: nowText()
            };
            recordUpload(self, rec);
            self.setData({ uploadText: '压缩失败：' + rec.errMsg });
          }
        });
      },
      fail(err: any) {
        const rec: UploadRecord = {
          ok: false,
          originalBytes: 0,
          compressedBytes: 0,
          errMsg: (err && err.errMsg) || 'unknown',
          at: nowText()
        };
        recordUpload(self, rec);
        self.setData({ uploadText: '选图失败：' + rec.errMsg });
      }
    });
  },

  /** 把一张示例图存进系统相册，保证真机相册里一定有可选的图片。 */
  onSaveSample() {
    const self = this;
    saveAssetToAlbum('/assets/share-event.png').then((r) => {
      self.setData({ sampleSavedText: r.ok ? '示例图已存入系统相册' : '存入相册失败：' + r.errMsg });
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
      pageName: '认证',
      slug: 'verify',
      path: 'pages/verify/index',
      inputSelector: '#vf-company',
      upload: true
    });
  }
});
