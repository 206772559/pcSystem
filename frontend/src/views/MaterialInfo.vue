<template>
  <div>
    <el-card style="margin-bottom:12px">
      <el-form :inline="true">
        <el-form-item label="客户">
          <el-select v-model="filters.customer" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:160px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.customers" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目">
          <el-select v-model="filters.project" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:160px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.projects" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="型号">
          <el-select v-model="filters.model" multiple collapse-tags filterable clearable
            placeholder="全部" style="width:160px" @change="onFilterChange">
            <el-option v-for="v in filterOpts.models" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="料号/名称" clearable @change="onFilterChange" style="width:160px" />
        </el-form-item>
      </el-form>
    </el-card>

    <el-form :inline="true">
      <el-form-item>
        <el-button type="success" @click="openDialog()">新增料号</el-button>
        <el-button @click="handleImport">导入Excel</el-button>
        <el-button @click="downloadTemplate">下载模板</el-button>
        <el-button @click="handleExport">导出Excel</el-button>
        <el-button v-if="selectedIds.length" type="danger" @click="handleBatchDelete">批量删除({{selectedIds.length}})</el-button>
      </el-form-item>
    </el-form>

    <el-table :data="flatList" border stripe v-loading="loading" @selection-change="onFlatSelectionChange" max-height="calc(100vh - 355px)" :span-method="spanMethod">
      <el-table-column type="selection" width="45" align="center" />
      <el-table-column prop="material_no" label="料号" width="130" align="center" />
      <el-table-column prop="work_stage" label="工段" width="80" align="center" />
      <el-table-column label="线体" width="120" align="center">
        <template #default="{row}">{{ row.line_name || '-' }}</template>
      </el-table-column>
      <el-table-column label="人力" width="70" align="center">
        <template #default="{row}">{{ row.labor_per_line ?? '-' }}</template>
      </el-table-column>
      <el-table-column label="UPH" width="90" align="center">
        <template #default="{row}">{{ row.uph ?? '-' }}</template>
      </el-table-column>
      <el-table-column label="标准工时" width="90" align="center">
        <template #default="{row}">{{ row.standard_hours ?? '-' }}</template>
      </el-table-column>
      <el-table-column label="瓶颈工时" width="100" align="center">
        <template #default="{row}">{{ row.bottleneck_hours ?? '-' }}</template>
      </el-table-column>
      <el-table-column label="平衡率(%)" width="100" align="center">
        <template #default="{row}">{{ row.balance_rate ?? '-' }}</template>
      </el-table-column>
      <el-table-column prop="customer" label="客户" width="100" align="center" />
      <el-table-column prop="project" label="项目" width="100" align="center" />
      <el-table-column prop="model" label="型号" width="100" align="center" />
      <el-table-column prop="remark" label="备注" min-width="150" align="center" />
      <el-table-column prop="created_at" label="创建时间" width="160" align="center" />
      <el-table-column label="操作" width="150" fixed="right" align="center">
        <template #default="{row}">
          <el-button size="small" text type="primary" @click="openDialog(row._material)">编辑</el-button>
          <el-button size="small" text type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination v-model:current-page="page" v-model:page-size="pageSize" :total="total"
      :page-sizes="[50,100,200,500,1000]"
      layout="total,sizes,prev,pager,next" @current-change="fetchData" @size-change="fetchData"
      style="margin-top:16px;justify-content:flex-end" />

    <el-dialog :title="editing ? '编辑料号' : '新增料号'" v-model="dialogVisible" width="780px" @close="resetForm">
      <el-form :model="form" :rules="fRules" ref="formRef" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="料号" prop="material_no"><el-input v-model="form.material_no" :disabled="!!editing" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="料号名称" prop="material_name"><el-input v-model="form.material_name" /></el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="工段" prop="work_stage">
          <el-select v-model="form.work_stage" style="width:200px">
            <el-option v-for="s in ['SMT','组装','测试','包装']" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="适用线体">
          <div v-for="(lb, idx) in form.line_bodies" :key="idx" style="display:flex;gap:6px;margin-bottom:8px;align-items:center;flex-wrap:wrap">
            <el-select v-model="lb.line_body_id" placeholder="选线体" style="width:140px">
              <el-option v-for="l in lineOptions" :key="l.id" :label="l.line_name" :value="l.id" />
            </el-select>
            <el-input-number v-model="lb.labor_per_line" :min="1" placeholder="人力" style="width:80px" controls-position="right" />
            <el-input-number v-model="lb.uph" :min="0" :precision="1" placeholder="UPH" style="width:100px" controls-position="right" />
            <el-input-number v-model="lb.bottleneck_hours" :min="0" :precision="4" placeholder="瓶颈工时" style="width:110px" controls-position="right" />
            <el-input-number v-model="lb.balance_rate" :min="0" :max="100" :precision="2" placeholder="平衡率" style="width:110px" controls-position="right" />
            <el-button type="danger" :icon="Delete" circle size="small" @click="form.line_bodies.splice(idx,1)" />
          </div>
          <el-button size="small" @click="form.line_bodies.push({line_body_id:'',labor_per_line:1,uph:0,bottleneck_hours:null,balance_rate:null})">+ 添加线体</el-button>
        </el-form-item>
        <el-row :gutter="20">
          <el-col :span="8"><el-form-item label="客户"><el-input v-model="form.customer" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="项目"><el-input v-model="form.project" /></el-form-item></el-col>
          <el-col :span="8"><el-form-item label="型号"><el-input v-model="form.model" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="备注"><el-input v-model="form.remark" type="textarea" :rows="2" /></el-form-item>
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
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete } from '@element-plus/icons-vue'
import * as XLSX from 'xlsx'
import api from '../api'

