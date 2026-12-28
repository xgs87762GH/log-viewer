<template>
  <div class="svc-admin">
    <div class="svc-status" :class="{ 'is-warn': !admin.canEdit && !admin.loading }">
      <span class="ui-chip" :class="admin.canEdit ? 'ui-chip--ok' : 'ui-chip--warn'">
        <i class="ui-dot" :class="admin.canEdit ? 'ui-dot--ok' : 'ui-dot--warn'" />
        {{ admin.loading ? '正在检查权限…' : (admin.canEdit ? '服务配置可编辑' : '服务配置不可修改') }}
      </span>
      <span v-if="admin.canEdit">配置写入 <code>config/logs.json</code>，保存前自动备份到 <code>backup/</code>，保存后立即生效。</span>
      <span v-else>{{ admin.reason || '仅统计白名单 IP 可编辑服务配置。' }}</span>
    </div>

    <p v-if="baseUrl" class="svc-base">
      日志服务根地址（baseUrl）：<code>{{ baseUrl }}</code>
      <span class="svc-sub">在 config/logs.json 顶层维护</span>
    </p>

    <section class="svc-block">
      <header class="svc-head">
        <div>
          <h3>环境</h3>
          <span>共 {{ envs.length }} 个环境 / {{ serviceTotal }} 个服务</span>
        </div>
        <el-button
          type="primary"
          plain
          :disabled="!admin.canEdit || admin.saving || admin.loading || Boolean(envForm)"
          @click="startAddEnv"
        >
          新增环境
        </el-button>
      </header>

      <div v-if="admin.loading && !envs.length" class="svc-empty">正在加载服务配置…</div>
      <div v-else-if="!envs.length" class="svc-empty">还没有环境，点击「新增环境」开始配置</div>
      <div v-else class="svc-env-list">
        <article
          v-for="env in envs"
          :key="env.key"
          class="svc-env"
          :class="{ on: env.key === selectedEnvKey }"
        >
          <button
            type="button"
            class="svc-env-main"
            :aria-pressed="env.key === selectedEnvKey"
            @click="selectEnv(env.key)"
          >
            <span class="svc-env-icon" aria-hidden="true">{{ env.icon || '📁' }}</span>
            <span class="svc-env-text">
              <strong>{{ env.label }}</strong>
              <small>{{ env.key }} · {{ env.services.length }} 个服务<template v-if="env.mro.length"> · {{ env.mro.length }} 条 MRO 直链</template></small>
            </span>
          </button>
          <div class="svc-env-ops">
            <el-button link size="small" :disabled="!admin.canEdit || admin.saving" @click="startEditEnv(env.key)">
              编辑
            </el-button>
            <el-button link size="small" type="danger" :disabled="!admin.canEdit || admin.saving" @click="askDeleteEnv(env.key)">
              删除
            </el-button>
          </div>
        </article>
      </div>
    </section>

    <section v-if="envForm" class="svc-form ui-surface">
      <header class="svc-form-head">
        <h4>{{ envForm.originalKey ? `编辑环境 ${envForm.originalKey}` : '新增环境' }}</h4>
        <el-button link :disabled="admin.saving" @click="envForm = null">取消</el-button>
      </header>
      <div class="svc-grid">
        <label class="svc-field">
          <span>环境标识 *</span>
          <input
            v-model="envForm.key"
            type="text"
            maxlength="40"
            placeholder="如 UAT"
            aria-label="环境标识"
            :disabled="Boolean(envForm.originalKey) || admin.saving"
            @input="envForm.errors.key = ''"
          />
          <small v-if="envForm.errors.key" class="svc-err">{{ envForm.errors.key }}</small>
          <small v-else class="svc-hint">{{ envForm.originalKey ? '环境标识不可修改' : '用于地址栏 ?env=，建议大写字母 / 数字' }}</small>
        </label>
        <label class="svc-field">
          <span>展示名称</span>
          <input
            v-model="envForm.label"
            type="text"
            maxlength="40"
            placeholder="留空则使用环境标识"
            aria-label="环境展示名称"
            :disabled="admin.saving"
            @input="envForm.errors.label = ''"
          />
          <small v-if="envForm.errors.label" class="svc-err">{{ envForm.errors.label }}</small>
        </label>
        <label class="svc-field svc-field--short">
          <span>图标（可选）</span>
          <input
            v-model="envForm.icon"
            type="text"
            maxlength="16"
            placeholder="如 💻"
            aria-label="环境图标"
            :disabled="admin.saving"
            @input="envForm.errors.icon = ''"
          />
          <div class="svc-icon-picks" role="group" aria-label="推荐环境图标">
            <button
              v-for="ic in ENV_ICON_OPTIONS"
              :key="ic"
              type="button"
              class="svc-icon-pick"
              :class="{ on: envForm.icon === ic }"
              :aria-pressed="envForm.icon === ic"
              :title="ic"
              :disabled="admin.saving"
              @click="envForm.icon = envForm.icon === ic ? '' : ic; envForm.errors.icon = ''"
            >{{ ic }}</button>
          </div>
          <small v-if="envForm.errors.icon" class="svc-err">{{ envForm.errors.icon }}</small>
        </label>
      </div>
      <div class="svc-actions">
        <el-button type="primary" :loading="admin.saving" :disabled="admin.saving" @click="saveEnv">
          {{ envForm.originalKey ? '保存环境' : '添加环境' }}
        </el-button>
        <el-button :disabled="admin.saving" @click="envForm = null">取消</el-button>
      </div>
    </section>

    <section v-if="pendingDelete" class="svc-confirm ui-surface">
      <span>{{ pendingDeleteText }}</span>
      <div class="svc-actions">
        <el-button type="danger" :loading="admin.saving" :disabled="admin.saving" @click="confirmDelete">
          确认删除
        </el-button>
        <el-button :disabled="admin.saving" @click="pendingDelete = null">取消</el-button>
      </div>
    </section>

    <section v-if="currentEnv && currentEnv.mro.length" class="svc-block svc-mro">
      <header class="svc-head">
        <div>
          <h3>MRO 直链</h3>
          <span>{{ currentEnv.label }} · {{ currentEnv.mro.length }} 条特殊日志直链</span>
        </div>
      </header>
      <p class="svc-hint svc-mro-hint">只读展示：来自 <code>config/logs.json</code> 环境的 <code>mro</code> 字段，编辑或删除服务时会原样保留；新增环境暂不提供配置。点击可在日志窗口查看内容。</p>
      <div class="svc-mro-list">
        <div
          v-for="(item, idx) in currentEnv.mro"
          :key="idx"
          class="svc-mro-item"
        >
          <button
            type="button"
            class="svc-mro-main"
            :title="`在日志窗口查看 ${item.label}`"
            @click="openMro(idx)"
          >
            <strong>{{ item.label || '未命名' }}</strong>
            <span>{{ item.url }}</span>
          </button>
          <a
            class="svc-mro-jump"
            :href="item.url"
            target="_blank"
            rel="noopener noreferrer"
            :aria-label="`新标签打开 ${item.label || 'MRO'}`"
            title="新标签打开原地址"
          >↗</a>
        </div>
      </div>
    </section>

    <section class="svc-block svc-services">
      <header class="svc-head">
        <div>
          <h3 v-if="currentEnv">{{ currentEnv.label }} 的服务</h3>
          <h3 v-else>服务</h3>
          <span v-if="currentEnv">环境 {{ currentEnv.key }} · {{ currentEnv.services.length }} 个服务</span>
          <span v-else>请先选择或新增环境</span>
        </div>
        <el-button
          type="primary"
          :disabled="!currentEnv || !admin.canEdit || admin.saving || Boolean(serviceForm)"
          @click="startAddService"
        >
          添加服务
        </el-button>
      </header>

      <div v-if="!currentEnv" class="svc-empty">选择上方环境后查看和管理服务</div>
      <div v-else-if="!currentEnv.services.length" class="svc-empty">该环境下还没有服务</div>
      <div v-else class="svc-list">
        <article v-for="(svc, idx) in currentEnv.services" :key="idx" class="svc-item">
          <div class="svc-item-main">
            <strong>{{ svc.module || svc.app }}</strong>
            <small>app: {{ svc.app }} · host: {{ hostText(svc) }}</small>
            <div class="svc-tags">
              <span v-for="lv in serviceLevels(svc)" :key="lv" class="ui-chip">{{ lv }}</span>
              <span v-if="svc.logFile" class="ui-chip">自定义文件规则</span>
            </div>
          </div>
          <div class="svc-item-ops">
            <el-button link size="small" :disabled="!admin.canEdit || admin.saving" @click="startEditService(idx)">
              编辑
            </el-button>
            <el-button link size="small" type="danger" :disabled="!admin.canEdit || admin.saving" @click="askDeleteService(idx)">
              删除
            </el-button>
          </div>
        </article>
      </div>
    </section>

    <el-dialog
      :model-value="Boolean(serviceForm)"
      width="min(720px, 94vw)"
      top="6vh"
      append-to-body
      destroy-on-close
      :close-on-click-modal="!admin.saving"
      :close-on-press-escape="!admin.saving"
      :show-close="!admin.saving"
      @update:model-value="onServiceDialogToggle"
    >
      <template #header>
        <div class="svc-dialog-title">
          <h4>{{ serviceForm?.index >= 0 ? '编辑服务' : '添加服务' }}</h4>
          <span v-if="currentEnv">{{ currentEnv.label }} · {{ currentEnv.key }}</span>
        </div>
      </template>

      <div v-if="serviceForm" class="svc-dialog-body">
        <div class="svc-grid">
          <label class="svc-field">
            <span>服务展示名称 *</span>
            <input
              v-model="serviceForm.module"
              type="text"
              maxlength="80"
              placeholder="如 订单服务"
              aria-label="服务展示名称"
              :disabled="admin.saving"
              @input="serviceForm.errors.module = ''"
            />
            <small v-if="serviceForm.errors.module" class="svc-err">{{ serviceForm.errors.module }}</small>
          </label>
          <label class="svc-field">
            <span>应用标识（app）*</span>
            <input
              v-model="serviceForm.app"
              type="text"
              maxlength="128"
              placeholder="如 demo-app 或 cloud-base/auth"
              aria-label="应用标识"
              :disabled="admin.saving"
              @input="serviceForm.errors.app = ''"
            />
            <small v-if="serviceForm.errors.app" class="svc-err">{{ serviceForm.errors.app }}</small>
          </label>
          <label class="svc-field">
            <span>主机（host）*</span>
            <input
              v-model="serviceForm.host"
              type="text"
              maxlength="128"
              placeholder="如 10.106.13.11"
              aria-label="主机"
              :disabled="admin.saving"
              @input="serviceForm.errors.host = ''"
            />
            <small v-if="serviceForm.errors.host" class="svc-err">{{ serviceForm.errors.host }}</small>
          </label>
          <label class="svc-field">
            <span>额外主机（多实例，可选）</span>
            <textarea
              v-model="serviceForm.extraHosts"
              rows="2"
              placeholder="每行一个或逗号分隔，如 10.106.13.12,10.106.13.13"
              aria-label="额外主机"
              :disabled="admin.saving"
              @input="serviceForm.errors.hosts = ''"
            ></textarea>
            <small v-if="serviceForm.errors.hosts" class="svc-err">{{ serviceForm.errors.hosts }}</small>
            <small v-else class="svc-hint">主机会自动排在第一位，无需重复填写</small>
          </label>
        </div>

        <div class="svc-field">
          <span>日志级别 *</span>
          <div class="svc-levels">
            <label v-for="lv in LOG_LEVELS" :key="lv" class="svc-check">
              <input v-model="serviceForm.levels" type="checkbox" :value="lv" :disabled="admin.saving" />
              <span>{{ lv }}</span>
            </label>
          </div>
          <small v-if="serviceForm.errors.levels" class="svc-err">{{ serviceForm.errors.levels }}</small>
        </div>

        <details class="svc-advanced">
          <summary>日志文件命名规则（高级，留空跟随环境 / 全局配置）</summary>
          <div class="svc-grid">
            <label class="svc-field">
              <span>活跃文件规则</span>
              <input
                v-model="serviceForm.logFileActive"
                type="text"
                maxlength="200"
                placeholder="如 {level}.log"
                aria-label="活跃文件规则"
                :disabled="admin.saving"
                @input="serviceForm.errors.logFileActive = ''"
              />
              <small v-if="serviceForm.errors.logFileActive" class="svc-err">{{ serviceForm.errors.logFileActive }}</small>
            </label>
            <label class="svc-field">
              <span>归档文件规则</span>
              <input
                v-model="serviceForm.logFileArchive"
                type="text"
                maxlength="200"
                placeholder="如 {level}.{date}.log"
                aria-label="归档文件规则"
                :disabled="admin.saving"
                @input="serviceForm.errors.logFileArchive = ''"
              />
              <small v-if="serviceForm.errors.logFileArchive" class="svc-err">{{ serviceForm.errors.logFileArchive }}</small>
            </label>
          </div>
        </details>

        <p v-if="serviceForm.errors.form" class="svc-err">{{ serviceForm.errors.form }}</p>
      </div>

      <template #footer>
        <div class="svc-dialog-footer">
          <el-button :disabled="admin.saving" @click="closeServiceDialog">取消</el-button>
          <el-button
            type="primary"
            :loading="admin.saving"
            :disabled="admin.saving || !serviceForm"
            @click="saveService"
          >
            {{ serviceForm?.index >= 0 ? '保存服务' : '添加服务' }}
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 环境与服务管理分区 —— 直接管理 config/logs.json 中的 environments / services。
 * 纯函数校验与不可变变换在 utils/logsConfig.js；保存编排在 useLogsConfigAdmin.js。
 */
