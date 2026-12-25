import test from 'node:test'
import assert from 'node:assert/strict'
import {
  environmentList,
  countConfig,
  makeEnvironmentDraft,
  validateEnvironmentDraft,
  applyEnvironment,
  removeEnvironment,
  makeServiceDraft,
  validateServiceDraft,
  applyService,
  removeService,
  splitHosts,
} from '../src/utils/logsConfig.js'
import { describeConfigBackendError } from '../src/utils/configError.js'

function sampleConfig() {
  return {
    baseUrl: 'https://logindex.example.com',
    customTop: { keep: true },
    environments: {
      DEV: {
        label: '开发环境',
        icon: '🔧',
        mro: [{ label: 'MRS', url: 'https://mro.example.com/' }],
        customEnvField: 1,
        services: [
          {
            module: '示例服务',
            host: '10.0.0.1',
            app: 'demo-app',
            levels: ['INFO', 'WARN', 'ERROR', 'DEBUG', 'TRACE'],
          },
          {
            module: '多实例',
            host: '10.0.0.1',
            hosts: ['10.0.0.1', '10.0.0.2', '10.0.0.3'],
            app: 'multi',
            baseUrl: 'http://10.0.0.1:5900',
            urlStyle: 'app',
            logFile: { active: '{level}.log', archive: '{level}.{date}.log', custom: 'keep' },
            levels: ['INFO', 'ERROR'],
            customSvcField: 'keep',
          },
        ],
      },
      TEST: { label: '测试环境', services: [] },
    },
  }
}

test('环境与服务统计及列表', () => {
  const cfg = sampleConfig()
  assert.deepEqual(environmentList(cfg).map((e) => [e.key, e.label, e.icon, e.services.length]), [
    ['DEV', '开发环境', '🔧', 2],
    ['TEST', '测试环境', '', 0],
  ])
  assert.deepEqual(countConfig(cfg), { environments: 2, services: 2 })
  assert.deepEqual(countConfig(null), { environments: 0, services: 0 })
})

test('新增环境：校验标识 / 重复 / 默认展示名，保留顶层字段', () => {
  const cfg = sampleConfig()
  const bad = validateEnvironmentDraft({ key: '', label: '' }, cfg)
  assert.equal(bad.ok, false)
  assert.ok(bad.errors.key)
  assert.ok(validateEnvironmentDraft({ key: 'DEV' }, cfg).errors.key.includes('已存在'))
  assert.ok(validateEnvironmentDraft({ key: 'bad key' }, cfg).errors.key)
  assert.ok(validateEnvironmentDraft({ key: 'UAT' }, cfg, 'UAT').ok, '编辑自身不判重复')
  assert.ok(validateEnvironmentDraft({ key: 'UAT', label: 'x'.repeat(41) }, cfg).errors.label)
  assert.ok(validateEnvironmentDraft({ key: 'UAT', icon: 'x'.repeat(17) }, cfg).errors.icon)

  const res = applyEnvironment(cfg, { key: 'UAT', label: '验收环境', icon: '🧪' })
  assert.equal(res.ok, true)
  assert.deepEqual(res.config.environments.UAT, { label: '验收环境', icon: '🧪', services: [] })
  assert.deepEqual(res.config.environments.UAT.services, [])
  assert.deepEqual(res.config.customTop, { keep: true })
  assert.equal(res.config.baseUrl, cfg.baseUrl)
  assert.equal(res.config.environments.DEV.services, cfg.environments.DEV.services, '共享未变分支')
  assert.deepEqual(cfg.environments.UAT, undefined, '原配置不被修改')
  // 未填名称回退标识
  const res2 = applyEnvironment(cfg, { key: 'UAT' })
  assert.equal(res2.config.environments.UAT.label, 'UAT')
  assert.equal('icon' in res2.config.environments.UAT, false)
})

