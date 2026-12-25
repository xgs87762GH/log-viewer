/**
 * 配置后端错误文案 —— 纯函数，供导入导出与服务管理共用。
 */
export function describeConfigBackendError(e) {
  if (e?.status === 403) return '当前 IP 不在统计白名单，服务配置不可读写'
  return `后端配置接口不可用：${e?.message || String(e)}`
}
