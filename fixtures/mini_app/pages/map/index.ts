import {
  compatDefaults,
  runPageChecks,
  initCompatPage,
  disposeCompatPage,
  markGestureTouch,
  markGestureScroll,
  num,
  type CompatPageData,
  type PageCheckResult
} from '../../utils/checks';
import { MAP_POINTS } from '../../utils/mock';

interface MapMarker {
  id: number;
  latitude: number;
  longitude: number;
  title: string;
  iconPath: string;
  width: number;
  height: number;
  callout: { content: string; display: string; padding: number; borderRadius: number };
}

interface MapData extends CompatPageData {
  latitude: number;
  longitude: number;
  mapScale: number;
  markers: MapMarker[];
  pickedTitle: string;
  pickedCallout: string;
  mapReadyAt: number;
}

const MARKERS: MapMarker[] = MAP_POINTS.map((p) => ({
  id: p.id,
  latitude: p.latitude,
  longitude: p.longitude,
  title: p.title,
  iconPath: '/assets/marker.png',
  width: 28,
  height: 28,
  callout: { content: p.callout, display: 'ALWAYS', padding: 6, borderRadius: 6 }
}));

Page({
  data: {
    ...compatDefaults(),
    latitude: 30.2741,
    longitude: 120.1551,
    mapScale: 14,
    markers: MARKERS,
    pickedTitle: '',
    pickedCallout: '',
    mapReadyAt: 0
  } as MapData,

  onLoad() {
    initCompatPage(this);
  },

  onReady() {
    this.setData({ mapReadyAt: Date.now() });
  },

  onUnload() {
    disposeCompatPage(this, 'map');
  },

  onRegionChange(e: any) {
    const d = (e && e.detail) || {};
    const causedBy = d.causedBy;
    const patch: Record<string, unknown> = { regionChangeCount: num(this.data.regionChangeCount) + 1 };
    if (causedBy === 'gesture') {
      patch.regionGestureCount = num(this.data.regionGestureCount) + 1;
      patch.regionCausedBySeen = true;
    } else if (causedBy === 'update') {
      patch.regionUpdateCount = num(this.data.regionUpdateCount) + 1;
      patch.regionCausedBySeen = true;
    }
    this.setData(patch);
  },

  onMarkerTap(e: any) {
    const raw = (e && e.detail && e.detail.markerId) || (e && e.markerId) || 0;
    const id = Number(raw);
    const m = this.data.markers.filter((x) => x.id === id)[0];
    if (m) {
      this.setData({ pickedTitle: m.title, pickedCallout: m.callout.content });
    }
    wx.showToast({ title: m ? '标记：' + m.title : '标记 ' + id, icon: 'none' });
  },

  onMapUpdated() {
    const patch: Record<string, unknown> = { mapUpdatedCount: num(this.data.mapUpdatedCount) + 1 };
    if (this.data.mapFirstUpdatedMs === null) {
      patch.mapFirstUpdatedMs = Date.now() - num(this.data.mapReadyAt);
    }
    this.setData(patch);
  },

  onMapTap() {
    /* 点击地图空白处不计入手势计数 */
  },

  zoomIn() {
    this.setData({ mapScale: Math.min(20, num(this.data.mapScale) + 1) });
  },

  zoomOut() {
    this.setData({ mapScale: Math.max(5, num(this.data.mapScale) - 1) });
  },

  resetCenter() {
    this.setData({ latitude: 30.2741, longitude: 120.1551, mapScale: 14 });
  },

  onFocusMarker(e: any) {
    const id = Number(e.currentTarget.dataset.id);
    const m = this.data.markers.filter((x) => x.id === id)[0];
    if (m) {
      this.setData({
        latitude: m.latitude,
        longitude: m.longitude,
        pickedTitle: m.title,
        pickedCallout: m.callout.content
      });
    }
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
      pageName: '资源地图',
      slug: 'map',
      path: 'pages/map/index',
      mapSelector: '#res-map'
    });
  }
});