import { computed, onActivated, onMounted, ref, watch } from 'vue'
import { useLogsConfigAdmin } from '../../composables/useLogsConfigAdmin'
import { useNavigation } from '../../composables/useNavigation'
import { useToast } from '../../composables/useToast'
import { LOG_LEVELS } from '../../constants/logLevels'
import { ENV_ICON_OPTIONS } from '../../constants/settingsOptions'
import { getServiceHosts } from '../../utils/serviceHosts'
import {
  applyEnvironment,
  applyService,
  countConfig,
  environmentList,
  makeEnvironmentDraft,
  makeServiceDraft,
  removeEnvironment,
  removeService,
} from '../../utils/logsConfig'

const admin = useLogsConfigAdmin()
const nav = useNavigation()
const toast = useToast()

const selectedEnvKey = ref('')
const envForm = ref(null)
const serviceForm = ref(null)
const pendingDelete = ref(null)

const envs = computed(() => environmentList(admin.config))
const serviceTotal = computed(() => countConfig(admin.config).services)
const currentEnv = computed(() => envs.value.find((e) => e.key === selectedEnvKey.value) || null)
const baseUrl = computed(() => {
  const value = String(admin.config?.baseUrl || '').trim()
  return value
})

watch(envs, (list) => {
  if (!list.some((e) => e.key === selectedEnvKey.value)) {
    selectedEnvKey.value = list[0]?.key || ''
  }
}, { immediate: true })

