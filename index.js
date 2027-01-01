import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const DATA_FILE = fileURLToPath(new URL('./data/answers.jsonl', import.meta.url))
const PACKAGE_ROOT = fileURLToPath(new URL('.', import.meta.url))
const SYNC_SCRIPT = fileURLToPath(new URL('./scripts/sync_corpus.py', import.meta.url))
const SOURCE_URL = 'https://huggingface.co/datasets/KrisTHL181/zhihu-qa'

const BM25_K1 = 1.35
const BM25_B = 0.72

export const inject = ['tools']

/** A compact bigram BM25 index: adequate for Chinese topic lookup without native dependencies. */
class CorpusIndex {
  constructor(rows) {
    this.rows = rows
    this.byId = new Map(rows.map((row) => [String(row.id), row]))
    this.postings = new Map()
    this.docLengths = new Array(rows.length).fill(0)
    this.avgLength = 1

    for (let i = 0; i < rows.length; i++) {
      const row = rows[i]
      const titleTokens = tokenize(row.question)
      const contentTokens = tokenize(row.content)
      const tokens = contentTokens.concat(titleTokens, titleTokens)
      this.docLengths[i] = tokens.length
      const counts = new Map()
      for (const token of tokens) counts.set(token, (counts.get(token) || 0) + 1)
      for (const [token, count] of counts) {
        let posting = this.postings.get(token)
        if (!posting) {
          posting = new Map()
          this.postings.set(token, posting)
        }
        posting.set(i, count)
      }
    }
    const totalLength = this.docLengths.reduce((sum, value) => sum + value, 0)
    this.avgLength = Math.max(1, totalLength / Math.max(1, rows.length))
  }

  search(rawQuery, limit) {
    const query = String(rawQuery || '').trim()
    if (!query) throw new Error('query 不能为空。')
    if (query.length > 240) throw new Error('query 过长，请控制在 240 个字符以内。')
    const qTokens = tokenize(query)
    const qUnique = [...new Set(qTokens)]
    if (qUnique.length === 0) throw new Error('query 中没有可检索的中文或字母数字内容。')

    const scores = new Float64Array(this.rows.length)
    const docCount = this.rows.length
    for (const token of qUnique) {
      const posting = this.postings.get(token)
      if (!posting) continue
      const df = posting.size
      const idf = Math.log(1 + (docCount - df + 0.5) / (df + 0.5))
      for (const [i, tf] of posting) {
        const dl = this.docLengths[i]
        scores[i] += idf * (tf * (BM25_K1 + 1)) / (tf + BM25_K1 * (1 - BM25_B + BM25_B * dl / this.avgLength))
      }
    }

    // Phrase/substring signals are useful where bigram overlap alone is noisy.
    const segments = phraseSegments(query)
    for (let i = 0; i < this.rows.length; i++) {
      const row = this.rows[i]
      const title = normalize(row.question)
      const content = normalize(row.content)
      for (const segment of segments) {
        if (segment.length < 2) continue
        if (title.includes(segment)) scores[i] += 4.5
        if (content.includes(segment)) scores[i] += 1.5
      }
      if (scores[i] > 0) {
        // A tiny prior for the author's higher-engagement answers; does not dominate lexical fit.
        scores[i] += Math.log1p(Number(row.vote) || 0) * 0.015
      }
    }

    const ranked = []
    for (let i = 0; i < scores.length; i++) {
      if (scores[i] > 0) ranked.push([i, scores[i]])
    }
    ranked.sort((a, b) => b[1] - a[1] || (Number(this.rows[b[0]].vote) || 0) - (Number(this.rows[a[0]].vote) || 0))

    const results = ranked.slice(0, limit).map(([i]) => {
      const row = this.rows[i]
      return {
        id: String(row.id),
        question: row.question,
        url: row.url,
        date: isoDate(row.created_time),
        votes: Number(row.vote) || 0,
        snippet: snippet(row, query, segments),
        kind: contentType(row),
        partial: isPaidPreviewRow(row),
      }
    })
    return { total: ranked.length, results }
  }
}

function normalize(text) {
  return String(text || '').toLowerCase().normalize('NFKC')
}

