<template>
  <div class="chat">
    <div ref="scrollBox" class="messages">
      <div v-if="!messages.length" class="welcome">
        <h3>向「{{ kb.name }}」提问</h3>
        <p>答案只依据库内文档生成，找不到了会直说，不会编。</p>
        <div class="samples">
          <button
            v-for="sample in samples"
            :key="sample"
            class="sample"
            @click="ask(sample)"
          >
            {{ sample }}
          </button>
        </div>
      </div>

      <div
        v-for="(msg, index) in messages"
        :key="index"
        :class="['row', msg.role]"
      >
        <div v-if="msg.role === 'assistant'" class="avatar">◆</div>

        <div class="bubble-wrap">
          <div class="bubble">
            <span v-if="msg.pending && !msg.content" class="typing">
              <i></i><i></i><i></i>
            </span>
            <div
              v-else-if="msg.role === 'assistant'"
              class="markdown"
              v-html="render(msg.content)"
            ></div>
            <p v-else class="plain">{{ msg.content }}</p>
          </div>

          <div v-if="msg.error" class="error-line">{{ msg.error }}</div>

          <div v-if="msg.sources?.length" class="sources">
            <button class="sources-toggle" @click="msg.showSources = !msg.showSources">
              引用 {{ msg.sources.length }} 条
              <span>{{ msg.showSources ? '收起' : '展开' }}</span>
            </button>

            <div v-if="msg.showSources" class="source-list">
              <div v-for="src in msg.sources" :key="src.index" class="source-item">
                <div class="source-head">
                  <span class="source-index">[{{ src.index }}]</span>
                  <span class="source-file">{{ src.filename }}</span>
                  <span v-if="src.page" class="tag tag-dim">第 {{ src.page }} 页</span>
                  <span class="source-score">{{ src.score.toFixed(2) }}</span>
                  <span
                    v-for="way in src.matched_by"
                    :key="way"
                    class="tag"
                    :class="way === 'vector' ? 'tag-green' : 'tag-amber'"
                  >
                    {{ way === 'vector' ? '语义' : '关键词' }}
                  </span>
                </div>
                <p class="source-text">{{ src.text }}</p>
              </div>
            </div>
          </div>

          <div v-if="msg.meta" class="meta-line">{{ msg.meta }}</div>
        </div>
      </div>
    </div>

    <div class="composer">
      <textarea
        v-model="draft"
        rows="1"
        placeholder="问点什么，Enter 发送，Shift + Enter 换行"
        @keydown.enter.exact.prevent="send"
        @input="autoGrow"
        ref="inputBox"
      ></textarea>
      <button v-if="streaming" class="btn" @click="stop">停止</button>
      <button v-else class="btn btn-primary" :disabled="!draft.trim()" @click="send">
        发送
      </button>
    </div>
  </div>
</template>

<script setup>
import { nextTick, ref } from 'vue'
import { marked } from 'marked'
import { streamChat } from '../api'

const props = defineProps({ kb: { type: Object, required: true } })
const emit = defineEmits(['need-docs'])

const messages = ref([])
const draft = ref('')
const streaming = ref(false)
const scrollBox = ref(null)
const inputBox = ref(null)
let controller = null

const samples = [
  '这个知识库讲了什么？',
  '第三范式要求消除什么依赖？',
  '总结一下核心概念',
]

marked.setOptions({ breaks: true, gfm: true })

function render(text) {
  if (!text) return ''
  const html = marked.parse(text)
  // 把正文里的 [1] [2] 变成可辨识的角标
  return html.replace(/\[(\d+)\]/g, '<sup class="cite">$1</sup>')
}

