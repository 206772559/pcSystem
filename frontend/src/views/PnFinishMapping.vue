<template>
  <div>
    <el-card style="margin-bottom:12px">
      <el-form :inline="true">
        <el-form-item label="客户PN">
          <el-select v-model="filters.customer_pn" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:160px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.customer_pns" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="成品料号">
          <el-select v-model="filters.finish_material" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:160px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.finish_materials" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户">
          <el-select v-model="filters.customer" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:140px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.customers" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="型号">
          <el-select v-model="filters.model" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:140px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.models" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目">
          <el-select v-model="filters.project" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:140px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.projects" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
      </el-form>
    </el-card>

    <el-form :inline="true">
      <el-form-item>
        <el-button type="success" @click="openDialog()">新增映射</el-button>
        <el-button @click="handleImport">导入Excel</el-button>
        <el-button @click="downloadTemplate">下载模板</el-button>
        <el-button v-if="selectedIds.length" type="danger" @click="handleBatchDelete">批量删除({{selectedIds.length}})</el-button>
      </el-form-item>
    </el-form>

    <el-table :data="list" border stripe v-loading="loading" @selection-change="onSelectionChange" max-height="calc(100vh - 310px)">
      <el-table-column type="selection" width="45" align="center" />
      <el-table-column prop="customer_pn" label="客户PN" width="150" align="center" />
      <el-table-column prop="finish_material" label="内部成品料号" width="150" align="center" />
      <el-table-column prop="customer" label="客户" width="120" align="center" />
      <el-table-column prop="project" label="项目" width="120" align="center" />
      <el-table-column prop="model" label="型号" width="120" align="center" />
      <el-table-column label="状态" width="80" align="center">
        <template #default="{row}"><el-tag :type="row.status===1?'success':'info'">{{row.status===1?'生效':'失效'}}</el-tag></template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="160" align="center" />
      <el-table-column label="操作" width="150" align="center">
        <template #default="{row}">
          <el-button size="small" text type="primary" @click="openDialog(row)">编辑</el-button>
          <el-button size="small" text type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" v-model:page-size="pageSize" :total="total"
      :page-sizes="[50,100,200,500,1000]"
      layout="total,sizes,prev,pager,next" @current-change="fetchData" @size-change="fetchData"
      style="margin-top:16px;justify-content:flex-end" />

    <el-dialog :title="editing?'编辑映射':'新增映射'" v-model="dialogVisible" width="500px" @close="resetForm">
      <el-form :model="form" ref="formRef" label-width="120px">
        <el-form-item label="客户PN" prop="customer_pn"><el-input v-model="form.customer_pn" /></el-form-item>
        <el-form-item label="成品料号"><el-input v-model="form.finish_material" @change="onFinishMaterialChange" /></el-form-item>
        <el-form-item label="客户"><el-input v-model="form.customer" disabled /></el-form-item>
        <el-form-item label="项目"><el-input v-model="form.project" disabled /></el-form-item>
        <el-form-item label="型号"><el-input v-model="form.model" disabled /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible=false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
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

const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)
const selectedIds = ref([])

const filters = reactive({ customer_pn: [], finish_material: [], customer: [], model: [], project: [] })
const filterOpts = reactive({ customer_pns: [], finish_materials: [], customers: [], models: [], projects: [] })

function buildFilterParams() {
  const p = {}
  for (const [k, v] of Object.entries(filters)) {
    if (v.length) p[k] = v.join(',')
  }
  return p
}

onMounted(async () => {
  await loadFilterOpts()
  await fetchData()
})

async function loadFilterOpts() {
  try {
    const { data } = await api.get('/pn-mappings/filters')
    Object.assign(filterOpts, data)
  } catch { /* ignore */ }
}

function onFilterChange() { page.value = 1; fetchData() }

async function fetchData() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value, ...buildFilterParams() }
    const { data } = await api.get('/pn-mappings/', { params })
    list.value = data.items; total.value = data.total
  } finally { loading.value = false }
}

const dialogVisible = ref(false)
const editing = ref(null)
const form = reactive({ customer_pn: '', finish_material: '', customer: '', project: '', model: '' })
const formRef = ref(null)
const submitting = ref(false)

function openDialog(row) {
  resetForm()
  if (row) { editing.value = row; Object.assign(form, row) }
  dialogVisible.value = true
}
function resetForm() { editing.value = null; Object.assign(form, { customer_pn: '', finish_material: '', customer: '', project: '', model: '' }) }

async function onFinishMaterialChange() {
  const no = form.finish_material.trim()
  if (!no) { form.customer = ''; form.project = ''; form.model = ''; return }
  try {
    const { data } = await api.get(`/materials/by-no/${encodeURIComponent(no)}`)
    form.customer = data.customer || ''
    form.project = data.project || ''
    form.model = data.model || ''
  } catch {
    form.customer = ''; form.project = ''; form.model = ''
  }
}

async function handleSubmit() {
  submitting.value = true
  try {
    if (editing.value) { await api.put(`/pn-mappings/${editing.value.id}`, form) }
    else { await api.post('/pn-mappings/', form) }
    ElMessage.success('操作成功')
    dialogVisible.value = false
    await fetchData()
  } finally { submitting.value = false }
}

async function handleDelete(id) {
  await ElMessageBox.confirm('确定删除？', '确认', { type:'warning' })
  await api.delete(`/pn-mappings/${id}`)
  ElMessage.success('已删除')
  await loadFilterOpts()
  await fetchData()
}

function onSelectionChange(sel) { selectedIds.value = sel.map(s => s.id) }

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedIds.value.length}条映射？`, '确认', { type:'warning' })
  await api.post('/pn-mappings/batch-delete', selectedIds.value)
  ElMessage.success('已删除')
  selectedIds.value = []
  await loadFilterOpts()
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
    const { data } = await api.post('/pn-mappings/upload', fd)
    if (data.errors?.length) {
      ElMessage.warning(data.message + '；' + data.errors.slice(0, 3).join('；'))
    } else {
      ElMessage.success(data.message)
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '导入失败')
  }
  await loadFilterOpts()
  await fetchData()
  fileInput.value.value = ''
}

function downloadTemplate() {
  const headers = ['客户PN', '成品料号']
  const sample = ['PN-001', 'FIN-001']
  const ws = XLSX.utils.aoa_to_sheet([headers, sample])
  ws['!cols'] = headers.map(() => ({ wch: 20 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'PN映射模板')
  XLSX.writeFile(wb, 'PN成品对应导入模板.xlsx')
}
</script>
