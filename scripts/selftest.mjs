#!/usr/bin/env node
// Model-free checks for the bundle. Run from the package root: node scripts/selftest.mjs
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { apply } from '../index.js'

const dataFile = new URL('../data/answers.jsonl', import.meta.url)
const manifestFile = new URL('../data/manifest.json', import.meta.url)
const docsFile = new URL('../docs/COGNITIVE_MODEL.md', import.meta.url)
const manifest = JSON.parse(fs.readFileSync(manifestFile, 'utf8'))
const docs = fs.readFileSync(docsFile, 'utf8')
const cited = [...new Set(docs.match(/https:\/\/www\.zhihu\.com\/question\/\d+\/answer\/\d+/g) || [])]
assert(cited.length > 0, 'docs should cite corpus answers')

const tools = new Map()
apply({
  tools: {
    register(tool) {
      tools.set(tool.name, tool)
      return () => {}
    },
  },
})
assert.deepEqual([...tools.keys()].sort(), ['mocangli_read', 'mocangli_search'])

const search = tools.get('mocangli_search')
const read = tools.get('mocangli_read')

if (!fs.existsSync(dataFile)) {
  await assert.rejects(() => search.execute({ query: '模糊耐受度' }, {}), /本地语料尚未初始化/)
  assert.equal(process.argv.includes('--require-data'), false, 'corpus is required by --require-data')
  console.log('selftest (public, corpus not initialized) ok: 2 tools, prompt/docs/manifest readable; run scripts/sync_corpus.py before retrieval')
  process.exit(0)
}

const rows = fs.readFileSync(dataFile, 'utf8').trim().split('\n').map((line) => JSON.parse(line))
const answerRows = rows.filter((row) => row.content_type !== 'article')
const articleRows = rows.filter((row) => row.content_type === 'article')
assert.equal(rows.length, manifest.counts.documents, 'corpus should match manifest document count')
assert.equal(answerRows.length, manifest.counts.answers, 'corpus should match manifest answer count')
assert.equal(articleRows.length, manifest.counts.articles, 'corpus should match manifest article count')
assert(rows.length >= 842, 'corpus must not shrink below the initial snapshot')
assert.equal(new Set(rows.map((row) => row.id)).size, rows.length, 'answer ids should be unique')
assert.equal(new Set(answerRows.map((row) => row.question_id)).size, manifest.counts.unique_questions)
assert(rows.every((row) => row.author_token === 'canglimo'))
assert.equal(rows.reduce((sum, row) => sum + [...row.content].length, 0), manifest.counts.chars)
assert.equal(rows.reduce((sum, row) => sum + Number(row.vote || 0), 0), manifest.counts.votes)
const previewRows = rows.filter((row) => row.content_scope === 'paid_column_free_preview')
assert.equal(previewRows.length, manifest.counts.paid_column_free_previews, 'manifest should count paid-column free previews')
assert(previewRows.every((row) => row.answer_type === 'paid_column_content' && row.is_partial === true && row.is_free === false && row.chars === [...row.content].length), 'paid-column previews should be explicitly marked and self-consistent')
const freeFullRows = rows.filter((row) => row.content_scope === 'paid_column_free_full')
assert.equal(freeFullRows.length, manifest.counts.paid_column_free_full_answers + manifest.counts.paid_column_free_full_articles)
assert(freeFullRows.every((row) => row.is_free === true && row.is_partial === false && row.chars === [...row.content].length), 'free-column full rows should be marked full and self-consistent')
assert.equal(answerRows.filter((row) => row.is_partial !== true).length, manifest.counts.full_answers, 'full_answers should exclude partial answer previews')
assert.equal(articleRows.filter((row) => row.is_partial !== true).length, manifest.counts.full_articles)
assert.equal(rows.filter((row) => row.is_partial !== true).length, manifest.counts.full_documents)

const corpusUrls = new Set(rows.map((row) => row.url))
assert.equal(cited.length > 0, true)
assert(cited.every((url) => corpusUrls.has(url)), 'every cited answer URL must exist in the corpus')

const found = await search.execute({ query: '深度思考 自我校准', limit: 3 }, {})
assert(found.total > 0)
assert(found.results.some((item) => item.id === '2090202882184421544'))
assert(found.results.every((item) => item.kind === 'answer' || item.kind === 'article'))
assert.equal(typeof search.output.render({}, found)[0].text, 'string')

const answer = await read.execute({ id: '2090202882184421544', maxChars: 600 }, {})
assert.equal(answer.content.length, 600)
assert.equal(answer.truncated, true)
assert.equal(answer.kind, 'answer')
assert.equal(answer.partial, false)
assert.equal(answer.url, 'https://www.zhihu.com/question/1938863202361415169/answer/2090202882184421544')
if (previewRows.length > 0) {
  const preview = await read.execute({ id: previewRows[0].id, maxChars: 600 }, {})
  assert.equal(preview.partial, true, 'paid-column free previews should be marked partial when read')
  assert.equal(preview.kind, 'answer')
}
if (articleRows.length > 0) {
  const article = await read.execute({ id: articleRows[0].id, maxChars: 600 }, {})
  assert.equal(article.kind, 'article')
  assert.equal(article.partial, false)
}
await assert.rejects(() => read.execute({ id: 'does-not-exist' }, {}), /没有找到/)

console.log(`selftest ok: ${rows.length} documents (${manifest.counts.answers} answers + ${manifest.counts.articles} articles; ${manifest.counts.full_documents} full + ${manifest.counts.paid_column_free_previews} partial previews), ${manifest.counts.chars} chars, ${cited.length} cited URLs verified, ${tools.size} tools`)