const pendingDeleteText = computed(() => {
  const p = pendingDelete.value
  if (!p) return ''
  if (p.type === 'env') {
    const env = envs.value.find((e) => e.key === p.key)
    return `确认删除环境「${env?.label || p.key}」（含 ${env?.services.length || 0} 个服务）？该操作保存后不可撤销（可从 backup/ 恢复配置备份）。`
  }
  const svc = currentEnv.value?.services?.[p.index]
  return `确认删除服务「${svc?.module || svc?.app || p.index}」？删除后该服务将从日志页面移除。`
})

function serviceLevels(svc) {
  return Array.isArray(svc?.levels) ? svc.levels : []
}

function hostText(svc) {
  return getServiceHosts(svc).join(' / ') || '—'
}

function selectEnv(key) {
  selectedEnvKey.value = key
  serviceForm.value = null
  pendingDelete.value = null
}

function openMro(idx) {
  if (!currentEnv.value) return
  nav.openMro(idx, currentEnv.value.key)
}

function startAddEnv() {
  pendingDelete.value = null
  envForm.value = { originalKey: '', key: '', label: '', icon: '', errors: {} }
}

function startEditEnv(key) {
  pendingDelete.value = null
  envForm.value = { originalKey: key, ...makeEnvironmentDraft(admin.config, key), errors: {} }
}

