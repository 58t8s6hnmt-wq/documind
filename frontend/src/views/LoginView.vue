<template>
  <div class="auth-page">
    <div class="auth-card">
      <section class="brand">
        <div class="logo">◆</div>
        <h1>DocuMind</h1>
        <p class="slogan">把一堆 PDF 变成能对话的知识库</p>
        <ul class="feature-list">
          <li>上传 PDF / Word / Markdown，自动解析切分</li>
          <li>向量语义检索 + BM25 关键词双路召回</li>
          <li>回答带 <code>[1] [2]</code> 引用，能点回原文</li>
          <li>SSE 流式输出，边生成边显示</li>
        </ul>
      </section>

      <section class="panel">
        <div class="tabs">
          <button
            :class="['tab', mode === 'login' && 'active']"
            @click="switchMode('login')"
          >
            登录
          </button>
          <button
            :class="['tab', mode === 'register' && 'active']"
            @click="switchMode('register')"
          >
            注册
          </button>
        </div>

        <form @submit.prevent="submit">
          <label>用户名</label>
          <input v-model.trim="form.username" placeholder="demo" autocomplete="username" />

          <template v-if="mode === 'register'">
            <label>邮箱</label>
            <input v-model.trim="form.email" placeholder="you@example.com" autocomplete="email" />
          </template>

          <label>密码</label>
          <input
            v-model="form.password"
            type="password"
            placeholder="至少 6 位"
            autocomplete="current-password"
          />

          <p v-if="error" class="error">{{ error }}</p>
          <p v-if="hint" class="hint">{{ hint }}</p>

          <button class="btn btn-primary submit" :disabled="loading">
            {{ loading ? '处理中…' : mode === 'login' ? '进入工作台' : '创建账号' }}
          </button>
        </form>

        <p class="footer-tip">
          测试账号 <code>demo / Demo123456</code>
        </p>
      </section>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { api } from '../api'

const router = useRouter()
const auth = useAuthStore()

const mode = ref('login')
const loading = ref(false)
const error = ref('')
const hint = ref('')

const form = reactive({ username: '', email: '', password: '' })

function switchMode(next) {
  mode.value = next
  error.value = ''
  hint.value = ''
}

function describe(err) {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join('；')
  return err?.message || '请求失败，请检查后端是否已启动'
}

async function submit() {
  error.value = ''
  hint.value = ''
  if (!form.username || !form.password) {
    error.value = '用户名和密码不能为空'
    return
  }

  loading.value = true
  try {
    if (mode.value === 'register') {
      await api.register({
        username: form.username,
        email: form.email,
        password: form.password,
      })
      hint.value = '注册成功，正在登录…'
    }
    await auth.login(form.username, form.password)
    router.push('/workspace')
  } catch (err) {
    error.value = describe(err)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  height: 100%;
  display: grid;
  place-items: center;
  padding: 24px;
  background:
    radial-gradient(900px 480px at 15% 0%, rgba(91, 140, 255, 0.16), transparent 60%),
    radial-gradient(700px 420px at 95% 100%, rgba(61, 220, 151, 0.1), transparent 60%),
    var(--bg);
}

.auth-card {
  width: min(920px, 100%);
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  background: var(--bg-soft);
  border: 1px solid var(--border);
  border-radius: 20px;
  overflow: hidden;
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.45);
}

.brand {
  padding: 48px 40px;
  border-right: 1px solid var(--border);
}

.logo {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: 11px;
  background: var(--accent);
  color: #fff;
  font-size: 20px;
  margin-bottom: 20px;
}

.brand h1 {
  margin: 0 0 6px;
  font-size: 28px;
  letter-spacing: -0.5px;
}

.slogan {
  margin: 0 0 28px;
  color: var(--text-dim);
}

.feature-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 12px;
  color: var(--text-dim);
  font-size: 13px;
}

.feature-list li {
  position: relative;
  padding-left: 18px;
}

.feature-list li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--green);
}

.panel {
  padding: 40px 36px;
  display: flex;
  flex-direction: column;
}

.tabs {
  display: flex;
  gap: 4px;
  padding: 4px;
  background: var(--bg);
  border-radius: 9px;
  margin-bottom: 26px;
}

.tab {
  flex: 1;
  padding: 8px;
  border-radius: 7px;
  color: var(--text-dim);
  font-size: 13px;
  transition: all 0.15s;
}

.tab.active {
  background: var(--bg-elevated);
  color: var(--text);
}

form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

label {
  font-size: 12px;
  color: var(--text-dim);
  margin-top: 6px;
}

.submit {
  margin-top: 18px;
  padding: 11px;
}

.error {
  margin: 8px 0 0;
  color: var(--red);
  font-size: 12.5px;
}

.hint {
  margin: 8px 0 0;
  color: var(--green);
  font-size: 12.5px;
}

.footer-tip {
  margin: auto 0 0;
  padding-top: 24px;
  color: var(--text-dim);
  font-size: 12px;
  text-align: center;
}

code {
  background: var(--bg-elevated);
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 12px;
}

@media (max-width: 760px) {
  .auth-card {
    grid-template-columns: 1fr;
  }
  .brand {
    display: none;
  }
}
</style>