const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)
const lineOptions = ref([])
const selectedIds = ref([])

const filters = reactive({ customer: [], project: [], model: [], keyword: '' })
const filterOpts = reactive({ customers: [], projects: [], models: [] })

function buildFilterParams() {
  const p = {}
  for (const [k, v] of Object.entries(filters)) {
    if (k === 'keyword') { if (v) p[k] = v }
    else if (v.length) p[k] = v.join(',')
  }
  return p
}

onMounted(async () => { await fetchLines(); await loadFilterOpts(); await fetchData() })

async function fetchLines() { const { data } = await api.get('/lines/'); lineOptions.value = data }

const lineNameMap = computed(() => {
  const map = {}
  for (const l of lineOptions.value) {
    map[l.id] = l.line_name
  }
  return map
})

const flatList = computed(() => {
  const rows = []
  for (const m of list.value) {
    if (m.line_bodies && m.line_bodies.length) {
      for (const lb of m.line_bodies) {
        rows.push({
          ...m,
          line_name: lineNameMap.value[lb.line_body_id] || '',
          labor_per_line: lb.labor_per_line,
          uph: lb.uph,
          standard_hours: lb.standard_hours,
          bottleneck_hours: lb.bottleneck_hours,
          balance_rate: lb.balance_rate,
          _material: m,
          _lbCount: m.line_bodies.length,
        })
      }
    } else {
      rows.push({
        ...m,
        line_name: '',
        labor_per_line: null,
        uph: null,
        standard_hours: null,
        bottleneck_hours: null,
        balance_rate: null,
        _material: m,
        _lbCount: 1,
      })
    }
  }
  return rows
})

const mergeCols = [1, 2, 10, 11, 12, 13, 14, 15] // 料号, 工段, 客户, 项目, 型号, 备注, 创建时间, 操作
function spanMethod({ rowIndex, columnIndex }) {
  if (!mergeCols.includes(columnIndex)) return { rowspan: 1, colspan: 1 }
  const rows = flatList.value
  if (rowIndex > 0 && rows[rowIndex - 1].id === rows[rowIndex].id) return { rowspan: 0, colspan: 0 }
  let count = 1
  for (let i = rowIndex + 1; i < rows.length; i++) {
    if (rows[i].id === rows[rowIndex].id) count++
    else break
  }
  return { rowspan: count, colspan: 1 }
}