function askDeleteEnv(key) {
  envForm.value = null
  serviceForm.value = null
  pendingDelete.value = { type: 'env', key }
}

function startAddService() {
  if (!currentEnv.value) return
  pendingDelete.value = null
  serviceForm.value = {
    index: -1,
    ...makeServiceDraft(admin.config, currentEnv.value.key, -1),
    errors: {},
  }
}

function startEditService(idx) {
  if (!currentEnv.value) return
  pendingDelete.value = null
  serviceForm.value = {
    index: idx,
    ...makeServiceDraft(admin.config, currentEnv.value.key, idx),
    errors: {},
  }
}

function closeServiceDialog() {
  if (admin.saving) return
  serviceForm.value = null
}

function onServiceDialogToggle(open) {
  if (!open) closeServiceDialog()
}

function askDeleteService(idx) {
  serviceForm.value = null
  pendingDelete.value = { type: 'service', key: selectedEnvKey.value, index: idx }
}

async function persist(nextConfig, okMessage, backupMessage) {
  const res = await admin.save(nextConfig)
  const backups = res?.backups || []
  toast.success(okMessage, backups.length ? `${backupMessage}（备份：${backups.join('、')}）` : backupMessage)
}

async function saveEnv() {
  if (!envForm.value || admin.saving) return
  const form = envForm.value
  const result = applyEnvironment(
    admin.config,
    { key: form.key, label: form.label, icon: form.icon },
    form.originalKey,
  )
  if (!result.ok) {
    form.errors = result.errors
    return
  }
  try {
    await persist(result.config, form.originalKey ? '环境已更新' : '环境已添加', '已写入 config/logs.json')
    selectedEnvKey.value = result.value.key
    envForm.value = null
  } catch (e) {
    toast.error('保存失败', e?.message || String(e))
  }
}

