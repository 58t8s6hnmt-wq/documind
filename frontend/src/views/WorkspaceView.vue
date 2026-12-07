<template>
  <div class="workspace">
    <aside class="sidebar">
      <div class="brand">
        <div class="logo">◆</div>
        <div>
          <strong>DocuMind</strong>
          <span class="sub">知识库问答</span>
        </div>
      </div>

      <button class="btn new-kb" @click="startCreate">
        <span>＋</span> 新建知识库
      </button>

      <div v-if="creating" class="create-box">
        <input
          v-model.trim="newName"
          placeholder="知识库名称，如「数据库原理」"
          @keyup.enter="confirmCreate"
        />
        <div class="create-actions">
          <button class="btn btn-primary" :disabled="!newName" @click="confirmCreate">创建</button>
          <button class="btn btn-ghost" @click="creating = false">取消</button>
        </div>
      </div>

      <div class="kb-list">
        <button
          v-for="kb in kbs"
          :key="kb.id"
          :class="['kb-item', currentId === kb.id && 'active']"
          @click="selectKb(kb.id)"
        >
          <span class="kb-name">{{ kb.name }}</span>
          <span class="kb-count">{{ kb.document_count }}</span>
          <span class="kb-del" title="删除知识库" @click.stop="removeKb(kb)">×</span>
        </button>

        <p v-if="!kbs.length && !loadingKbs" class="empty">还没有知识库，先建一个</p>
      </div>

      <div class="sidebar-footer">
        <span class="user">{{ auth.displayName }}</span>
        <button class="btn btn-ghost" @click="logout">退出</button>
      </div>
    </aside>

    <main class="main">
      <template v-if="currentKb">
        <header class="topbar">
          <div>
            <h2>{{ currentKb.name }}</h2>
            <p class="meta">
              {{ currentKb.document_count }} 份文档 · 混合检索（向量 + BM25）
            </p>
          </div>
          <button class="btn" @click="drawerOpen = true">文档管理</button>
        </header>

        <ChatPanel :key="currentKb.id" :kb="currentKb" @need-docs="drawerOpen = true" />
      </template>

      <div v-else class="blank">
        <div class="blank-inner">
          <div class="blank-icon">◆</div>
          <h3>先选择或创建一个知识库</h3>
          <p>上传文档后即可提问，答案会标注出处。</p>
        </div>
      </div>
    </main>

    <DocumentPanel
      v-if="currentKb && drawerOpen"
      :kb="currentKb"
      @close="drawerOpen = false"
      @changed="onDocsChanged"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { useAuthStore } from '../stores/auth'
import ChatPanel from '../components/ChatPanel.vue'
import DocumentPanel from '../components/DocumentPanel.vue'

const router = useRouter()
const auth = useAuthStore()

const kbs = ref([])
const currentId = ref(null)
const loadingKbs = ref(true)
const creating = ref(false)
const newName = ref('')
const drawerOpen = ref(false)

const currentKb = computed(() => kbs.value.find((item) => item.id === currentId.value) || null)

async function loadKbs() {
  loadingKbs.value = true
  try {
    const { data } = await api.listKbs()
    kbs.value = data.items || []
    if (!currentId.value && kbs.value.length) currentId.value = kbs.value[0].id
    if (currentId.value && !kbs.value.some((item) => item.id === currentId.value)) {
      currentId.value = kbs.value[0]?.id ?? null
    }
  } catch (err) {
    console.error(err)
  } finally {
    loadingKbs.value = false
  }
}

function selectKb(id) {
  currentId.value = id
}

function startCreate() {
  creating.value = true
  newName.value = ''
}

async function confirmCreate() {
  if (!newName.value) return
  try {
    const { data } = await api.createKb({ name: newName.value })
    creating.value = false
    await loadKbs()
    currentId.value = data.id
  } catch (err) {
    alert(err?.response?.data?.detail || '创建失败')
  }
}

async function removeKb(kb) {
  if (!confirm(`删除「${kb.name}」及其全部文档和索引？`)) return
  try {
    await api.deleteKb(kb.id)
    await loadKbs()
  } catch (err) {
    alert(err?.response?.data?.detail || '删除失败')
  }
}

function onDocsChanged() {
  loadKbs()
}

function logout() {
  auth.logout()
  router.push('/login')
}

onMounted(async () => {
  await auth.fetchMe().catch(() => {})
  await loadKbs()
})
</script>

<style scoped>
.workspace {
  height: 100%;
  display: grid;
  grid-template-columns: 268px 1fr;
}

.sidebar {
  display: flex;
  flex-direction: column;
  background: var(--bg-soft);
  border-right: 1px solid var(--border);
  padding: 16px 12px;
  gap: 12px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 6px 10px;
}

.logo {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  background: var(--accent);
  color: #fff;
}

.brand strong {
  display: block;
  font-size: 15px;
}

.brand .sub {
  font-size: 11px;
  color: var(--text-dim);
}

.new-kb {
  justify-content: flex-start;
  gap: 8px;
}

.create-box {
  display: grid;
  gap: 8px;
  padding: 10px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--bg);
}

.create-actions {
  display: flex;
  gap: 6px;
}

.kb-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding-right: 2px;
}

.kb-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 8px;
  color: var(--text-dim);
  text-align: left;
  transition: all 0.12s;
}

.kb-item:hover {
  background: rgba(255, 255, 255, 0.03);
  color: var(--text);
}

.kb-item.active {
  background: var(--accent-soft);
  color: var(--text);
}

.kb-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13.5px;
}

.kb-count {
  font-size: 11px;
  color: var(--text-dim);
  background: rgba(255, 255, 255, 0.05);
  padding: 0 6px;
  border-radius: 8px;
}

.kb-del {
  opacity: 0;
  color: var(--text-dim);
  font-size: 15px;
  line-height: 1;
  padding: 0 2px;
}

.kb-item:hover .kb-del {
  opacity: 1;
}

.kb-del:hover {
  color: var(--red);
}

.empty {
  color: var(--text-dim);
  font-size: 12.5px;
  text-align: center;
  margin-top: 28px;
}

.sidebar-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 10px;
  border-top: 1px solid var(--border);
}

.user {
  font-size: 12.5px;
  color: var(--text-dim);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: var(--bg);
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 28px;
  border-bottom: 1px solid var(--border);
}

.topbar h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
}

.meta {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--text-dim);
}

.blank {
  flex: 1;
  display: grid;
  place-items: center;
}

.blank-inner {
  text-align: center;
  color: var(--text-dim);
}

.blank-icon {
  font-size: 40px;
  color: var(--accent);
  opacity: 0.5;
  margin-bottom: 10px;
}

.blank-inner h3 {
  margin: 0 0 6px;
  color: var(--text);
  font-weight: 500;
}

@media (max-width: 820px) {
  .workspace {
    grid-template-columns: 200px 1fr;
  }
}
</style>
