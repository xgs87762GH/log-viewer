/**
 * 设置页分区与选项 —— 唯一配置源。
 * 纯常量：不依赖 Vue / DOM / 网络；组件与测试共用。
 */

/**
 * 设置页顶部 Tab 顺序（布局：顶部 Tab + 外观内二级分段）；id 同时作为 DOM id 后缀。
 * component 指向 settings/ 下的分区组件，props 声明该分区需要的入参：
 * 新增分区只需放一个 Settings*.vue 并在这里加一项，模板与测试都不用改。
 */
export const SETTINGS_SECTIONS = [
  {
    id: 'appearance',
    icon: 'MagicStick',
    component: 'SettingsAppearance',
    props: { draft: true, themes: true, update: true },
    label: '外观',
    title: '外观与主题',
    desc: '站点主题与日志内容主题各自独立，用右侧分段切换',
    hint: '站点主题决定壳层，日志主题只决定日志阅读区',
  },
  {
    id: 'typography',
    icon: 'EditPen',
    component: 'SettingsTypography',
    props: { draft: true },
    label: '字体',
    title: '字体与排版',
    desc: '界面字体、日志字体、基础字号与行高',
    hint: '日志字体仅影响日志阅读区',
  },
  {
    id: 'behavior',
    icon: 'Operation',
    component: 'SettingsBehavior',
    props: { draft: true },
    label: '行为',
    title: '阅读与加载行为',
    desc: '滚动、换行、折叠阈值与日志拉取上限',
    hint: '最大行数与尾部下载变化会重新拉取日志',
  },
  {
    id: 'services',
    icon: 'Connection',
    component: 'SettingsServices',
    props: {},
    label: '服务',
    title: '环境与服务管理',
    desc: '新增、编辑或删除环境及其服务，保存到 config/logs.json 后立即生效',
    hint: '写入前自动备份；需要统计白名单 IP 权限',
  },
  {
    id: 'config',
    icon: 'Box',
    component: 'SettingsConfigTransfer',
    props: {},
    label: '配置',
    title: '配置导入与导出',
    desc: '备份服务清单与本地偏好，或迁移到另一台机器',
    hint: '服务配置需统计白名单权限',
  },
  {
    id: 'update',
    icon: 'Download',
    component: 'SettingsUpdate',
    props: {},
    label: '更新',
    title: '版本与更新',
    desc: '检查新版本并在线安装，自动备份与失败回滚，本地配置与数据始终保留',
    hint: '更新会短暂停止服务并自动重启',
  },
]

/** 环境图标推荐集：风格统一、按环境用途区分，设置页「服务」可一键选择或继续手填 */
export const ENV_ICON_OPTIONS = [
  '💻', '🔬', '🧩', '🚀', '🛡️', '📦', '🌐', '☁️', '⚙️', '🗄️', '🧪', '✨',
]

/** 覆盖 THEMES.dark.colors（即 DEFAULTS.colors）的全部键 */
export const colorLabels = {
  bg: '页面背景', s1: '侧边栏', s2: '卡片 / 工具栏', bd: '边框', bd2: '强调边框',
  t1: '主文字', t2: '次要文字', t3: '辅助文字', ac: '强调色', ac2: '强调渐变',
  info: 'INFO', warn: 'WARN', err: 'ERROR', dbg: 'DEBUG', trc: 'TRACE',
}

/** 日志主题 14 个 token 的标签，键与 themes.js 的 LOG_TOKEN_KEYS 一致 */
export const logColorLabels = {
  bg: '日志背景', fg: '正文', muted: '时间戳 / 堆栈', num: '行号',
  info: 'INFO', warn: 'WARN', err: 'ERROR', dbg: 'DEBUG', trc: 'TRACE',
  sqlTag: 'SQL 标签', sqlKw: 'SQL 关键字', sqlStr: 'SQL 字符串', res: '结果 / 状态', hl: '搜索命中',
}

export const fontOptions = {
  ui: [
    "-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif",
    "'Microsoft YaHei',sans-serif",
    'system-ui,sans-serif',
  ],
  log: [
    "Consolas,'Courier New','Microsoft YaHei',monospace",
    'Consolas,monospace',
    'monospace',
  ],
}

export const sizeOptions = {
  base: ['12px', '13px', '14px', '15px', '16px'],
  log: ['11px', '12px', '13px', '14px', '15px'],
  lh: ['1.4', '1.5', '1.65', '1.8', '2.0'],
}
