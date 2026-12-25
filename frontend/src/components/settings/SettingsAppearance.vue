<template>
  <div class="appearance">
    <div class="appearance-bar">
      <el-segmented v-model="sub" :options="SEG_OPTIONS" size="small" aria-label="外观板块" />
    </div>
    <SettingsSiteTheme
      v-show="sub === 'site'"
      :draft="draft"
      :themes="themes"
      @update="emit('update', $event)"
    />
    <SettingsLogTheme
      v-show="sub === 'log'"
      :draft="draft"
      @update="emit('update', $event)"
    />
  </div>
</template>

<script setup>
/**
 * 外观分区（布局 2）：顶部二级分段切换「站点主题 / 日志主题」。
 * 两块共享同一份草稿：站点主题写 draft.theme/colors，日志主题写 draft.logTheme/logColors，
 * 互不覆盖；保存 / 放弃 / 恢复默认仍由 SettingsPage 统一处理。
 */
import { ref } from 'vue'
import SettingsSiteTheme from './SettingsSiteTheme.vue'
import SettingsLogTheme from './SettingsLogTheme.vue'

defineProps({
  draft: { type: Object, required: true },
  themes: { type: Object, required: true },
})
const emit = defineEmits(['update'])

const SEG_OPTIONS = [
  { label: '站点主题', value: 'site' },
  { label: '日志主题', value: 'log' },
]
const sub = ref('site')
</script>

<style scoped>
.appearance-bar {
  display: flex; justify-content: flex-end;
  margin-bottom: var(--sp-4);
}
/* 分段控件接入当前主题：底色 / 选中态 / hover 都走语义 token */
.appearance-bar :deep(.el-segmented) {
  --el-segmented-bg-color: var(--s2);
  --el-segmented-color: var(--t2);
  --el-segmented-item-hover-color: var(--t1);
  --el-segmented-item-hover-bg-color: var(--surf-hover);
  --el-segmented-item-active-bg-color: var(--surf-active);
  --el-segmented-item-selected-bg-color: var(--s1);
  --el-segmented-item-selected-color: var(--ac);
  border: 1px solid var(--bd);
  border-radius: var(--r-sm);
}
.appearance-bar :deep(.el-segmented__item) { font-weight: 600 }
@media (max-width: 900px) {
  .appearance-bar { justify-content: flex-start }
}
</style>