test('编辑 / 重命名 / 删除环境保留扩展字段', () => {
  const cfg = sampleConfig()
  const draft = makeEnvironmentDraft(cfg, 'DEV')
  assert.deepEqual(draft, { key: 'DEV', label: '开发环境', icon: '🔧' })
  const edited = applyEnvironment(cfg, { ...draft, label: '开发环境2', icon: '' }, 'DEV')
  assert.equal(edited.ok, true)
  assert.equal(edited.config.environments.DEV.label, '开发环境2')
  assert.equal('icon' in edited.config.environments.DEV, false)
  assert.deepEqual(edited.config.environments.DEV.mro, cfg.environments.DEV.mro)
  assert.equal(edited.config.environments.DEV.customEnvField, 1)
  assert.equal(edited.config.environments.DEV.services.length, 2)

  const renamed = applyEnvironment(cfg, { key: 'DEVELOP', label: '开发', icon: '🔧' }, 'DEV')
  assert.deepEqual(Object.keys(renamed.config.environments), ['DEVELOP', 'TEST'], '保持环境顺序')
  assert.equal(renamed.config.environments.DEVELOP.services.length, 2)
  assert.equal(renamed.config.environments.DEVELOP.customEnvField, 1)

  const removed = removeEnvironment(cfg, 'TEST')
  assert.deepEqual(Object.keys(removed.environments), ['DEV'])
  assert.ok(cfg.environments.TEST, '原配置不变')
})

test('服务草稿构造：多实例额外主机去重与默认值', () => {
  const cfg = sampleConfig()
  assert.deepEqual(makeServiceDraft(cfg, 'DEV', -1), {
    module: '',
    host: '',
    app: '',
    extraHosts: '',
    levels: ['INFO', 'WARN', 'ERROR', 'DEBUG', 'TRACE'],
    baseUrl: '',
    urlStyle: 'host-app',
    logFileActive: '',
    logFileArchive: '',
  })
  const d = makeServiceDraft(cfg, 'DEV', 1)
  assert.equal(d.extraHosts, '10.0.0.2\n10.0.0.3', '排除主 host 并去重')
  assert.equal(d.urlStyle, 'app')
  assert.equal(d.logFileActive, '{level}.log')
  assert.equal(d.logFileArchive, '{level}.{date}.log')
  assert.deepEqual(d.levels, ['INFO', 'ERROR'])
  assert.deepEqual(splitHosts(' a, b\nc；d'), ['a', 'b', 'c', 'd'])
})

test('服务校验：必填、主机格式、级别、地址、规则与缺失环境', () => {
  const cfg = sampleConfig()
  const base = makeServiceDraft(cfg, 'DEV')
  const v = validateServiceDraft(cfg, 'DEV', {
    ...base, module: '', host: '', app: '', levels: [],
  })
  assert.equal(v.ok, false)
  assert.ok(v.errors.module && v.errors.host && v.errors.app && v.errors.levels)
  assert.ok(validateServiceDraft(cfg, 'DEV', { ...base, module: 'm', host: 'a b', app: 'x' }).errors.host)
  assert.ok(validateServiceDraft(cfg, 'DEV', { ...base, module: 'm', host: 'h', app: 'a b' }).errors.app)
  assert.ok(validateServiceDraft(cfg, 'DEV', { ...base, module: 'm', host: 'h', app: 'a', extraHosts: 'bad/host' }).errors.hosts)
  assert.ok(validateServiceDraft(cfg, 'DEV', { ...base, module: 'm', host: 'h', app: 'a', baseUrl: 'ftp://x' }).errors.baseUrl)
  assert.ok(validateServiceDraft(cfg, 'DEV', { ...base, module: 'm', host: 'h', app: 'a', logFileArchive: '{date}.log' }).errors.logFileActive)
  assert.ok(validateServiceDraft(cfg, 'NOPE', { ...base, module: 'm', host: 'h', app: 'a' }).errors.form)
  assert.ok(validateServiceDraft(cfg, 'DEV', { ...base, module: 'm', host: 'h', app: 'a' }, 9).errors.form)

  const good = validateServiceDraft(cfg, 'DEV', {
    ...base,
    module: ' 新服务 ', host: ' 10.0.0.9 ', app: ' new-app ', extraHosts: '10.0.0.9, 10.0.0.10\n10.0.0.10',
    levels: ['TRACE', 'INFO', 'UNKNOWN'], baseUrl: 'https://svc.example.com', urlStyle: 'app',
    logFileActive: '{app}_{level}.log', logFileArchive: '',
  })
  assert.equal(good.ok, true)
  assert.deepEqual(good.value.extraHosts, ['10.0.0.10'])
  assert.deepEqual(good.value.levels, ['INFO', 'TRACE'], '按 LOG_LEVELS 顺序且过滤未知项')
})

