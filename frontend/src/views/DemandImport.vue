<template>
  <div>
    <!-- 筛选条件 -->
    <el-card style="margin-bottom:12px">
      <el-form :inline="true">
        <el-form-item label="版本">
          <el-select v-model="filters.version" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:160px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.versions" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户">
          <el-select v-model="filters.customer" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:140px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.customers" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目组">
          <el-select v-model="filters.project_team" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:140px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.project_teams" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目">
          <el-select v-model="filters.project" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:140px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.projects" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="型号">
          <el-select v-model="filters.model" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:140px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.models" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户PN">
          <el-select v-model="filters.customer_pn" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:160px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.customer_pns" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 操作按钮 -->
    <el-form :inline="true">
      <el-form-item>
        <el-button type="primary" @click="openManualDialog">手动新增需求</el-button>
        <el-button type="success" @click="handleUpload">上传Excel导入</el-button>
        <el-button @click="downloadTemplate">下载模板</el-button>
        <el-button type="danger" :disabled="!selectedIds.length" @click="handleBatchDelete">批量删除({{selectedIds.length}})</el-button>
      </el-form-item>
    </el-form>

    <!-- 数据表格 -->
    <el-table :data="list" border stripe v-loading="loading" @selection-change="onSelectionChange" max-height="calc(100vh - 300px)">
      <el-table-column type="selection" width="45" align="center" />
      <el-table-column prop="version" label="版本" width="100" fixed="left" align="center" />
      <el-table-column prop="project_team" label="项目组" width="85" fixed="left" align="center" />
      <el-table-column prop="customer" label="客户" width="85" fixed="left" align="center" />
      <el-table-column prop="project" label="项目" width="85" fixed="left" align="center" />
      <el-table-column prop="model" label="型号" width="110" fixed="left" align="center" />
      <el-table-column prop="customer_pn" label="客户PN" width="150" fixed="left" align="center" />
      <el-table-column v-for="dh in dateHeaders" :key="dh" :label="dh" width="110" align="center">
        <template #default="{row}">
          {{ getDateQty(row, dh) }}
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="155" align="center" />
      <el-table-column label="操作" width="80" fixed="right" align="center">
        <template #default="{row}">
          <el-button size="small" text type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" v-model:page-size="pageSize" :total="total"
      :page-sizes="[50,100,200,500,1000]"
      layout="total,sizes,prev,pager,next" @current-change="fetchData" @size-change="fetchData"
      style="margin-top:16px;justify-content:flex-end" />
    <!-- 手动新增对话框 -->
    <el-dialog title="手动新增需求" v-model="dialogVisible" width="700px" @close="resetManualForm">
      <el-form :model="mForm" ref="mFormRef" label-width="110px">
        <el-row :gutter="20">
          <el-col :span="8"><el-form-item label="项目组"><el-input v-model="mForm.project_team" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="客户"><el-input v-model="mForm.customer" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="项目"><el-input v-model="mForm.project" /></el-form-item></el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="8"><el-form-item label="型号"><el-input v-model="mForm.model" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="客户PN"><el-input v-model="mForm.customer_pn" /></el-form-item></el-col>
        </el-row>
        <el-divider>动态日期列</el-divider>
        <div v-for="(dd, idx) in mForm.dynamic_dates" :key="idx" style="display:flex;gap:8px;margin-bottom:8px;align-items:center">
          <el-input v-model="dd.date_label" placeholder="日期标签(如2026-05-10需求量)" style="width:260px" />
          <el-input-number v-model="dd.quantity" :min="0" placeholder="数量" style="width:140px" />
          <el-button type="danger" circle size="small" @click="mForm.dynamic_dates.splice(idx,1)">X</el-button>
        </div>
        <el-button size="small" @click="mForm.dynamic_dates.push({date_label:'',quantity:0})"
          :disabled="mForm.dynamic_dates.length >= 10">+ 添加日期列({{mForm.dynamic_dates.length}}/10)</el-button>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible=false">取消</el-button>
        <el-button type="primary" @click="handleManualSubmit">确定</el-button>
      </template>
    </el-dialog>

    <input ref="fileInput" type="file" accept=".xlsx,.xls" style="display:none" @change="onFileUpload" />
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as XLSX from 'xlsx'
import api from '../api'

const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)
const selectedIds = ref([])
const knownDateHeaders = ref([])

const filters = reactive({
  version: [],
  customer: [],
  project_team: [],
  project: [],
  model: [],
  customer_pn: [],
})

