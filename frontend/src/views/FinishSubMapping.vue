<template>
  <div>
    <el-card style="margin-bottom:12px">
      <el-form :inline="true">
        <el-form-item label="成品料号">
          <el-select v-model="filters.finish_material" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:180px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.finish_materials" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="子料料号">
          <el-select v-model="filters.sub_material" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:180px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.sub_materials" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
      </el-form>
    </el-card>

    <el-form :inline="true">
      <el-form-item>
        <el-button type="success" @click="openDialog()">新增子料</el-button>
        <el-button @click="handleImport">导入Excel</el-button>
        <el-button @click="downloadTemplate">下载模板</el-button>
        <el-button v-if="selectedIds.length" type="danger" @click="handleBatchDelete">批量删除({{selectedIds.length}})</el-button>
      </el-form-item>
    </el-form>

    <el-table :data="list" border stripe v-loading="loading" @selection-change="onSelectionChange" max-height="calc(100vh - 310px)">
      <el-table-column type="selection" width="45" align="center" />
      <el-table-column prop="finish_material" label="成品料号" width="150" align="center" />
      <el-table-column prop="sub_material" label="子料料号" width="150" align="center" />
      <el-table-column prop="sub_work_stage" label="子料工段" width="100" align="center" />
      <el-table-column prop="usage_qty" label="用量" width="80" align="center" />
      <el-table-column prop="unit" label="单位" width="80" align="center" />
      <el-table-column label="状态" width="80" align="center">
        <template #default="{row}"><el-tag :type="row.status===1?'success':'info'">{{row.status===1?'可用':'不可用'}}</el-tag></template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="160" align="center" />
      <el-table-column label="操作" width="130" align="center">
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

    <el-dialog :title="editing?'编辑BOM':'新增BOM'" v-model="dialogVisible" width="500px" @close="resetForm">
      <el-form :model="form" ref="formRef" label-width="120px">
        <el-form-item label="成品料号"><el-input v-model="form.finish_material" /></el-form-item>
        <el-form-item label="子料料号"><el-input v-model="form.sub_material" /></el-form-item>
        <el-row>
          <el-col :span="12"><el-form-item label="用量"><el-input-number v-model="form.usage_qty" :min="1" /></el-form-item></el-col>
          <el-col :span="12">
            <el-form-item label="单位">
              <el-select v-model="form.unit"><el-option v-for="u in ['个','件','套']" :key="u" :label="u" :value="u" /></el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status"><el-radio :value="1">可用</el-radio><el-radio :value="0">不可用</el-radio></el-radio-group>
        </el-form-item>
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

const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)
const selectedIds = ref([])

const filters = reactive({ finish_material: [], sub_material: [] })
const filterOpts = reactive({ finish_materials: [], sub_materials: [] })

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
    const { data } = await api.get('/bom/filters')
    Object.assign(filterOpts, data)
  } catch { /* ignore */ }
}

function onFilterChange() { page.value = 1; fetchData() }

async function fetchData() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value, ...buildFilterParams() }
    const { data } = await api.get('/bom/', { params })
    list.value = data.items; total.value = data.total
  } finally { loading.value = false }
}

const dialogVisible = ref(false); const editing = ref(null)
const form = reactive({ finish_material:'', sub_material:'', usage_qty:1, unit:'个', status:1 })
const formRef = ref(null)

function openDialog(row) { resetForm(); if (row) { editing.value = row; Object.assign(form, row) } dialogVisible.value = true }
function resetForm() { editing.value = null; Object.assign(form, { finish_material:'', sub_material:'', usage_qty:1, unit:'个', status:1 }) }

async function handleSubmit() {
  if (editing.value) { await api.put(`/bom/${editing.value.id}`, form) }
  else { await api.post('/bom/', form) }
  ElMessage.success('操作成功'); dialogVisible.value = false; await fetchData()
}

async function handleDelete(id) {
  await ElMessageBox.confirm('确定删除？', '确认', { type:'warning' })
  await api.delete(`/bom/${id}`); ElMessage.success('已删除')
  await loadFilterOpts()
  await fetchData()
}

function onSelectionChange(sel) { selectedIds.value = sel.map(s => s.id) }

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedIds.value.length}条BOM？`, '确认', { type:'warning' })
  await api.post('/bom/batch-delete', selectedIds.value)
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
    const { data } = await api.post('/bom/upload', fd)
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
  const headers = ['成品料号', '子料料号', '用量', '单位']
  const sample = ['FIN-001', 'SUB-001', 5, '个']
  const ws = XLSX.utils.aoa_to_sheet([headers, sample])
  ws['!cols'] = headers.map(() => ({ wch: 18 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'BOM模板')
  XLSX.writeFile(wb, '成品子料BOM导入模板.xlsx')
}
</script>
