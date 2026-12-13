var compat = require('../../utils/compat.js');

Page({
  data: {
    page: '发布供需',
    slug: 'publish',
    route: 'pages/publish/index',
    hasInput: true,
    hasMap: false,
    hasScan: false,
    hasUpload: true,
    hasSubscribe: false,
    focusCheck: '',
    items: ['虚构条目 A', '虚构条目 B', '虚构条目 C', '虚构条目 D', '虚构条目 E'],
    checks: null
  },
  onShow: function () {
    this.runChecks();
  },
  onPullDownRefresh: function () {
    this.runChecks();
    wx.stopPullDownRefresh();
  },
  onShareAppMessage: function () {
    return {
      title: '发布供需 · 会员端（虚构测试数据）',
      path: '/pages/publish/index',
      imageUrl: '/static/share-publish.png'
    };
  },
  onScan: function () {
    wx.scanCode({ success: function () {}, fail: function () {} });
  },
  onUpload: function () {
    wx.chooseMedia({ count: 1, mediaType: ['image'], success: function () {}, fail: function () {} });
  },
  onSubscribe: function () {
    var app = getApp();
    wx.requestSubscribeMessage({
      tmplIds: [app.globalData.subscribeTmplId],
      success: function () {},
      fail: function () {}
    });
  },
  runChecks: function () {
    var r = compat.run(this.data, this.onShareAppMessage.bind(this));
    this.setData({ checks: r.checks });
    compat.cache(this.data.route, r);
    return r;
  },
  prepareForCheck: function (key) {
    this.setData({ focusCheck: key });
    return key;
  }
});
