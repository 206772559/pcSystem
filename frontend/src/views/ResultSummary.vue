<template>
  <div>
    <el-table :data="items" border stripe v-loading="loading" :span-method="spanMethod"
      max-height="calc(100vh - 215px)">
      <el-table-column prop="project_team" label="项目组" width="75" fixed="left" align="center" />
      <el-table-column prop="customer" label="客户" width="70" fixed="left" align="center" />
      <el-table-column prop="project" label="项目" width="70" fixed="left" align="center" />
      <el-table-column prop="model" label="型号" width="70" fixed="left" align="center" />
      <el-table-column prop="customer_pn" label="客户PN" width="120" fixed="left" align="center" />
      <el-table-column prop="material_no" label="料号" width="130" align="center" />
      <el-table-column prop="line" label="所排线体" width="90" align="center" />
      <el-table-column v-for="m in months" :key="m" :label="m" align="center">
        <el-table-column :label="'需求数量'" width="85" align="center">
          <template #default="{row}">{{ getVal(row, m, 'demand_qty') }}</template>
        </el-table-column>
        <el-table-column :label="'所排数量'" width="85" align="center">
          <template #default="{row}">{{ getVal(row, m, 'scheduled_qty') }}</template>
        </el-table-column>
        <el-table-column :label="'所需时间(h)'" width="80" align="center">
          <template #default="{row}">
            <span v-if="getVal(row, m, 'need_hours') > 0">{{ getVal(row, m, 'need_hours') }}</span>
          </template>
        </el-table-column>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
import { ref, inject, watch, onMounted } from 'vue'
import api from '../api'

const currentTaskId = inject('currentTaskId')
const pnFilter = inject('pnFilter')
const lineFilter = inject('lineFilter')
const materialFilter = inject('materialFilter')

const items = ref([])
const months = ref([])
const loading = ref(false)

onMounted(() => { if (currentTaskId.value) fetchData() })
watch(currentTaskId, () => { fetchData() })
watch(pnFilter, () => { fetchData() })
watch(lineFilter, () => { fetchData() })
watch(materialFilter, () => { fetchData() })

async function fetchData() {
  if (!currentTaskId.value) return
  loading.value = true
  try {
    const { data } = await api.get('/schedule/results/summary', {
      params: { task_id: currentTaskId.value, customer_pn: pnFilter.value, line_no: lineFilter.value, material_no: materialFilter.value }
    })
    months.value = data.months || []
    items.value = data.items || []
  } finally { loading.value = false }
}

function getVal(row, month, field) {
  const md = row.month_data || {}
  const d = md[month]
  return d ? d[field] : ''
}

// 合并: 项目组,客户,项目,型号,客户PN (col 0-4)
function spanMethod({ row, rowIndex, columnIndex }) {
  if (columnIndex > 4) return { rowspan: 1, colspan: 1 }
  const prevRow = rowIndex > 0 ? items.value[rowIndex - 1] : null
  if (prevRow && sameGroup(prevRow, row)) return { rowspan: 0, colspan: 0 }
  let count = 1
  for (let i = rowIndex + 1; i < items.value.length; i++) {
    if (sameGroup(items.value[i], row)) count++
    else break
  }
  return { rowspan: count, colspan: 1 }
}

function sameGroup(a, b) {
  return a.project_team === b.project_team && a.customer === b.customer &&
    a.project === b.project && a.model === b.model &&
    a.customer_pn === b.customer_pn
}
</script>