function autoGrow() {
  const el = inputBox.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 160)}px`
}

async function scrollToBottom() {
  await nextTick()
  const el = scrollBox.value
  if (el) el.scrollTop = el.scrollHeight
}

function ask(text) {
  draft.value = text
  send()
}

function stop() {
  controller?.abort()
  controller = null
  streaming.value = false
}

async function send() {
  const question = draft.value.trim()
  if (!question || streaming.value) return

  // 该库还没有文档时给个提示，省得模型答空
  if (props.kb.document_count === 0) {
    messages.value.push({
      role: 'assistant',
      content: '这个知识库还没有文档，先上传一份再问吧。',
      sources: [],
    })
    emit('need-docs')
    await scrollToBottom()
    return
  }

  const history = messages.value
    .filter((item) => !item.error && item.content)
    .slice(-6)
    .map((item) => ({ role: item.role, content: item.content }))

  messages.value.push({ role: 'user', content: question })
  const reply = {
    role: 'assistant',
    content: '',
    sources: [],
    showSources: false,
    pending: true,
    error: '',
  }
  messages.value.push(reply)

  draft.value = ''
  await nextTick()
  autoGrow()
  await scrollToBottom()

  streaming.value = true
  controller = new AbortController()
  const started = performance.now()
  let firstTokenAt = 0

  try {
    await streamChat({
      kbId: props.kb.id,
      question,
      history,
      signal: controller.signal,
      onEvent(event) {
        if (event.type === 'sources') {
          reply.sources = event.items || []
        } else if (event.type === 'delta') {
          if (!firstTokenAt) firstTokenAt = performance.now()
          reply.pending = false
          reply.content += event.content
          scrollToBottom()
        } else if (event.type === 'error') {
          reply.error = event.message
        } else if (event.type === 'done') {
          reply.pending = false
        }
      },
    })
  } catch (err) {
    if (err.name !== 'AbortError') {
      reply.error = err.message || '请求失败'
    }
  } finally {
    reply.pending = false
    streaming.value = false
    controller = null
    const total = Math.round(performance.now() - started)
    const first = firstTokenAt ? Math.round(firstTokenAt - started) : null
    reply.meta = first
      ? `首字 ${first} ms · 总耗时 ${total} ms`
      : `总耗时 ${total} ms`
    scrollToBottom()
  }
}
</script>

<style scoped>
.chat {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.messages {
  flex: 1;
  overflow-y: auto;
  padding: 26px 28px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.welcome {
  margin: auto;
  max-width: 520px;
  text-align: center;
}

.welcome h3 {
  margin: 0 0 6px;
  font-size: 18px;
  font-weight: 600;
}

.welcome p {
  margin: 0 0 22px;
  color: var(--text-dim);
  font-size: 13px;
}

.samples {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: center;
}

.sample {
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid var(--border);
  color: var(--text-dim);
  font-size: 12.5px;
  transition: all 0.15s;
}

.sample:hover {
  border-color: var(--accent);
  color: var(--text);
}

.row {
  display: flex;
  gap: 10px;
  max-width: 860px;
  width: 100%;
}

.row.user {
  flex-direction: row-reverse;
  margin-left: auto;
}

.avatar {
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  margin-top: 2px;
}

.bubble-wrap {
  min-width: 0;
  max-width: 100%;
}

.bubble {
  padding: 11px 15px;
  border-radius: 12px;
  background: var(--bg-soft);
  border: 1px solid var(--border);
  overflow-wrap: anywhere;
}

.row.user .bubble {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}

.plain {
  margin: 0;
  white-space: pre-wrap;
}

.markdown :deep(p) {
  margin: 0 0 8px;
}

.markdown :deep(p:last-child) {
  margin-bottom: 0;
}

.markdown :deep(code) {
  background: var(--bg);
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 12.5px;
}

.markdown :deep(pre) {
  background: var(--bg);
  padding: 12px;
  border-radius: 8px;
  overflow-x: auto;
}

.markdown :deep(pre code) {
  background: none;
  padding: 0;
}

.markdown :deep(ul),
.markdown :deep(ol) {
  margin: 6px 0;
  padding-left: 20px;
}

.markdown :deep(.cite) {
  color: var(--accent);
  font-size: 10px;
  font-weight: 600;
  padding: 0 1px;
}

.typing {
  display: inline-flex;
  gap: 4px;
  padding: 4px 0;
}

.typing i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--text-dim);
  animation: blink 1.2s infinite ease-in-out;
}

.typing i:nth-child(2) {
  animation-delay: 0.18s;
}

.typing i:nth-child(3) {
  animation-delay: 0.36s;
}

@keyframes blink {
  0%,
  60%,
  100% {
    opacity: 0.25;
    transform: translateY(0);
  }
  30% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

.error-line {
  margin-top: 6px;
  color: var(--red);
  font-size: 12.5px;
}

.meta-line {
  margin-top: 6px;
  color: var(--text-dim);
  font-size: 11.5px;
}

.sources {
  margin-top: 8px;
}

.sources-toggle {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 10px;
  border-radius: 7px;
  border: 1px solid var(--border);
  color: var(--text-dim);
  font-size: 12px;
}

.sources-toggle:hover {
  color: var(--text);
  border-color: #34405c;
}

.sources-toggle span {
  color: var(--accent);
}

.source-list {
  margin-top: 8px;
  display: grid;
  gap: 8px;
}

.source-item {
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--bg-soft);
}

.source-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 5px;
}

.source-index {
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
}

.source-file {
  font-size: 12.5px;
}

.source-score {
  font-size: 11.5px;
  color: var(--text-dim);
  margin-left: auto;
}

.source-text {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.6;
}

.composer {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 14px 28px 20px;
  border-top: 1px solid var(--border);
  background: var(--bg);
}

.composer textarea {
  flex: 1;
  resize: none;
  max-height: 160px;
  min-height: 42px;
  padding: 11px 14px;
  border-radius: 10px;
  line-height: 1.5;
}
</style>
