<template>
  <div>
    <el-card style="margin-bottom:8px">
      <el-form :inline="true" class="compact-form">
        <el-form-item label="版本">
          <el-select v-model="selectedVersion" @change="fetchData" style="width:150px" size="default">
            <el-option v-for="v in versions" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目组">
          <el-select v-model="fProjectTeam" clearable filterable @change="fetchData" style="width:100px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.project_teams" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户">
          <el-select v-model="fCustomer" clearable filterable @change="fetchData" style="width:100px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.customers" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目">
          <el-select v-model="fProject" clearable filterable @change="fetchData" style="width:100px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.projects" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="型号">
          <el-select v-model="fModel" clearable filterable @change="fetchData" style="width:100px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.models" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户PN">
          <el-select v-model="fCustomerPn" clearable filterable @change="fetchData" style="width:120px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.customer_pns" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="料号">
          <el-select v-model="fMaterialNo" clearable filterable @change="fetchData" style="width:140px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.material_nos" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="工段">
          <el-select v-model="fWorkStage" clearable @change="fetchData" style="width:90px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.work_stages" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="线体">
          <el-select v-model="fLineNo" clearable filterable @change="fetchData" style="width:110px" size="default" placeholder="全部">
            <el-option v-for="v in filterOpts.line_nos" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="success" @click="handleExport" :disabled="!list.length">导出</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-table :data="list" border stripe v-loading="loading" :span-method="spanMethod"
      max-height="calc(100vh - 240px)">
      <el-table-column prop="project_team" label="项目组" width="100" fixed="left" align="center" />
      <el-table-column prop="customer" label="客户" width="100" fixed="left" align="center" />
      <el-table-column prop="project" label="项目" width="100" fixed="left" align="center" />
      <el-table-column prop="model" label="型号" width="100" fixed="left" align="center" />
      <el-table-column prop="customer_pn" label="客户PN" width="130" fixed="left" align="center" />
      <el-table-column prop="material_no" label="料号" width="140" align="center" />
      <el-table-column prop="work_stage" label="工段" width="100" align="center" />
      <el-table-column label="适用线体(人力 | UPH)" min-width="320" align="center">
        <template #default="{row}">
          <div v-for="(part, i) in (row.lines || '').split(', ')" :key="i">{{ part }}</div>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import * as XLSX from 'xlsx'
import api from '../api'

const list = ref([])
const loading = ref(false)
const versions = ref([])
const selectedVersion = ref('')
const filterOpts = reactive({
  project_teams: [], customers: [], projects: [], models: [], customer_pns: [],
  material_nos: [], work_stages: [], line_nos: [],
})

const fProjectTeam = ref('')
const fCustomer = ref('')
const fProject = ref('')
const fModel = ref('')
const fCustomerPn = ref('')
const fMaterialNo = ref('')
const fWorkStage = ref('')
const fLineNo = ref('')

onMounted(async () => {
  await loadFilters()
  if (versions.value.length) {
    selectedVersion.value = versions.value[0]
    await fetchData()
  }
})

async function loadFilters() {
  try {
    const { data } = await api.get('/demands/filters')
    versions.value = data.versions || []
    Object.keys(filterOpts).forEach(k => {
      if (data[k]) filterOpts[k] = data[k]
    })
  } catch { /* ignore */ }
}

async function fetchData() {
  if (!selectedVersion.value) return
  loading.value = true
  try {
    const params = { version: selectedVersion.value }
    if (fProjectTeam.value) params.project_team = fProjectTeam.value
    if (fCustomer.value) params.customer = fCustomer.value
    if (fProject.value) params.project = fProject.value
    if (fModel.value) params.model = fModel.value
    if (fCustomerPn.value) params.customer_pn = fCustomerPn.value
    if (fMaterialNo.value) params.material_no = fMaterialNo.value
    if (fWorkStage.value) params.work_stage = fWorkStage.value
    if (fLineNo.value) params.line_no = fLineNo.value
    const { data } = await api.get('/demands/summary', { params })
    list.value = data.items
  } finally { loading.value = false }
}

// 合并相同内容的单元格：项目组、客户、项目、型号、客户PN
const mergeCols = [0, 1, 2, 3, 4]

function spanMethod({ row, rowIndex, columnIndex }) {
  if (!mergeCols.includes(columnIndex)) return { rowspan: 1, colspan: 1 }

  // 向上检查：如果上一行和自己相同，隐藏当前格
  if (rowIndex > 0 && isSameGroup(list.value[rowIndex - 1], row)) {
    return { rowspan: 0, colspan: 0 }
  }

  // 向下数相同行数
  let count = 1
  for (let i = rowIndex + 1; i < list.value.length; i++) {
    if (isSameGroup(list.value[i], row)) count++
    else break
  }
  return { rowspan: count, colspan: 1 }
}

const groupKeys = ['project_team', 'customer', 'project', 'model', 'customer_pn']

function isSameGroup(a, b) {
  return groupKeys.every(k => (a[k] || '') === (b[k] || ''))
}

function handleExport() {
  const headers = ['项目组','客户','项目','型号','客户PN','料号','工段','适用线体(人力|UPH)']
  const data = list.value.map(r => [
    r.project_team, r.customer, r.project, r.model, r.customer_pn,
    r.material_no, r.work_stage, r.lines,
  ])
  const ws = XLSX.utils.aoa_to_sheet([headers, ...data])
  ws['!cols'] = headers.map(h => ({ wch: h.length > 10 ? 16 : 12 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '基础数据汇总')
  XLSX.writeFile(wb, `基础数据汇总_${selectedVersion.value}.xlsx`)
}
</script>

<style scoped>
.compact-form .el-form-item {
  margin-right: 6px;
  margin-bottom: 0;
}
</style>
