<template>
  <section class="page" data-module="custody-handover">
    <header class="page-head">
      <div>
        <h2>馆际移交与归还交接</h2>
        <p class="page-desc">
          馆际保管移交后，旧馆与新单位分别从「外借开放件」与「归还入口」办理；
          凭同一原归还号查回历史交还、核对越权新借出，并给现场人员可执行的交收指引。
        </p>
      </div>
    </header>

    <div class="analysis-form">
      <label>
        <span>藏品编号</span>
        <input v-model="collectionNo" data-testid="handover-code" placeholder="如 ARTI-0002" />
      </label>
      <label>
        <span>原归还号</span>
        <input v-model="returnNo" data-testid="handover-return-no" placeholder="如 GH-2026-0002" />
      </label>
      <label>
        <span>经办单位</span>
        <input v-model="unit" list="handover-units" data-testid="handover-unit" placeholder="核对归属/补签权限" />
        <datalist id="handover-units">
          <option value="省博物馆瓷器库"></option>
          <option value="市陶瓷博物馆新馆瓷器库"></option>
          <option value="市考古遗址博物馆"></option>
        </datalist>
      </label>
      <button class="btn primary" data-testid="handover-query" type="button" @click="loadGuide">交接指引</button>
      <button class="btn" data-testid="return-query" type="button" @click="loadHistory">历史交还调阅</button>
      <button class="btn" data-testid="cert-query" type="button" @click="loadCertificate">交接凭据</button>
    </div>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <template v-if="guide">
      <div class="stat-row">
        <article class="stat-card">
          <span class="stat-label">藏品 / 现归属单位</span>
          <strong class="stat-value" style="font-size:15px">{{ guide.藏品名称 }}（{{ guide.藏品编号 }}）</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">现归属单位</span>
          <strong class="stat-value" style="font-size:15px">{{ guide.现归属单位 || '—' }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">交收仓点（司机送达点）</span>
          <strong class="stat-value" style="font-size:15px">{{ guide.交接仓点 || '—' }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">能否签发注销</span>
          <strong class="stat-value" :style="{ fontSize: '15px', color: guide.can_cancel ? '#15803d' : '#b42318' }">
            {{ guide.can_cancel ? '可以' : '拦截' }}
          </strong>
        </article>
      </div>

      <p v-if="guide.blockers.length" class="error-text">
        拦截原因：{{ guide.blockers.join('；') }}
      </p>

      <h3>现场可执行交接步骤</h3>
      <div class="table-scroll"><table class="data-table">
        <thead><tr><th>步骤</th><th>动作</th><th>执行方</th><th>说明</th></tr></thead>
        <tbody>
          <tr v-for="step in guide.steps" :key="step.step">
            <td>{{ step.step }}</td>
            <td>{{ step.动作 }}</td>
            <td>{{ step.执行方 }}</td>
            <td>{{ step.说明 }}</td>
          </tr>
        </tbody>
      </table></div>
    </template>

    <template v-if="certificate">
      <h3>现场交接凭据（可执行 / 可查回）</h3>
      <div class="table-scroll"><table class="data-table">
        <tbody>
          <tr><th>原归还号</th><td>{{ certificate.原归还号 }}</td><th>交接凭据号</th><td>{{ certificate.交接凭据号 }}</td></tr>
          <tr><th>当时藏品号</th><td>{{ certificate.当时藏品号 }}</td><th>责任单位</th><td>{{ certificate.责任单位 }}</td></tr>
          <tr><th>交接仓点</th><td>{{ certificate.交接仓点 }}</td><th>当前状态</th><td>{{ certificate.当前状态 }}</td></tr>
          <tr><th>押运司机</th><td>{{ certificate.押运司机 }}</td><th>运输任务号</th><td>{{ certificate.运输任务号 }}</td></tr>
        </tbody>
      </table></div>
      <ul class="guide-list">
        <li v-for="(line, idx) in certificate.现场执行指引" :key="idx">{{ line }}</li>
      </ul>
    </template>

    <template v-if="history">
      <h3>办过的外借交还（按当时藏品号 / 责任单位调阅）</h3>
      <p class="page-desc">共 {{ history.total }} 条已结交归档记录。</p>
      <div class="table-scroll"><table class="data-table">
        <thead>
          <tr><th>原归还号</th><th>当时藏品号</th><th>责任单位</th><th>借用单位</th><th>交接仓点</th><th>交接凭据号</th><th>状态</th></tr>
        </thead>
        <tbody>
          <tr v-for="item in history.items" :key="item.id">
            <td>{{ item.原归还号 }}</td>
            <td>{{ item.当时藏品号 }}</td>
            <td>{{ item.责任单位 }}</td>
            <td>{{ item.借用单位 }}</td>
            <td>{{ item.交接仓点 }}</td>
            <td>{{ item.交接凭据号 }}</td>
            <td>{{ item.status }}</td>
          </tr>
          <tr v-if="!history.items.length">
            <td colspan="7" class="empty-state">没有匹配的已归档交还记录</td>
          </tr>
        </tbody>
      </table></div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue'

import { fetchJson } from '@/api/client'

type GuideStep = { step: number; 动作: string; 执行方: string; 说明: string }
type Guide = {
  藏品编号: string
  藏品名称: string
  现归属单位: string
  交接仓点: string
  can_cancel: boolean
  blockers: string[]
  steps: GuideStep[]
}
type Certificate = {
  原归还号: string
  当时藏品号: string
  责任单位: string
  交接仓点: string
  交接凭据号: string
  当前状态: string
  运输任务号: string
  押运司机: string
  现场执行指引: string[]
}
type HistoryResult = {
  total: number
  items: {
    id: number
    原归还号: string
    当时藏品号: string
    责任单位: string
    借用单位: string
    交接仓点: string
    交接凭据号: string
    status: string
  }[]
}

const collectionNo = ref('ARTI-0002')
const returnNo = ref('GH-2026-0002')
const unit = ref('')
const guide = ref<Guide | null>(null)
const certificate = ref<Certificate | null>(null)
const history = ref<HistoryResult | null>(null)
const errorMessage = ref('')

function qs(params: Record<string, string>): string {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value) query.set(key, value)
  })
  return query.toString()
}

async function loadGuide() {
  errorMessage.value = ''
  certificate.value = null
  history.value = null
  if (!collectionNo.value) {
    errorMessage.value = '请先填写藏品编号'
    return
  }
  try {
    guide.value = await fetchJson<Guide>(
      `/api/cross/handover-guide?${qs({
        collection_no: collectionNo.value,
        return_no: returnNo.value,
        unit: unit.value,
      })}`,
    )
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '交接指引读取失败'
  }
}

async function loadCertificate() {
  errorMessage.value = ''
  if (!returnNo.value) {
    errorMessage.value = '请先填写原归还号'
    return
  }
  try {
    certificate.value = await fetchJson<Certificate>(
      `/api/cross/handover-certificate?${qs({ return_no: returnNo.value })}`,
    )
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '交接凭据读取失败'
  }
}

async function loadHistory() {
  errorMessage.value = ''
  guide.value = null
  certificate.value = null
  try {
    history.value = await fetchJson<HistoryResult>(
      `/api/cross/historical-returns?${qs({
        collection_no: collectionNo.value,
        return_no: returnNo.value,
        responsible_unit: unit.value,
      })}`,
    )
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '历史交还调阅失败'
  }
}
</script>
