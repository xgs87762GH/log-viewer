<template>
  <aside class="nav-primary" :class="{ collapsed: nav.navL1Collapsed }">
    <header class="hd">
      <span class="logo" title="日志中心" aria-hidden="true"><i /><i /><i /></span>
      <div v-show="!nav.navL1Collapsed" class="brand">
        <span class="title">日志中心</span>
        <span class="ver ui-chip" :class="{ 'ver--update': update.status === 'available' }" :title="versionTitle">v{{ APP_VERSION }}</span>
        <button
          v-if="update.status === 'available'"
          type="button"
          class="upd ui-chip ui-chip--warn"
          :title="`发现新版本 v${update.latest}（当前 v${APP_VERSION}），点击前往更新`"
          :aria-label="`发现新版本 v${update.latest}，前往更新`"
          aria-live="polite"
          @click="openUpdate"
        >
          <i class="ui-dot ui-dot--warn" aria-hidden="true" /> 有更新 v{{ update.latest }}
        </button>
      </div>
      <el-tooltip
        :content="nav.navL1Collapsed ? '展开一级导航' : '缩小一级导航'"
        placement="bottom"
        :show-after="400"
      >
        <button
          type="button"
          class="ui-icon-btn hd-toggle"
          :aria-label="nav.navL1Collapsed ? '展开一级导航' : '缩小一级导航'"
          @click="nav.toggleNavL1()"
        >
          <el-icon><DArrowRight v-if="nav.navL1Collapsed" /><DArrowLeft v-else /></el-icon>
        </button>
      </el-tooltip>
    </header>

    <div class="body">
      <NavViewSwitch :collapsed="nav.navL1Collapsed" />
    </div>
  </aside>
</template>

<script setup>
/**
 * NavPrimary —— 第一栏
 * 收起不做 width 过渡，避免右侧日志区连续 reflow 卡顿。
 * 版本旁的更新提示由 useVersionCheck 启动时检查并每天自动复查，失败静默。
 */
import { computed, onBeforeUnmount, onMounted } from 'vue'
import { DArrowLeft, DArrowRight } from '@element-plus/icons-vue'
import { useNavigation } from '../../composables/useNavigation'
import { useVersionCheck } from '../../composables/useVersionCheck'
import { APP_VERSION } from '../../constants/version'
import NavViewSwitch from './NavViewSwitch.vue'

const nav = useNavigation()
const update = useVersionCheck()

function openUpdate() {
  nav.openSettingsSection?.('update')
}

const versionTitle = computed(() => {
  if (update.status === 'available') return `当前 v${APP_VERSION}，最新 v${update.latest}`
  if (update.status === 'up-to-date') return `当前 v${APP_VERSION} · 已是最新`
  return `当前 v${APP_VERSION} · 暂未获取到版本信息`
})

/** 窄屏首屏默认收起导航，拓宽主内容区（仅首次，不覆盖用户之后的手动展开） */
onMounted(() => {
  update.start?.()
  if (typeof window === 'undefined' || !window.matchMedia) return
  if (!window.matchMedia('(max-width: 900px)').matches) return
  if (!nav.navL1Collapsed) nav.toggleNavL1()
  if (nav.view === 'viewer' && !nav.navL2Collapsed) nav.toggleNavL2()
})

onBeforeUnmount(() => {
  update.stop?.()
})
</script>

<style scoped>
.nav-primary {
  width: 168px;
  background: var(--grad-glow), var(--s1);
  border-right: 1px solid var(--bd);
  box-shadow: 2px 0 18px color-mix(in srgb, var(--ac) 5%, transparent);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  /* 不用 width transition：日志区很大时动画帧会卡 */
  contain: layout style;
}
.nav-primary.collapsed { width: 64px }

.hd {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 62px;
  padding: 0 12px;
  border-bottom: 1px solid var(--bd);
  min-height: 62px;
}
.hd::after {
  content: '';
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: -1px;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--hi), transparent);
}
.logo {
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  padding: 9px 8px;
  border-radius: 10px;
  background: var(--grad-accent);
  box-shadow: 0 4px 14px color-mix(in srgb, var(--ac) 34%, transparent);
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 3px;
}
.logo i { display: block; width: 100%; height: 2px; border-radius: 2px; background: rgba(255,255,255,.94) }
.logo i:nth-child(2) { width: 72% }
.logo i:nth-child(3) { width: 48% }
.brand { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; min-width: 0; flex: 1; overflow: hidden }
.title { font-weight: 750; font-size: 14px; letter-spacing: .01em; color: var(--t1); white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
.ver {
  align-self: flex-start;
  padding: 1px 7px;
  font-size: 10px;
  font-variant-numeric: tabular-nums;
  color: var(--t3);
}
.ver--update {
  color: var(--warn);
  border-color: color-mix(in srgb, var(--warn) 45%, var(--bd));
}
.upd {
  align-self: flex-start;
  gap: 4px;
  padding: 1px 7px;
  font-size: 10px;
  font-family: inherit;
  text-decoration: none;
  cursor: pointer;
  transition: box-shadow var(--dur) var(--ease);
}
.upd:hover { box-shadow: 0 0 0 2px var(--warn-bg) }
.upd:focus-visible { outline: 2px solid var(--ac); outline-offset: 2px }
.upd .ui-dot { width: 5px; height: 5px; box-shadow: none }
/* 折叠按钮移到头部右侧，与二级栏头部按钮同高（28×28） */
.hd-toggle { width: 28px; height: 28px; font-size: 12px; flex-shrink: 0 }
.nav-primary.collapsed .hd { justify-content: center; gap: 2px; padding-left: 0; padding-right: 0 }

.body { flex: 1; min-height: 0; overflow: auto; padding: 10px 0 }
</style>
