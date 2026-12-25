/**
 * 版本更新 —— 端点、展示链接与阶段文案常量。
 * 检查与更新由同源后端 /api/update/* 完成；这里只放纯常量，不依赖 Vue / DOM / 网络。
 */

export const GITHUB_REPO = 'xgs87762GH/log-viewer'
export const GITHUB_RELEASE_PAGE = `https://github.com/${GITHUB_REPO}/releases`
export const GITHUB_TAGS_PAGE = `https://github.com/${GITHUB_REPO}/tags`

export const UPDATE_CHECK_API = '/api/update/check'
export const UPDATE_APPLY_API = '/api/update/apply'
export const UPDATE_STATUS_API = '/api/update/status'
export const UPDATE_ROLLBACK_API = '/api/update/rollback'

export const UPDATE_PHASE_LABELS = {
  idle: '空闲',
  queued: '更新任务排队中',
  downloading: '下载更新包',
  verifying: '校验更新包',
  extracting: '解压更新包',
  backing_up: '备份当前版本',
  stopping: '停止服务',
  replacing: '替换程序文件',
  starting: '启动新版本',
  health_checking: '健康检查',
  rolling_back: '回滚中',
  done: '更新完成',
  failed: '更新失败',
  rolled_back: '已回滚',
}

export const UPDATE_ACTIVE_PHASES = [
  'queued', 'downloading', 'verifying', 'extracting', 'backing_up',
  'stopping', 'replacing', 'starting', 'health_checking', 'rolling_back',
]

export const UPDATE_TERMINAL_PHASES = ['done', 'failed', 'rolled_back']