test('新增服务：追加、支持多实例 / baseUrl / urlStyle / logFile 覆盖', () => {
  const cfg = sampleConfig()
  const res = applyService(cfg, 'TEST', {
    module: '新增服务',
    host: '10.1.0.1',
    app: 'new-app',
    extraHosts: '10.1.0.2',
    levels: ['ERROR', 'INFO'],
    baseUrl: 'http://10.1.0.1:5900',
    urlStyle: 'app',
    logFileActive: '{level}.log',
    logFileArchive: '{level}.{date}.log',
  })
  assert.equal(res.ok, true)
  assert.deepEqual(res.config.environments.TEST.services, [{
    module: '新增服务',
    host: '10.1.0.1',
    app: 'new-app',
    levels: ['INFO', 'ERROR'],
    hosts: ['10.1.0.1', '10.1.0.2'],
    baseUrl: 'http://10.1.0.1:5900',
    urlStyle: 'app',
    logFile: { active: '{level}.log', archive: '{level}.{date}.log' },
  }])
  assert.deepEqual(res.config.customTop, { keep: true })
  assert.deepEqual(cfg.environments.TEST.services, [], '原配置不变')
  // 单个主机时不写 hosts；默认 urlStyle 不写
  const simple = applyService(cfg, 'TEST', {
    module: '简单', host: '10.1.0.1', app: 'simple', levels: ['INFO'], extraHosts: '',
    baseUrl: '', urlStyle: 'host-app', logFileActive: '', logFileArchive: '',
  })
  assert.deepEqual(simple.config.environments.TEST.services[0], {
    module: '简单', host: '10.1.0.1', app: 'simple', levels: ['INFO'],
  })
})

test('编辑服务：保留未知字段、更新多实例、清空可选字段', () => {
  const cfg = sampleConfig()
  const draft = makeServiceDraft(cfg, 'DEV', 1)
  const res = applyService(cfg, 'DEV', {
    ...draft,
    module: '改名',
    extraHosts: '10.0.0.4',
    levels: ['WARN'],
    baseUrl: '',
    urlStyle: 'host-app',
    logFileActive: '{level}.log',
    logFileArchive: '',
  }, 1)
  assert.equal(res.ok, true)
  const svc = res.config.environments.DEV.services[1]
  assert.equal(svc.module, '改名')
  assert.equal(svc.customSvcField, 'keep')
  assert.deepEqual(svc.hosts, ['10.0.0.1', '10.0.0.4'])
  assert.deepEqual(svc.levels, ['WARN'])
  assert.equal('baseUrl' in svc, false)
  assert.equal('urlStyle' in svc, false)
  assert.deepEqual(svc.logFile, { active: '{level}.log', custom: 'keep' })
  assert.equal(cfg.environments.DEV.services[1].module, '多实例', '原配置不变')
  assert.equal(res.config.environments.DEV.customEnvField, 1)
  assert.equal(res.config.environments.DEV.services.length, 2)

  // 清空日志文件规则时移除 logFile
  const cleared = applyService(cfg, 'DEV', {
    ...draft, logFileActive: '', logFileArchive: '',
  }, 1)
  assert.equal(cleared.ok, true)
  assert.equal('logFile' in cleared.config.environments.DEV.services[1], false)
})

test('删除服务保留环境其它字段与其余服务', () => {
  const cfg = sampleConfig()
  const next = removeService(cfg, 'DEV', 0)
  assert.equal(next.environments.DEV.services.length, 1)
  assert.equal(next.environments.DEV.services[0].app, 'multi')
  assert.equal(next.environments.DEV.label, '开发环境')
  assert.equal(next.environments.DEV.customEnvField, 1)
  assert.equal(cfg.environments.DEV.services.length, 2, '原配置不变')
  // 环境不存在时安全返回
  assert.deepEqual(removeService({ environments: {} }, 'NOPE', 0), { environments: {} })
})

test('后端配置错误文案统一', () => {
  assert.match(describeConfigBackendError({ status: 403, message: 'x' }), /白名单/)
  assert.match(describeConfigBackendError({ status: 500, message: 'boom' }), /boom/)
})
