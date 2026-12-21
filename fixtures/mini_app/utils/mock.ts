/** 全部为虚构测试数据，不对应任何真实企业、个人、活动或金额。 */

export interface ResourceItem {
  id: string;
  name: string;
  type: string;
  city: string;
  price: string;
  desc: string;
}

export interface MapPoint {
  id: number;
  latitude: number;
  longitude: number;
  title: string;
  callout: string;
}

export interface EventItem {
  id: string;
  title: string;
  date: string;
  place: string;
  fee: string;
  joined: number;
  cover: string;
  height: number;
}

export interface FeedItem {
  id: string;
  author: string;
  time: string;
  content: string;
  likes: number;
  image: string;
}

export interface CourseItem {
  id: string;
  title: string;
  duration: string;
  category: string;
}

export interface HomeEntry {
  name: string;
  slug: string;
  path: string;
  tab: boolean;
  icon: string;
}

export const RESOURCE_TYPES: string[] = ['全部', '专业服务', '技术服务', '设计服务', '供应链', '人力资源'];

export const RESOURCES: ResourceItem[] = [
  { id: 'r1', name: '栖云咨询 · 法务顾问', type: '专业服务', city: '杭州', price: '面议', desc: '提供合同审阅与合规体检，支持线上预约。' },
  { id: 'r2', name: '禾木科技 · 云资源代办', type: '技术服务', city: '上海', price: '3000 分/次', desc: '资源开通、备案协助与成本巡检。' },
  { id: 'r3', name: '青梧设计 · 品牌视觉', type: '设计服务', city: '深圳', price: '面议', desc: '品牌手册、展会物料与数字展厅设计。' },
  { id: 'r4', name: '朔风物流 · 同城配送', type: '供应链', city: '广州', price: '1200 分/单', desc: '同城当日达，支持批量结算。' },
  { id: 'r5', name: '澄川财税 · 代理记账', type: '专业服务', city: '成都', price: '面议', desc: '小微企业账务托管与税务申报。' },
  { id: 'r6', name: '陌上人力 · 招聘外包', type: '人力资源', city: '南京', price: '面议', desc: '岗位寻访、面试代筛与入职跟进。' }
];

export const MAP_POINTS: MapPoint[] = [
  { id: 1, latitude: 30.2741, longitude: 120.1551, title: '栖云咨询', callout: '专业服务 · 1.2km' },
  { id: 2, latitude: 30.2601, longitude: 120.1701, title: '禾木科技', callout: '技术服务 · 2.8km' },
  { id: 3, latitude: 30.2881, longitude: 120.1321, title: '青梧设计', callout: '设计服务 · 3.5km' }
];

export const EVENTS: EventItem[] = [
  { id: 'e1', title: '春季产业对接会', date: '2026-03-18 14:00', place: 'A 座 3 层多功能厅', fee: '免费', joined: 42, cover: '#2f6bff', height: 260 },
  { id: 'e2', title: '出海合规闭门研讨', date: '2026-03-25 19:30', place: '线上直播', fee: '99 分', joined: 17, cover: '#12b886', height: 180 },
  { id: 'e3', title: '会员企业开放日', date: '2026-04-02 10:00', place: 'B 座 1 层路演区', fee: '免费', joined: 88, cover: '#f76707', height: 300 },
  { id: 'e4', title: '融资路演第 7 期', date: '2026-04-11 15:00', place: 'A 座 5 层会议厅', fee: '免费', joined: 31, cover: '#ae3ec9', height: 200 },
  { id: 'e5', title: '财税新政解读', date: '2026-04-16 20:00', place: '线上直播', fee: '免费', joined: 120, cover: '#1098ad', height: 240 },
  { id: 'e6', title: '供应链撮合专场', date: '2026-04-22 14:30', place: 'B 座 2 层洽谈区', fee: '免费', joined: 26, cover: '#e03131', height: 280 },
  { id: 'e7', title: '知识产权工作坊', date: '2026-05-06 14:00', place: 'A 座 2 层培训室', fee: '199 分', joined: 19, cover: '#5c7cfa', height: 170 },
  { id: 'e8', title: '会员企业联合招聘日', date: '2026-05-13 09:30', place: 'B 座 1 层大厅', fee: '免费', joined: 64, cover: '#0ca678', height: 320 },
  { id: 'e9', title: '数据合规自查营', date: '2026-05-20 19:00', place: '线上直播', fee: '免费', joined: 45, cover: '#f59f00', height: 210 },
  { id: 'e10', title: '年中资源盘点会', date: '2026-06-03 15:00', place: 'A 座 3 层多功能厅', fee: '免费', joined: 73, cover: '#7048e8', height: 250 }
];

