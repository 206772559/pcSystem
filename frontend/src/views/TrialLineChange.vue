<template>
  <div>
    <el-card style="margin-bottom:12px">
      <el-form :inline="true">
        <el-form-item label="月份">
          <el-select v-model="filter.plan_month" clearable @change="fetchData" style="width:140px">
            <el-option v-for="m in monthOptions" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="线体">
          <el-select v-model="filter.line_nos" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:200px" @change="fetchData">
            <el-option v-for="l in lineOptions" :key="l.line_no" :label="l.line_name" :value="l.line_no" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="success" @click="openCreate">新增记录</el-button>
          <el-button @click="handleImport">批量导入</el-button>
          <el-button @click="downloadTemplate">下载模板</el-button>
          <el-button v-if="selectedIds.length" type="danger" @click="handleBatchDelete">批量删除({{selectedIds.length}})</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-table :data="list" border stripe v-loading="loading" @selection-change="onSelectionChange" max-height="calc(100vh - 235px)">
      <el-table-column type="selection" width="45" align="center" />
      <el-table-column prop="plan_month" label="月份" width="100" align="center" />
      <el-table-column prop="line_no" label="线体" width="100" align="center" />
      <el-table-column prop="trial_qty" label="试产次数" width="90" align="center" />
      <el-table-column prop="trial_time_per" label="单次试产时间" width="120" align="center" />
      <el-table-column prop="change_times" label="换线次数" width="90" align="center" />
      <el-table-column prop="change_time_per" label="单次换线时间" width="120" align="center" />
      <el-table-column prop="maintenance_time" label="保养时间" width="100" align="center" />
      <el-table-column prop="remark" label="备注" min-width="120" align="center" />
      <el-table-column prop="created_at" label="创建时间" width="160" align="center" />
      <el-table-column label="操作" width="150" fixed="right" align="center">
        <template #default="{row}">
          <el-button size="small" text type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" text type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" v-model:page-size="pageSize" :total="total"
      :page-sizes="[50,100,200,500,1000]"
      layout="total,sizes,prev,pager,next" @current-change="fetchData" @size-change="fetchData"
      style="margin-top:16px;justify-content:flex-end" />

    <el-dialog :title="editing ? '编辑线体信息' : '新增线体信息'" v-model="dialogVisible" width="550px" @close="resetForm">
      <el-form :model="form" ref="formRef" label-width="120px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="月份">
              <el-select v-model="form.plan_month" style="width:100%">
                <el-option v-for="m in monthOptions" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="线体">
              <el-select v-model="form.line_no" style="width:100%">
                <el-option v-for="l in lineOptions" :key="l.line_no" :label="l.line_name" :value="l.line_no" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="试产次数"><el-input-number v-model="form.trial_qty" :min="0" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="单次试产时间"><el-input-number v-model="form.trial_time_per" :min="0" :precision="1" /></el-form-item></el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="换线次数"><el-input-number v-model="form.change_times" :min="0" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="单次换线时间"><el-input-number v-model="form.change_time_per" :min="0" :precision="1" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="保养时间"><el-input-number v-model="form.maintenance_time" :min="0" :precision="1" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="form.remark" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible=false">取消</el-button>
        <el-button type="primary" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>

    <input ref="fileInput" type="file" accept=".xlsx,.xls" style="display:none" @change="onFileChange" />
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as XLSX from 'xlsx'
import api from '../api'

const list = ref([]); const total = ref(0); const page = ref(1); const pageSize = ref(50)
const loading = ref(false)
const filter = reactive({ plan_month: '', line_nos: [] })
const lineOptions = ref([])
const selectedIds = ref([])

const monthOptions = []
const now = new Date()
for (let y = 2025; y <= 2028; y++) {
  for (let m = 1; m <= 12; m++) {
    monthOptions.push(`${y}-${String(m).padStart(2, '0')}`)
  }
}

onMounted(() => { fetchLines(); fetchData() })
async function fetchLines() { const { data } = await api.get('/lines/'); lineOptions.value = data }
async function fetchData() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (filter.plan_month) params.plan_month = filter.plan_month
    if (filter.line_nos.length) params.line_no = filter.line_nos.join(',')
    const { data } = await api.get('/trial-changes/', { params })
    list.value = data.items; total.value = data.total
  } finally { loading.value = false }
}

const dialogVisible = ref(false); const editing = ref(null)
const form = reactive({ line_no:'', plan_month:'2026-05', trial_qty:0, trial_time_per:0, change_times:0, change_time_per:0, maintenance_time:0, remark:'' })
const formRef = ref(null)

function openCreate() { resetForm(); dialogVisible.value = true }

function openEdit(row) {
  editing.value = row
  Object.assign(form, {
    line_no: row.line_no, plan_month: row.plan_month,
    trial_qty: row.trial_qty, trial_time_per: row.trial_time_per,
    change_times: row.change_times, change_time_per: row.change_time_per,
    maintenance_time: row.maintenance_time, remark: row.remark,
  })
  dialogVisible.value = true
}

function resetForm() { editing.value = null; Object.assign(form, { line_no:'', plan_month:'2026-05', trial_qty:0, trial_time_per:0, change_times:0, change_time_per:0, maintenance_time:0, remark:'' }) }

async function handleSubmit() {
  if (editing.value) {
    await api.put(`/trial-changes/${editing.value.id}`, form)
  } else {
    await api.post('/trial-changes/', form)
  }
  ElMessage.success(editing.value ? '更新成功' : '创建成功')
  dialogVisible.value = false; await fetchData()
}

async function handleDelete(id) {
  await ElMessageBox.confirm('确定删除？', '确认', { type:'warning' })
  await api.delete(`/trial-changes/${id}`); ElMessage.success('已删除'); await fetchData()
}

function onSelectionChange(sel) { selectedIds.value = sel.map(s => s.id) }

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedIds.value.length}条？`, '确认', { type:'warning' })
  await api.post('/trial-changes/batch-delete', selectedIds.value)
  ElMessage.success('已删除')
  selectedIds.value = []
  await fetchData()
}

const fileInput = ref(null)
function handleImport() { fileInput.value.click() }

async function onFileChange(e) {
  const file = e.target.files[0]
  if (!file) return
  const fd = new FormData()
  fd.append('file', file)
  try {
    const { data } = await api.post('/trial-changes/upload', fd)
    ElMessage.success(data.message)
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '导入失败')
  }
  await fetchData()
  fileInput.value.value = ''
}

function downloadTemplate() {
  const headers = ['月份','线体','试产次数','单次试产时间','换线次数','单次换线时间','保养时间','备注']
  const sample = ['2026-05','LINE01',2,0.5,3,1.0,2.0,'']
  const ws = XLSX.utils.aoa_to_sheet([headers, sample])
  ws['!cols'] = headers.map(() => ({ wch: 14 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '线体信息模板')
  XLSX.writeFile(wb, '线体信息导入模板.xlsx')
}
</script>