const filterOpts = reactive({
  versions: [],
  customers: [],
  project_teams: [],
  projects: [],
  models: [],
  customer_pns: [],
})

const dateHeaders = computed(() => {
  const headers = []
  const seen = new Set()
  for (const h of knownDateHeaders.value) {
    if (!seen.has(h)) { seen.add(h); headers.push(h) }
  }
  for (const item of list.value) {
    for (const dd of item.dynamic_dates || []) {
      if (!seen.has(dd.date_label)) {
        seen.add(dd.date_label)
        headers.push(dd.date_label)
      }
    }
  }
  return headers
})

function getDateQty(row, label) {
  const dd = (row.dynamic_dates || []).find(d => d.date_label === label)
  return dd ? dd.quantity : ''
}

function buildFilterParams() {
  const p = {}
  for (const [k, v] of Object.entries(filters)) {
    if (v.length) p[k] = v.join(',')
  }
  return p
}

onMounted(async () => {
  await loadFilterOpts()
  // 默认选中最新版本
  if (filterOpts.versions.length) {
    filters.version = [filterOpts.versions[0]]
  }
  await fetchData()
})

async function loadFilterOpts() {
  try {
    const { data } = await api.get('/demands/filters')
    Object.assign(filterOpts, data)
  } catch { /* ignore */ }
}

function onFilterChange() {
  page.value = 1
  fetchData()
}

async function fetchData() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value, ...buildFilterParams() }
    const { data } = await api.get('/demands/', { params })
    list.value = data.items
    total.value = data.total
  } finally { loading.value = false }
}

// Manual
const dialogVisible = ref(false)
const mForm = reactive({ project_team: '', customer: '', project: '', model: '', customer_pn: '', dynamic_dates: [{ date_label: '', quantity: 0 }] })
const mFormRef = ref(null)

function openManualDialog() { dialogVisible.value = true }
function resetManualForm() {
  Object.assign(mForm, { project_team: '', customer: '', project: '', model: '', customer_pn: '', dynamic_dates: [{ date_label: '', quantity: 0 }] })
}

async function handleManualSubmit() {
  await api.post('/demands/', mForm)
  ElMessage.success('创建成功')
  dialogVisible.value = false
  await loadFilterOpts()
  await fetchData()
}

// Upload
const fileInput = ref(null)
function handleUpload() { fileInput.value.click() }
async function onFileUpload(e) {
  const file = e.target.files[0]
  if (!file) return
  const fd = new FormData()
  fd.append('file', file)
  const { data } = await api.post('/demands/upload', fd)
  if (data.date_cols?.length) knownDateHeaders.value = data.date_cols
  ElMessage.success(data.message)
  await loadFilterOpts()
  // 自动筛选到刚上传的版本
  if (data.version) {
    filters.version = [data.version]
  }
  page.value = 1
  await fetchData()
  fileInput.value.value = ''
}

async function handleDelete(id) {
  await ElMessageBox.confirm('确定删除？', '确认', { type: 'warning' })
  await api.delete(`/demands/${id}`)
  ElMessage.success('已删除')
  await loadFilterOpts()
  await fetchData()
}

function onSelectionChange(sel) { selectedIds.value = sel.map(s => s.id) }

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedIds.value.length}条需求？`, '确认', { type: 'warning' })
  await api.post('/demands/batch-delete', selectedIds.value)
  ElMessage.success('已删除')
  selectedIds.value = []
  await loadFilterOpts()
  await fetchData()
}

function downloadTemplate() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const fixedHeaders = ['版本', '项目组', '客户', '项目', '型号', '客户PN']
  const daysInMonth = new Date(year, now.getMonth() + 1, 0).getDate()
  const dateHeaders = []
  for (let d = 2; d <= daysInMonth; d += 2) {
    dateHeaders.push(`${year}-${month}-${String(d).padStart(2, '0')}`)
  }
  dateHeaders.push(`${year}-${month}`)
  const headers = [...fixedHeaders, ...dateHeaders]
  const sample = ['V20260101-001', 'PCBA组', 'Apple', 'IPhone17', 'Pro', 'PN-001', ...dateHeaders.map((_, i) => i === dateHeaders.length - 1 ? 5000 : 500)]
  const ws = XLSX.utils.aoa_to_sheet([headers, sample])
  ws['!cols'] = headers.map(h => ({ wch: h.length > 10 ? 16 : 12 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '需求模板')
  XLSX.writeFile(wb, '动态日期需求模板.xlsx')
}
</script>