async function saveService() {
  if (!serviceForm.value || !currentEnv.value || admin.saving) return
  const form = serviceForm.value
  const result = applyService(admin.config, currentEnv.value.key, form, form.index)
  if (!result.ok) {
    form.errors = result.errors
    return
  }
  try {
    await persist(result.config, form.index >= 0 ? '服务已更新' : '服务已添加', '已写入 config/logs.json')
    serviceForm.value = null
  } catch (e) {
    toast.error('保存失败', e?.message || String(e))
  }
}

async function confirmDelete() {
  const p = pendingDelete.value
  if (!p || admin.saving) return
  try {
    if (p.type === 'env') {
      if (envs.value.length <= 1) {
        toast.warn('无法删除', '至少保留一个环境')
        pendingDelete.value = null
        return
      }
      const next = removeEnvironment(admin.config, p.key)
      await persist(next, '环境已删除', '已写入 config/logs.json')
      if (selectedEnvKey.value === p.key) {
        selectedEnvKey.value = environmentList(next)[0]?.key || ''
      }
    } else {
      const next = removeService(admin.config, p.key, p.index)
      await persist(next, '服务已删除', '已写入 config/logs.json')
    }
    pendingDelete.value = null
    serviceForm.value = null
  } catch (e) {
    toast.error('删除失败', e?.message || String(e))
  }
}

onMounted(() => { admin.load() })
onActivated(() => {
  if (!admin.config && !admin.loading) admin.load()
})
</script>