function tokenize(text) {
  const value = normalize(text)
  const tokens = []
  const cjkSeqs = value.match(/[\u3400-\u4dbf\u4e00-\u9fff]+/g) || []
  for (const seq of cjkSeqs) {
    if (seq.length === 1) tokens.push(seq)
    else {
      for (let i = 0; i + 1 < seq.length; i++) tokens.push(seq.slice(i, i + 2))
    }
  }
  const latin = value.match(/[a-z0-9][a-z0-9.+#_-]*/g) || []
  for (const word of latin) tokens.push(word)
  return tokens
}

function phraseSegments(query) {
  return normalize(query)
    .split(/[\s,，。；;！!？?、/"“”‘’()（）\[\]【】]+/)
    .map((part) => part.trim())
    .filter(Boolean)
    .sort((a, b) => b.length - a.length)
}

function isoDate(seconds) {
  const value = Number(seconds)
  if (!Number.isFinite(value) || value <= 0) return 'unknown'
  return new Date(value * 1000).toISOString().slice(0, 10)
}

function plainText(markdown) {
  return String(markdown || '')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/[*_`>#]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function isPaidPreviewRow(row) {
  return row?.content_scope === 'paid_column_free_preview' || row?.is_partial === true
}

function contentType(row) {
  return row?.content_type === 'article' ? 'article' : 'answer'
}

function snippet(row, query, segments) {
  const content = plainText(row.content)
  const title = plainText(row.question)
  const probes = [query, ...segments].map(normalize).filter((part) => part.length >= 2)
  let hit = -1
  let hitLength = 0
  for (const probe of probes) {
    const at = normalize(content).indexOf(probe)
    if (at >= 0) {
      hit = at
      hitLength = probe.length
      break
    }
  }
  if (hit < 0) {
    const cleaned = content || title
    return cleaned.length > 300 ? `${cleaned.slice(0, 300)}…` : cleaned
  }
  const radiusBefore = 105
  const radiusAfter = 190
  const start = Math.max(0, hit - radiusBefore)
  const end = Math.min(content.length, hit + hitLength + radiusAfter)
  return `${start > 0 ? '…' : ''}${content.slice(start, end)}${end < content.length ? '…' : ''}`
}

const SEARCH_DESCRIPTION = '在墨苍离的本地知乎语料（公开回答与付费专栏免费文章）中做全文检索，返回相关条目（kind=answer/article）的 id、标题、日期、赞同数、链接和命中片段。标记 partial 的条目是付费文章公开试读节选，不是全文；引用时要说明。用户问他的观点、想找原始论证、核对某句话是否出自他时先用它。检索是字面匹配，中文请用具体主题词，可多换关键词。它不是实时知乎搜索，也不等于他的全部作品；当前语料规模以 manifest 为准。'

const READ_DESCRIPTION = '按 id 读取一篇墨苍离的知乎回答或付费专栏文章，最多返回 maxChars 个字符的正文片段。先用 mocangli_search 获取 id；核对原意、上下文和限定条件时使用。返回 kind 区分回答/文章；若 partial=true，说明只是付费文章公开试读节选，不能当全文，引用时要注明。引用时保持简短并给出处，不要整篇转载。'

const SEARCH_PARAMETERS = {
  type: 'object',
  properties: {
    query: {
      type: 'string',
      description: '中文主题词、关键词或短句（最多 240 字符）。例如“原生家庭 主体性”“聪明人 底层”“努力 回报”。',
    },
    limit: {
      type: 'integer',
      minimum: 1,
      maximum: 8,
      description: '返回条数，默认 5，最多 8。',
    },
  },
  required: ['query'],
  additionalProperties: false,
}

const SEARCH_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['total', 'results'],
  properties: {
    total: { type: 'integer' },
    results: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['id', 'question', 'url', 'date', 'votes', 'snippet', 'kind', 'partial'],
        properties: {
          id: { type: 'string' },
          question: { type: 'string' },
          url: { type: 'string' },
          date: { type: 'string' },
          votes: { type: 'integer' },
          snippet: { type: 'string' },
          kind: { type: 'string' },
          partial: { type: 'boolean' },
        },
      },
    },
  },
}

const READ_PARAMETERS = {
  type: 'object',
  properties: {
    id: {
      type: 'string',
      description: 'mocangli_search 返回的条目 id。',
    },
    maxChars: {
      type: 'integer',
      minimum: 500,
      maximum: 10000,
      description: '正文最多返回的字符数，默认 3000。需要读完整回答时最多给 10000；很长时用 bash 读取本地数据文件或分次用更大 maxChars。',
    },
  },
  required: ['id'],
  additionalProperties: false,
}

const READ_OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['id', 'question', 'url', 'date', 'votes', 'chars', 'content', 'truncated', 'kind', 'partial'],
  properties: {
    id: { type: 'string' },
    question: { type: 'string' },
    url: { type: 'string' },
    date: { type: 'string' },
    votes: { type: 'integer' },
    chars: { type: 'integer' },
    content: { type: 'string' },
    truncated: { type: 'boolean' },
    kind: { type: 'string' },
    partial: { type: 'boolean' },
  },
}

function requireObjectArgs(args, where) {
  if (!args || typeof args !== 'object' || Array.isArray(args)) {
    throw new Error(`${where} 的参数必须是一个对象。`)
  }
  return args
}

function renderSearch(_args, value) {
  const header = value.total === 0
    ? '没有检索到匹配的条目。可以换更短、更口语的关键词再试；不要把“没检索到”说成“他没说过”。'
    : `共 ${value.total} 篇候选，展示最相关的 ${value.results.length} 篇（本地字面检索，非实时知乎）。`
  const blocks = value.results.map((item, index) => [
    `[${index + 1}] ${item.question}`,
    `id: ${item.id} · ${item.date} · ${item.votes} 赞${item.kind === 'article' ? ' · 文章' : ''}${item.partial ? ' · 付费专栏免费试读节选' : ''}`,
    item.url,
    item.snippet,
  ].join('\n'))
  return [{ type: 'text', text: [header, ...blocks].join('\n\n') }]
}

function renderRead(_args, value) {
  const footer = value.truncated ? `\n\n[已截断：原文 ${value.chars} 字，本次返回 ${value.content.length} 字]` : ''
  const partialNote = value.partial ? '\n\n[付费专栏免费试读：仅包含公开节选，不是全文]' : ''
  return [{
    type: 'text',
    text: `【${value.kind === 'article' ? '文章' : '回答'}｜${value.question}】\n${value.date} · ${value.votes} 赞\n${value.url}\n\n${value.content}${footer}${partialNote}`,
  }]
}

/**
 * Register two tools into this preset's tool scope. The corpus loads lazily and
 * is reloaded when the file changes, so a public checkout can be installed
 * without answer text and initialized afterwards without restarting the host.
 */
export function apply(ctx) {
  let cached = null

  function corpus() {
    const file = process.env.MOCANGLI_CORPUS_FILE
      ? path.resolve(process.env.MOCANGLI_CORPUS_FILE)
      : DATA_FILE
    let stat
    try {
      stat = fs.statSync(file)
    } catch (error) {
      if (error?.code !== 'ENOENT') throw error
      throw new Error(
        `本地语料尚未初始化（缺少 ${file}）。请运行：python3 ${JSON.stringify(SYNC_SCRIPT)}`
        + `（包目录：${PACKAGE_ROOT}）。它会把公开语料 ${SOURCE_URL} 按作者拉取到本地；完成后重试即可，无需重启。`,
      )
    }
    if (cached && cached.file === file && cached.mtimeMs === stat.mtimeMs && cached.size === stat.size) {
      return cached.index
    }
    const rows = fs.readFileSync(file, 'utf8')
      .split('\n')
      .filter((line) => line.trim() !== '')
      .map((line) => JSON.parse(line))
    if (rows.length === 0) {
      throw new Error('本地语料为空。请运行 scripts/sync_corpus.py 重新同步。')
    }
    cached = { file, mtimeMs: stat.mtimeMs, size: stat.size, index: new CorpusIndex(rows) }
    return cached.index
  }

  ctx.tools.register({
    name: 'mocangli_search',
    description: SEARCH_DESCRIPTION,
    parameters: SEARCH_PARAMETERS,
    output: { schema: SEARCH_OUTPUT_SCHEMA, render: renderSearch },
    host: 'independent',
    async execute(args) {
      const input = requireObjectArgs(args, 'mocangli_search')
      const limit = input.limit === undefined ? 5 : input.limit
      if (!Number.isInteger(limit) || limit < 1 || limit > 8) {
        throw new Error('limit 必须是 1 到 8 之间的整数。')
      }
      const found = corpus().search(input.query, limit)
      return { total: found.total, results: found.results }
    },
  })

  ctx.tools.register({
    name: 'mocangli_read',
    description: READ_DESCRIPTION,
    parameters: READ_PARAMETERS,
    output: { schema: READ_OUTPUT_SCHEMA, render: renderRead },
    host: 'independent',
    async execute(args) {
      const input = requireObjectArgs(args, 'mocangli_read')
      const id = String(input.id || '').trim()
      const row = corpus().byId.get(id)
      if (!row) throw new Error(`没有找到 id=${JSON.stringify(id)} 的条目。请先用 mocangli_search 获取正确 id。`)
      const maxChars = input.maxChars === undefined ? 3000 : input.maxChars
      if (!Number.isInteger(maxChars) || maxChars < 500 || maxChars > 10000) {
        throw new Error('maxChars 必须是 500 到 10000 之间的整数。')
      }
      const raw = String(row.content || '')
      const truncated = raw.length > maxChars
      const content = truncated ? raw.slice(0, maxChars) : raw
      return {
        id: String(row.id),
        question: String(row.question),
        url: String(row.url),
        date: isoDate(row.created_time),
        votes: Number(row.vote) || 0,
        chars: raw.length,
        content,
        truncated,
        kind: contentType(row),
        partial: isPaidPreviewRow(row),
      }
    },
  })
}

/** Exported for local unit checks; the DSH loader uses `apply`. */
export function createIndexFromFile(file = DATA_FILE) {
  const rows = fs.readFileSync(file, 'utf8')
    .split('\n')
    .filter((line) => line.trim() !== '')
    .map((line) => JSON.parse(line))
  return new CorpusIndex(rows)
}

export { SOURCE_URL }
