<template>
  <div>
    <el-card style="margin-bottom:12px">
      <el-form :inline="true">
        <el-form-item label="年份">
          <el-select v-model="filter.year" clearable @change="fetchData" style="width:100px">
            <el-option v-for="y in years" :key="y" :label="String(y)" :value="y" />
          </el-select>
        </el-form-item>
        <el-form-item label="月份">
          <el-select v-model="filter.month" clearable @change="fetchData" style="width:100px">
            <el-option v-for="m in 12" :key="m" :label="m+'月'" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="success" @click="openCreate">新增排产天数</el-button>
          <el-button @click="handleImport">批量导入</el-button>
          <el-button @click="downloadTemplate">下载模板</el-button>
          <el-button @click="showArchives = !showArchives">{{showArchives?'显示生效中':'查看归档版本'}}</el-button>
          <el-button v-if="selectedIds.length" type="danger" @click="handleBatchDelete">批量删除({{selectedIds.length}})</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-table :data="list" border stripe v-loading="loading" @selection-change="onSelectionChange">
      <el-table-column type="selection" width="45" align="center" />
      <el-table-column label="版本状态" width="100" align="center">
        <template #default="{row}">
          <el-tag :type="row.version_status===1?'danger':''" effect="dark">{{row.version_status===1?'生效中':'已归档'}}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="version" label="版本号" width="140" align="center" />
      <el-table-column prop="year" label="年份" width="80" align="center" />
      <el-table-column prop="month" label="月份" width="80" align="center" />
      <el-table-column prop="available_days" label="可用天数" width="100" align="center" />
      <el-table-column prop="work_hours" label="日工作小时" width="110" align="center" />
      <el-table-column prop="efficiency_discount" label="效率折扣" width="90" align="center" />
      <el-table-column prop="creator" label="创建人" width="100" align="center" />
      <el-table-column prop="created_at" label="创建时间" width="160" align="center" />
      <el-table-column label="操作" width="140" fixed="right" align="center">
        <template #default="{row}">
          <template v-if="row.version_status===1 && !showArchives">
            <el-button size="small" text type="primary" @click="newVersion(row)">修改</el-button>
            <el-button size="small" text type="danger" @click="handleDelete(row.id)">删除</el-button>
          </template>
          <template v-if="row.version_status===0 && showArchives">
            <el-button size="small" text type="warning" @click="restoreVersion(row)">回溯</el-button>
          </template>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" v-model:page-size="pageSize" :total="total"
      :page-sizes="[50,100,200,500,1000]"
      layout="total,sizes,prev,pager,next" @current-change="fetchData" @size-change="fetchData"
      style="margin-top:16px;justify-content:flex-end" />

    <el-dialog title="新增/修改排产天数" v-model="dialogVisible" width="500px" @close="resetForm">
      <el-form :model="form" ref="formRef" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="年份"><el-select v-model="form.year" style="width:100%"><el-option v-for="y in years" :key="y" :label="String(y)" :value="y" /></el-select></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="月份"><el-select v-model="form.month" style="width:100%"><el-option v-for="m in 12" :key="m" :label="m+'月'" :value="m" /></el-select></el-form-item></el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="可用天数"><el-input-number v-model="form.available_days" :min="1" :max="31" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="日工作小时"><el-input-number v-model="form.work_hours" :min="1" :max="24" :precision="1" /></el-form-item></el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="效率折扣"><el-input-number v-model="form.efficiency_discount" :min="0" :max="2" :precision="2" :step="0.05" /></el-form-item></el-col>
        </el-row>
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
const loading = ref(false); const showArchives = ref(false)
const filter = reactive({ year: '', month: '' })
const selectedIds = ref([])
const years = [2025, 2026, 2027, 2028]

onMounted(() => { fetchData() })

async function fetchData() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (filter.year) params.year = filter.year
    if (filter.month) params.month = filter.month
    const endpoint = showArchives.value ? '/production-days/archives' : '/production-days/'
    const { data } = await api.get(endpoint, { params })
    list.value = data.items; total.value = data.total
  } finally { loading.value = false }
}

const dialogVisible = ref(false); const originalRow = ref(null)
const form = reactive({ year: 2026, month: 5, available_days: 22, work_hours: 8, efficiency_discount: 1.0, remark: '' })
const formRef = ref(null)

function openCreate() { resetForm(); dialogVisible.value = true }
function newVersion(row) { originalRow.value = row; Object.assign(form, { year: row.year, month: row.month, available_days: row.available_days, work_hours: row.work_hours, efficiency_discount: row.efficiency_discount ?? 1.0, remark: row.remark }); dialogVisible.value = true }
function resetForm() { originalRow.value = null; Object.assign(form, { year: 2026, month: 5, available_days: 22, work_hours: 8, efficiency_discount: 1.0, remark: '' }) }

async function handleSubmit() {
  const payload = { ...form }
  if (originalRow.value) {
    await api.post(`/production-days/${originalRow.value.id}/new-version`, payload)
  } else {
    await api.post('/production-days/', payload)
  }
  ElMessage.success('操作成功'); dialogVisible.value = false; await fetchData()
}

async function restoreVersion(row) {
  await ElMessageBox.confirm(`确定将版本 ${row.version} 恢复为最新生效？`, '确认', { type:'warning' })
  await api.post(`/production-days/${row.id}/restore`)
  ElMessage.success('已恢复'); await fetchData()
}

async function handleDelete(id) {
  await ElMessageBox.confirm('确定删除？', '确认', { type:'warning' })
  await api.delete(`/production-days/${id}`); ElMessage.success('已删除'); await fetchData()
}

function onSelectionChange(sel) { selectedIds.value = sel.map(s => s.id) }

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedIds.value.length}条？`, '确认', { type:'warning' })
  await api.post('/production-days/batch-delete', selectedIds.value)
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
    const { data } = await api.post('/production-days/upload', fd)
    ElMessage.success(data.message)
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '导入失败')
  }
  await fetchData()
  fileInput.value.value = ''
}

function downloadTemplate() {
  const headers = ['年份', '月份', '可用天数', '日工作小时', '效率折扣', '备注']
  const sample = [2026, 5, 22, 8, 1, '']
  const ws = XLSX.utils.aoa_to_sheet([headers, sample])
  ws['!cols'] = headers.map(() => ({ wch: 14 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '排产天数模板')
  XLSX.writeFile(wb, '排产天数导入模板.xlsx')
}
</script>
