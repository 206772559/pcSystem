<template>
  <div>
    <el-card style="margin-bottom:8px">
      <el-form :inline="true" class="compact-form">
        <el-form-item label="需求版本">
          <el-select v-model="filter.version" clearable filterable @change="fetchData" style="width:140px" size="default">
            <el-option v-for="v in versionOpts" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目组">
          <el-select v-model="filter.project_team" clearable filterable @change="fetchData" style="width:110px" size="default">
            <el-option v-for="v in projectTeamOpts" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户">
          <el-select v-model="filter.customer" clearable filterable @change="fetchData" style="width:110px" size="default">
            <el-option v-for="v in customerOpts" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目">
          <el-select v-model="filter.project" clearable filterable @change="fetchData" style="width:110px" size="default">
            <el-option v-for="v in projectOpts" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="型号">
          <el-select v-model="filter.model" clearable filterable @change="fetchData" style="width:130px" size="default">
            <el-option v-for="v in modelOpts" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item label="线体">
          <el-select v-model="filter.line_no" clearable filterable @change="fetchData" style="width:110px" size="default">
            <el-option v-for="l in lines" :key="l.line_no" :label="l.line_no" :value="l.line_no" />
          </el-select>
        </el-form-item>
      </el-form>
    </el-card>

    <el-table :data="items" border stripe v-loading="loading" :span-method="spanMethod"
      max-height="calc(100vh - 200px)">
      <el-table-column prop="line" label="线体" width="100" fixed="left" align="center" />
      <el-table-column prop="project" label="项目" width="80" fixed="left" align="center" />
      <el-table-column prop="model" label="型号" width="120" fixed="left" align="center" />
      <el-table-column prop="uph" label="UPH" width="60" align="center" />
      <el-table-column v-for="m in months" :key="m" :label="m" align="center">
        <el-table-column label="已分配" width="72" align="center">
          <template #default="{row}">
            <span v-if="getVal(row, m, 'demand_scheduled_loading')" class="loading-cell"
              @click="handleCellClick(row, m)">{{ fmt(getVal(row, m, 'demand_scheduled_loading')) }}</span>
            <template v-else></template>
          </template>
        </el-table-column>
        <el-table-column label="未分配" width="72" align="center">
          <template #default="{row}">
            <span v-if="getVal(row, m, 'demand_unscheduled_loading')" class="loading-cell"
              @click="handleCellClick(row, m)">{{ fmt(getVal(row, m, 'demand_unscheduled_loading')) }}</span>
            <template v-else></template>
          </template>
        </el-table-column>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="700px" @close="detailItems=[];overheadDetail=null">
      <el-table v-if="detailType==='demand'" :data="detailItems" border stripe max-height="400" size="small">
        <el-table-column prop="customer_pn" label="客户PN" width="130" align="center" />
        <el-table-column prop="project" label="项目" width="80" align="center" />
        <el-table-column prop="model" label="型号" width="100" align="center" />
        <el-table-column prop="material_no" label="料号" width="130" align="center" />
        <el-table-column prop="schedule_date" label="排产日期" width="110" align="center" />
        <el-table-column prop="require_qty" label="需求数量" width="90" align="center" />
        <el-table-column prop="scheduled_qty" label="已排数量" width="90" align="center" />
        <el-table-column prop="unscheduled_qty" label="未排数量" width="90" align="center" />
        <el-table-column prop="need_hours" label="所需工时(h)" width="100" align="center" />
      </el-table>
      <el-descriptions v-if="detailType==='overhead'" :column="2" border>
        <el-descriptions-item label="线体">{{ overheadDetail?.line_no }}</el-descriptions-item>
        <el-descriptions-item label="月份">{{ overheadDetail?.plan_month }}</el-descriptions-item>
        <el-descriptions-item label="保养时长(h)">{{ overheadDetail?.maintenance_time }}</el-descriptions-item>
        <el-descriptions-item label="换线次数">{{ overheadDetail?.change_times }}</el-descriptions-item>
        <el-descriptions-item label="单次换线耗时(h)">{{ overheadDetail?.change_time_per }}</el-descriptions-item>
        <el-descriptions-item label="试产数量">{{ overheadDetail?.trial_qty }}</el-descriptions-item>
        <el-descriptions-item label="单次试产耗时(h)">{{ overheadDetail?.trial_time_per }}</el-descriptions-item>
      </el-descriptions>
      <template v-if="detailType==='overhead'" #footer>
        <el-button @click="dialogVisible=false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import api from '../api'

const items = ref([])
const months = ref([])
const loading = ref(false)
const lines = ref([])
const currentTaskId = ref('')
const filter = reactive({ version: '', project_team: '', customer: '', project: '', model: '', line_no: '' })

// Filter options from data
const versionOpts = ref([])
const projectTeamOpts = ref([])
const customerOpts = ref([])
const projectOpts = ref([])
const modelOpts = ref([])

onMounted(async () => {
  const [tRes, lRes] = await Promise.all([
    api.get('/schedule/tasks'),
    api.get('/lines/'),
  ])
  lines.value = lRes.data || []
  if (tRes.data.length) {
    currentTaskId.value = tRes.data[0].task_id
    await fetchData()
  }
})