<style scoped>
.svc-admin { display: flex; flex-direction: column; gap: var(--sp-4) }
.svc-status {
  display: flex; align-items: center; flex-wrap: wrap; gap: var(--sp-2);
  padding: var(--sp-3); border: 1px solid var(--bd); border-radius: var(--r-sm);
  background: var(--s2); color: var(--t2); font-size: var(--fs-sm);
}
.svc-status.is-warn { border-color: color-mix(in srgb, var(--warn) 40%, var(--bd)) }
.svc-status code, .svc-base code {
  padding: 1px 5px; border-radius: 4px; background: var(--s1); color: var(--t1);
  font-size: var(--fs-xs);
}
.svc-base { margin: 0; color: var(--t2); font-size: var(--fs-sm); line-height: 1.6 }
.svc-sub { margin-left: var(--sp-2); color: var(--t3); font-size: var(--fs-xs) }
.svc-block {
  padding: var(--sp-4); border: 1px solid var(--bd); border-radius: var(--r);
  background: var(--s1);
}
.svc-head { display: flex; align-items: center; justify-content: space-between; gap: var(--sp-3); margin-bottom: var(--sp-3) }
.svc-head h3 { margin: 0; font-size: var(--fs-md); color: var(--t1) }
.svc-head span { display: block; margin-top: 2px; color: var(--t3); font-size: var(--fs-xs) }
.svc-mro-hint { margin: 0 0 var(--sp-3); }
.svc-mro-hint code { padding: 1px 5px; border-radius: 4px; background: var(--s2); color: var(--t1); font-size: var(--fs-xs) }
.svc-mro-list { display: flex; flex-direction: column; gap: var(--sp-2) }
.svc-mro-item {
  display: flex; align-items: stretch; gap: var(--sp-2);
  border: 1px solid var(--bd); border-radius: var(--r-sm); background: var(--s2);
  overflow: hidden;
}
.svc-mro-main {
  flex: 1; min-width: 0;
  display: flex; align-items: center; justify-content: space-between; gap: var(--sp-3);
  padding: var(--sp-3);
  border: 0; background: transparent; color: inherit; font-family: inherit;
  text-align: left; cursor: pointer;
}
.svc-mro-main strong { color: var(--t1); font-size: var(--fs-sm); flex-shrink: 0 }
.svc-mro-main span { color: var(--t3); font-size: var(--fs-xs); word-break: break-all; text-align: right }
.svc-mro-item:hover { border-color: var(--ac) }
.svc-mro-jump {
  flex: none; width: 38px; display: grid; place-items: center;
  border-left: 1px solid var(--bd); color: var(--t3); text-decoration: none; font-size: 12px;
}
.svc-mro-jump:hover { color: var(--ac); background: var(--surf-hover) }
@media (max-width: 900px) {
  .svc-mro-main { flex-direction: column; align-items: flex-start; gap: 4px }
  .svc-mro-main span { text-align: left }
}
.svc-empty { padding: var(--sp-4); color: var(--t3); font-size: var(--fs-sm); text-align: center }
.svc-env-list { display: flex; flex-wrap: wrap; gap: var(--sp-2) }
.svc-env {
  display: flex; align-items: center; gap: var(--sp-1);
  border: 1px solid var(--bd); border-radius: var(--r-sm); background: var(--s2);
  padding: 4px 6px 4px 0;
}
.svc-env.on { border-color: var(--ac); box-shadow: 0 0 0 1px color-mix(in srgb, var(--ac) 35%, transparent) }
.svc-env-main {
  display: flex; align-items: center; gap: var(--sp-2); border: 0; background: transparent;
  padding: 6px 8px 6px 10px; color: inherit; font-family: inherit; cursor: pointer; text-align: left;
}
.svc-env-icon { font-size: 16px; line-height: 1 }
.svc-icon-picks { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px }
.svc-icon-pick {
  width: 26px; height: 26px; display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--bd); border-radius: var(--r-xs); background: var(--s2);
  font-size: 14px; line-height: 1; cursor: pointer; transition: none;
}
.svc-icon-pick:hover { border-color: var(--ac) }
.svc-icon-pick.on { border-color: var(--ac); background: var(--surf-active); box-shadow: 0 0 0 1px var(--ring) }
.svc-icon-pick:disabled { opacity: .5; cursor: not-allowed }
.svc-env-text { display: flex; flex-direction: column; gap: 1px; min-width: 0 }
.svc-env-text strong { color: var(--t1); font-size: var(--fs-sm); font-weight: 600 }
.svc-env-text small { color: var(--t3); font-size: var(--fs-xs) }
.svc-env-ops { display: flex; align-items: center; gap: 0; border-left: 1px solid var(--bd); padding-left: 4px }
.svc-list { display: flex; flex-direction: column; gap: var(--sp-2) }
.svc-item {
  display: flex; align-items: flex-start; justify-content: space-between; gap: var(--sp-3);
  padding: var(--sp-3); border: 1px solid var(--bd); border-radius: var(--r-sm); background: var(--s2);
}
.svc-item-main { min-width: 0; display: flex; flex-direction: column; gap: 4px }
.svc-item-main strong { color: var(--t1); font-size: var(--fs-sm) }
.svc-item-main small { color: var(--t3); font-size: var(--fs-xs); word-break: break-all }
.svc-tags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 2px }
.svc-item-ops { display: flex; align-items: center; flex-shrink: 0 }
.svc-form { display: flex; flex-direction: column; gap: var(--sp-3); padding: var(--sp-4); border-radius: var(--r) }
.svc-form-head { display: flex; align-items: center; justify-content: space-between; gap: var(--sp-3) }
.svc-form-head h4 { margin: 0; color: var(--t1); font-size: var(--fs-md) }
.svc-dialog-title { display: flex; align-items: baseline; gap: var(--sp-2); flex-wrap: wrap }
.svc-dialog-title h4 { margin: 0; color: var(--t1); font-size: var(--fs-md) }
.svc-dialog-title span { color: var(--t3); font-size: var(--fs-xs) }
.svc-dialog-body { display: flex; flex-direction: column; gap: var(--sp-3); max-height: min(70vh, 640px); overflow-y: auto; padding-right: 4px }
.svc-dialog-footer { display: flex; justify-content: flex-end; gap: var(--sp-2) }
.svc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: var(--sp-3) }
.svc-field { display: flex; flex-direction: column; gap: 6px; min-width: 0 }
.svc-field--short { max-width: 180px }
.svc-field > span { color: var(--t2); font-size: var(--fs-xs); font-weight: 600 }
.svc-field input, .svc-field textarea {
  width: 100%; box-sizing: border-box; padding: 8px 10px;
  border: 1px solid var(--bd); border-radius: var(--r-sm);
  background: var(--s2); color: var(--t1); font-family: inherit; font-size: var(--fs-sm);
}
.svc-field textarea { resize: vertical; min-height: 54px }
.svc-field input:focus, .svc-field textarea:focus {
  outline: 2px solid color-mix(in srgb, var(--ac) 45%, transparent); outline-offset: 1px;
}
.svc-field input:disabled, .svc-field textarea:disabled { opacity: .6 }
.svc-hint { color: var(--t3); font-size: var(--fs-xs); line-height: 1.5 }
.svc-err { color: var(--err); font-size: var(--fs-xs); line-height: 1.5 }
.svc-levels { display: flex; flex-wrap: wrap; gap: var(--sp-2) }
.svc-check {
  display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px;
  border: 1px solid var(--bd); border-radius: var(--r-sm); background: var(--s2);
  color: var(--t2); font-size: var(--fs-xs); cursor: pointer;
}
.svc-check input { accent-color: var(--ac) }
.svc-advanced { border: 1px dashed var(--bd); border-radius: var(--r-sm); padding: var(--sp-2) var(--sp-3) }
.svc-advanced summary { color: var(--t2); font-size: var(--fs-xs); cursor: pointer; padding: 4px 0 }
.svc-advanced .svc-grid { margin-top: var(--sp-2) }
.svc-actions { display: flex; align-items: center; flex-wrap: wrap; gap: var(--sp-3) }
.svc-confirm {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: var(--sp-3);
  padding: var(--sp-3) var(--sp-4); border-radius: var(--r-sm);
  border-color: color-mix(in srgb, var(--warn) 45%, var(--bd)); color: var(--t2); font-size: var(--fs-sm);
}
@media (max-width: 900px) {
  .svc-head { flex-direction: column; align-items: flex-start }
  .svc-grid { grid-template-columns: 1fr }
  .svc-field--short { max-width: none }
}
</style>
