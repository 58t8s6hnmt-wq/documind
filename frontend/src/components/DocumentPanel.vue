<template>
  <div class="overlay" @click.self="$emit('close')">
    <aside class="drawer">
      <header class="drawer-head">
        <div>
          <h3>文档管理</h3>
          <p>{{ kb.name }} · {{ docs.length }} 份</p>
        </div>
        <button class="btn btn-ghost" @click="$emit('close')">关闭</button>
      </header>

      <div
        :class="['dropzone', dragging && 'dragging']"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
        @click="fileInput?.click()"
      >
        <input
          ref="fileInput"
          type="file"
          hidden
          multiple
          accept=".pdf,.docx,.md,.txt,.markdown"
          @change="onPick"
        />
        <p class="drop-title">拖入文件，或点击选择</p>
        <p class="drop-sub">支持 PDF / DOCX / MD / TXT，单文件不超过 20 MB</p>

        <div v-if="uploading" class="progress">
          <div class="bar" :style="{ width: `${progress}%` }"></div>
          <span>{{ progress }}%</span>
        </div>
      </div>

      <p v-if="error" class="error">{{ error }}</p>

      <div class="doc-list">
        <div v-for="doc in docs" :key="doc.id" class="doc-item">
          <div class="doc-main">
            <span class="doc-name" :title="doc.filename">{{ doc.filename }}</span>
            <span :class="['tag', statusClass(doc.status)]">{{ statusText(doc.status) }}</span>
          </div>

          <div class="doc-meta">
            <span>{{ formatSize(doc.file_size) }}</span>
            <span v-if="doc.page_count">{{ doc.page_count }} 页</span>
            <span>{{ doc.chunk_count }} 块</span>
            <span v-if="doc.error_message" class="doc-error">{{ doc.error_message }}</span>
          </div>

          <div class="doc-actions">
            <button
              v-if="doc.status === 'failed' || doc.status === 'indexed'"
              class="btn btn-ghost"
              @click="reprocess(doc)"
            >
              重新解析
            </button>
            <button class="btn btn-ghost danger" @click="remove(doc)">删除</button>
          </div>
        </div>

        <p v-if="!docs.length" class="empty">还没有文档，上传一份试试</p>
      </div>
    </aside>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from '../api'

const props = defineProps({ kb: { type: Object, required: true } })
const emit = defineEmits(['close', 'changed'])

const docs = ref([])
const dragging = ref(false)
const uploading = ref(false)
const progress = ref(0)
const error = ref('')
const fileInput = ref(null)
let timer = null

const statusMap = {
  pending: ['排队中', 'tag-amber'],
  parsing: ['解析中', 'tag-amber'],
  indexed: ['可检索', 'tag-green'],
  failed: ['失败', 'tag-red'],
}

function statusText(status) {
  return statusMap[status]?.[0] || status
}

function statusClass(status) {
  return statusMap[status]?.[1] || 'tag-dim'
}

function formatSize(bytes) {
  if (!bytes) return '0 KB'
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

async function load() {
  try {
    const { data } = await api.listDocs(props.kb.id)
    docs.value = data.items || []
  } catch (err) {
    error.value = err?.response?.data?.detail || '加载文档失败'
  }
}

function startPolling() {
  clearInterval(timer)
  timer = setInterval(async () => {
    const busy = docs.value.some((doc) => ['pending', 'parsing'].includes(doc.status))
    if (!busy) return
    await load()
    emit('changed')
  }, 2000)
}

async function uploadOne(file) {
  error.value = ''
  uploading.value = true
  progress.value = 0
  try {
    await api.uploadDoc(props.kb.id, file, (value) => {
      progress.value = value
    })
    await load()
    emit('changed')
  } catch (err) {
    error.value = err?.response?.data?.detail || `「${file.name}」上传失败`
  } finally {
    uploading.value = false
    progress.value = 0
  }
}

async function onPick(event) {
  const files = Array.from(event.target.files || [])
  for (const file of files) await uploadOne(file)
  event.target.value = ''
}

async function onDrop(event) {
  dragging.value = false
  const files = Array.from(event.dataTransfer?.files || [])
  for (const file of files) await uploadOne(file)
}

async function reprocess(doc) {
  try {
    await api.reprocessDoc(props.kb.id, doc.id)
    await load()
    emit('changed')
  } catch (err) {
    error.value = err?.response?.data?.detail || '重新解析失败'
  }
}

async function remove(doc) {
  if (!confirm(`删除「${doc.filename}」及其向量索引？`)) return
  try {
    await api.deleteDoc(props.kb.id, doc.id)
    await load()
    emit('changed')
  } catch (err) {
    error.value = err?.response?.data?.detail || '删除失败'
  }
}

onMounted(async () => {
  await load()
  startPolling()
})

onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.overlay {
  position: fixed;
  inset: 0;
  background: rgba(5, 7, 12, 0.62);
  backdrop-filter: blur(2px);
  display: flex;
  justify-content: flex-end;
  z-index: 30;
}

.drawer {
  width: min(480px, 100%);
  height: 100%;
  background: var(--bg-soft);
  border-left: 1px solid var(--border);
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  overflow-y: auto;
}

.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
}

.drawer-head h3 {
  margin: 0;
  font-size: 16px;
}

.drawer-head p {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--text-dim);
}

.dropzone {
  border: 1px dashed #2d374d;
  border-radius: 12px;
  padding: 22px 16px;
  text-align: center;
  cursor: pointer;
  transition: all 0.15s;
}

.dropzone:hover,
.dropzone.dragging {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.drop-title {
  margin: 0 0 4px;
  font-size: 13.5px;
}

.drop-sub {
  margin: 0;
  font-size: 11.5px;
  color: var(--text-dim);
}

.progress {
  position: relative;
  height: 6px;
  margin-top: 14px;
  border-radius: 3px;
  background: var(--bg);
  overflow: hidden;
}

.progress .bar {
  height: 100%;
  background: var(--accent);
  transition: width 0.2s;
}

.progress span {
  position: absolute;
  right: 0;
  top: -18px;
  font-size: 11px;
  color: var(--text-dim);
}

.error {
  margin: 0;
  color: var(--red);
  font-size: 12.5px;
}

.doc-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
}

.doc-item {
  padding: 11px 12px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--bg);
}

.doc-main {
  display: flex;
  align-items: center;
  gap: 8px;
}

.doc-name {
  flex: 1;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 5px;
  font-size: 11.5px;
  color: var(--text-dim);
}

.doc-error {
  color: var(--red);
}

.doc-actions {
  display: flex;
  justify-content: flex-end;
  gap: 4px;
  margin-top: 6px;
}

.danger {
  color: var(--red);
}

.danger:hover {
  background: rgba(255, 107, 107, 0.1);
  color: var(--red);
}

.empty {
  text-align: center;
  color: var(--text-dim);
  font-size: 12.5px;
  margin-top: 30px;
}
</style>