export const FEED: FeedItem[] = [
  { id: 'f1', author: '栖云咨询', time: '10 分钟前', content: '整理了一份合同审阅清单，共 18 项，需要的会员企业可以在评论区留言。', likes: 12, image: '/assets/share-event.png' },
  { id: 'f2', author: '禾木科技', time: '1 小时前', content: '本周完成 3 家会员企业的云资源成本巡检，平均节省 12%。', likes: 8, image: '/assets/share-ticket.png' },
  { id: 'f3', author: '青梧设计', time: '昨天', content: '新的品牌手册模板已上传学院，欢迎取用。', likes: 21, image: '/assets/share-event.png' }
];

export const COURSE_CATEGORIES: string[] = ['全部', '入门', '运营', '合规'];

export const COURSES: CourseItem[] = [
  { id: 'c1', title: '会员企业入驻流程', duration: '12 分钟', category: '入门' },
  { id: 'c2', title: '如何发布一条有效供需', duration: '8 分钟', category: '运营' },
  { id: 'c3', title: '活动报名与签到', duration: '6 分钟', category: '入门' },
  { id: 'c4', title: '资源对接的跟进节奏', duration: '15 分钟', category: '运营' },
  { id: 'c5', title: '合同条款常见风险', duration: '18 分钟', category: '合规' },
  { id: 'c6', title: '数据合规自查要点', duration: '10 分钟', category: '合规' }
];

export const STEWARD_REPLIES: string[] = [
  '收到，我帮您查一下资源库里匹配的企业。',
  '已为您预约本周四下午的洽谈时段，确认后会通过订阅消息通知您。',
  '这个问题我记录到工单里，稍后由顾问跟进。'
];

export const PUBLISH_TYPES: string[] = ['找资源', '找合作', '找场地', '招人', '其他'];

export const HOME_ENTRIES: HomeEntry[] = [
  { name: '资源大厅', slug: 'resources', path: '/pages/resources/index', tab: true, icon: '🗂' },
  { name: '资源地图', slug: 'map', path: '/pages/map/index', tab: false, icon: '🗺' },
  { name: '发布供需', slug: 'publish', path: '/pages/publish/index', tab: false, icon: '📝' },
  { name: '活动瀑布流', slug: 'events', path: '/pages/events/index', tab: false, icon: '🎪' },
  { name: '活动详情与报名', slug: 'event-detail', path: '/pages/event-detail/index', tab: false, icon: '🎟' },
  { name: '电子票', slug: 'ticket', path: '/pages/ticket/index', tab: false, icon: '🎫' },
  { name: '会员动态', slug: 'feed', path: '/pages/feed/index', tab: false, icon: '💬' },
  { name: '学院', slug: 'academy', path: '/pages/academy/index', tab: false, icon: '🎓' },
  { name: '我的', slug: 'mine', path: '/pages/mine/index', tab: true, icon: '👤' },
  { name: '认证', slug: 'verify', path: '/pages/verify/index', tab: false, icon: '✅' },
  { name: '管家对话', slug: 'steward', path: '/pages/steward/index', tab: false, icon: '🧑‍💼' }
];
