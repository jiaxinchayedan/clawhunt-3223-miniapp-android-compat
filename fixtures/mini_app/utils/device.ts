/** 机型留痕：全部取自 wx.getDeviceInfo / wx.getAppBaseInfo / wx.getWindowInfo，不写死假数据。 */

export interface DeviceSnapshot {
  model: string;
  brand: string;
  platform: string;
  system: string;
  wechatVersion: string;
  sdkVersion: string;
  pixelRatio: number;
  window: { width: number; height: number };
  screen: { width: number; height: number };
  safeArea: { top: number; left: number; right: number; bottom: number; width: number; height: number };
  fontSizeSetting: number;
  fontSizeScaleFactor: number;
}

type Bag = Record<string, unknown>;

function bag(v: unknown): Bag {
  return v && typeof v === 'object' ? (v as Bag) : {};
}

function num(v: unknown): number {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

function text(v: unknown): string {
  return v === undefined || v === null ? '' : String(v);
}

export function readDeviceSnapshot(): DeviceSnapshot {
  let system: Bag = {};
  let win: Bag = {};
  let app: Bag = {};
  let dev: Bag = {};
  try {
    system = bag(wx.getSystemInfoSync());
  } catch (e) {
    system = {};
  }
  try {
    win = typeof wx.getWindowInfo === 'function' ? bag(wx.getWindowInfo()) : {};
  } catch (e) {
    win = {};
  }
  try {
    app = typeof wx.getAppBaseInfo === 'function' ? bag(wx.getAppBaseInfo()) : {};
  } catch (e) {
    app = {};
  }
  try {
    dev = typeof wx.getDeviceInfo === 'function' ? bag(wx.getDeviceInfo()) : {};
  } catch (e) {
    dev = {};
  }

  const pick = (key: string): unknown => {
    const sources: Bag[] = [win, app, dev, system];
    for (let i = 0; i < sources.length; i++) {
      const v = sources[i][key];
      if (v !== undefined && v !== null) return v;
    }
    return undefined;
  };

  const sa = bag(pick('safeArea'));
  const windowWidth = num(pick('windowWidth'));
  const windowHeight = num(pick('windowHeight'));
  const screenWidth = num(pick('screenWidth')) || windowWidth;
  const screenHeight = num(pick('screenHeight')) || windowHeight;

  return {
    model: text(pick('model')),
    brand: text(pick('brand')),
    platform: text(pick('platform')),
    system: text(pick('system')),
    wechatVersion: text(pick('version')),
    sdkVersion: text(pick('SDKVersion')),
    pixelRatio: num(pick('pixelRatio')),
    window: { width: windowWidth, height: windowHeight },
    screen: { width: screenWidth, height: screenHeight },
    safeArea: {
      top: num(sa.top),
      left: num(sa.left),
      right: num(sa.right),
      bottom: num(sa.bottom),
      width: num(sa.width),
      height: num(sa.height)
    },
    fontSizeSetting: num(pick('fontSizeSetting')),
    fontSizeScaleFactor: num(pick('fontSizeScaleFactor'))
  };
}

/** 页面底部留痕栏文案：机型 / 系统 / 微信版本 / SDK / 窗口尺寸。 */
export function traceLine(d: DeviceSnapshot): string {
  return (
    '机型 ' + (d.model || '未知') +
    ' · 系统 ' + (d.system || '未知') +
    ' · 微信 ' + (d.wechatVersion || '未知') +
    ' · SDK ' + (d.sdkVersion || '未知') +
    ' · 窗口 ' + d.window.width + '×' + d.window.height
  );
}