async function fetchData() {
  if (!currentTaskId.value) return
  loading.value = true
  try {
    const params = { task_id: currentTaskId.value }
    if (filter.version) params.version = filter.version
    if (filter.project_team) params.project_team = filter.project_team
    if (filter.customer) params.customer = filter.customer
    if (filter.project) params.project = filter.project
    if (filter.model) params.model = filter.model
    if (filter.line_no) params.line_no = filter.line_no
    const { data } = await api.get('/schedule/loading', { params })
    months.value = data.months || []
    items.value = data.items || []
    // Populate filter options from items
    const vs = new Set(); const pts = new Set(); const cs = new Set()
    const ps = new Set(); const ms = new Set()
    items.value.forEach(it => {
      if (it.version) vs.add(it.version)
      if (it.project_team) pts.add(it.project_team)
      if (it.customer) cs.add(it.customer)
      if (it.project) ps.add(it.project)
      if (it.model) ms.add(it.model)
    })
    versionOpts.value = [...vs].sort()
    projectTeamOpts.value = [...pts].sort()
    customerOpts.value = [...cs].sort()
    projectOpts.value = [...ps].sort()
    modelOpts.value = [...ms].sort()
  } finally { loading.value = false }
}

function getVal(row, month, field) {
  const md = row.month_data || {}
  return (md[month] || {})[field] || 0
}

function fmt(v) {
  if (v === 0 || v === '' || v === undefined) return ''
  return (typeof v === 'number' ? v * 100 : v).toFixed(1) + '%'
}

// ---- 二阶跳转 ----
const dialogVisible = ref(false)
const dialogTitle = ref('')
const detailType = ref('')
const detailItems = ref([])
const overheadDetail = ref(null)

async function handleCellClick(row, month) {
  if (row.row_type === 'demand') {
    await showDemandDetail(row, month)
  } else {
    await showOverheadDetail(row, month)
  }
}

async function showDemandDetail(row, month) {
  detailType.value = 'demand'
  dialogTitle.value = `${row.line} - ${row.project} ${row.model} - ${month} 需求明细`
  try {
    const { data } = await api.get('/schedule/loading/demand-detail', {
      params: {
        task_id: currentTaskId.value,
        line_no: row.line,
        project: row.project,
        model: row.model,
        uph: row.uph,
        month,
      }
    })
    detailItems.value = data.items || []
  } catch { detailItems.value = [] }
  overheadDetail.value = null
  dialogVisible.value = true
}

async function showOverheadDetail(row, month) {
  detailType.value = 'overhead'
  dialogTitle.value = `${row.line} - ${month} ${row.project}明细`
  try {
    const { data } = await api.get('/schedule/loading/overhead-detail', {
      params: { line_no: row.line, month }
    })
    overheadDetail.value = data
  } catch { overheadDetail.value = null }
  detailItems.value = []
  dialogVisible.value = true
}

// ---- 合并逻辑 (列索引: 0=线体,1=项目,2=型号,3=UPH,4+=月份) ----
function spanMethod({ row, rowIndex, columnIndex }) {
  const isOverhead = row.row_type !== 'demand'

  // Overhead: merge 项目+型号+UPH (cols 1-3)
  if (isOverhead) {
    if (columnIndex === 1) return { rowspan: 1, colspan: 3 }
    if (columnIndex === 2 || columnIndex === 3) return { rowspan: 0, colspan: 0 }
  }

  // Overhead: merge 已分配+未分配 per month
  if (isOverhead && columnIndex >= 4) {
    const colInMonth = (columnIndex - 4) % 2
    if (colInMonth === 0) return { rowspan: 1, colspan: 2 }
    if (colInMonth === 1) return { rowspan: 0, colspan: 0 }
  }

  if (columnIndex > 3) return { rowspan: 1, colspan: 1 }

  const prevRow = rowIndex > 0 ? items.value[rowIndex - 1] : null

  // col 0 (线体): merge on line
  if (columnIndex === 0) {
    if (prevRow && prevRow.line === row.line) return { rowspan: 0, colspan: 0 }
    let count = 1
    for (let i = rowIndex + 1; i < items.value.length; i++) {
      if (items.value[i].line === row.line) count++
      else break
    }
    return { rowspan: count, colspan: 1 }
  }

  // cols 1-3: merge on (line, project, model, uph)
  if (prevRow && sameGroup(prevRow, row)) return { rowspan: 0, colspan: 0 }
  let count = 1
  for (let i = rowIndex + 1; i < items.value.length; i++) {
    if (sameGroup(items.value[i], row)) count++
    else break
  }
  return { rowspan: count, colspan: 1 }
}

function sameGroup(a, b) {
  return a.line === b.line && a.project === b.project && a.model === b.model &&
    a.uph === b.uph
}
</script>

<style scoped>
.compact-form .el-form-item {
  margin-right: 4px;
  margin-bottom: 0;
}
.loading-cell {
  cursor: pointer;
  color: #409EFF;
  text-decoration: underline;
}
.loading-cell:hover {
  color: #66b1ff;
}
</style>