async function loadFilterOpts() {
  try { const { data } = await api.get('/materials/filters'); Object.assign(filterOpts, data) } catch { /* ignore */ }
}

function onFilterChange() { page.value = 1; fetchData() }

async function fetchData() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value, ...buildFilterParams() }
    const { data } = await api.get('/materials/', { params })
    list.value = data.items; total.value = data.total
  } finally { loading.value = false }
}

// Dialog
const dialogVisible = ref(false)
const editing = ref(null)
const form = reactive({ material_no: '', material_name: '', work_stage: 'SMT', customer: '', project: '', model: '', remark: '', line_bodies: [] })
const fRules = { material_no: [{ required: true, message:'必填' }], material_name: [{ required: true, message:'必填' }], work_stage: [{ required: true }] }
const formRef = ref(null)
const submitting = ref(false)

function openDialog(row) {
  resetForm()
  if (row) {
    editing.value = row
    Object.assign(form, {
      material_no: row.material_no, material_name: row.material_name,
      work_stage: row.work_stage,
      customer: row.customer, project: row.project, model: row.model, remark: row.remark,
      line_bodies: JSON.parse(JSON.stringify(row.line_bodies || [])),
    })
  }
  dialogVisible.value = true
}

function resetForm() {
  editing.value = null
  Object.assign(form, { material_no: '', material_name: '', work_stage: 'SMT', customer: '', project: '', model: '', remark: '', line_bodies: [] })
}

async function handleSubmit() {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    if (editing.value) { await api.put(`/materials/${editing.value.id}`, form) }
    else { await api.post('/materials/', form) }
    ElMessage.success(editing.value ? '更新成功' : '创建成功')
    dialogVisible.value = false
    await fetchData()
  } finally { submitting.value = false }
}

async function handleDelete(id) {
  await ElMessageBox.confirm('确定删除该料号？', '确认', { type: 'warning' })
  await api.delete(`/materials/${id}`)
  ElMessage.success('删除成功')
  await loadFilterOpts()
  await fetchData()
}

function onFlatSelectionChange(sel) {
  selectedIds.value = [...new Set(sel.map(s => s.id))]
}

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedIds.value.length}条料号？`, '确认', { type:'warning' })
  await api.post('/materials/batch-delete', selectedIds.value)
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
    const { data } = await api.post('/materials/upload', fd)
    if (data.errors?.length) {
      ElMessage.warning(data.message + '；' + data.errors.slice(0, 3).join('；') + (data.errors.length > 3 ? '...' : ''))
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

function handleExport() {
  const headers = ['料号','料号名称','工段','线体','人力','UPH','标准工时','瓶颈工时','平衡率','客户','项目','型号','备注']
  const rows = []
  for (const r of flatList.value) {
    rows.push([r.material_no, r.material_name, r.work_stage, r.line_name, r.labor_per_line,
      r.uph, r.standard_hours, r.bottleneck_hours, r.balance_rate,
      r.customer, r.project, r.model, r.remark])
  }
  const ws = XLSX.utils.aoa_to_sheet([headers, ...rows])
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '料号信息')
  XLSX.writeFile(wb, '料号信息.xlsx')
}

function downloadTemplate() {
  const headers = ['料号', '工段', 'UPH', '线体', '人力', '瓶颈工时', '平衡率', '客户', '项目', '型号', '备注']
  const sample = ['MAT-001', 'SMT', 100, 'LINE01', 5, 0.008, 95.5, 'Apple', 'iPhone17', 'Pro', '示例备注']
  const ws = XLSX.utils.aoa_to_sheet([headers, sample])
  ws['!cols'] = headers.map(h => ({ wch: h.length > 6 ? 16 : 12 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '料号信息模板')
  XLSX.writeFile(wb, '料号信息导入模板.xlsx')
}
</script>
