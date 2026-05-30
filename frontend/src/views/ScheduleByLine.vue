<template>
  <div>
    <el-table :data="results" border stripe v-loading="loading" :span-method="spanMethod"
      max-height="calc(100vh - 215px)">
      <el-table-column prop="schedule_date" label="日期" width="110" fixed="left" align="center" />
      <el-table-column prop="line" label="线体" width="100" fixed="left" align="center" />
      <el-table-column prop="line_initial_hours" label="线体初始可用时长(h)" width="140" align="center" />
      <el-table-column prop="labor" label="人力" width="60" align="center" />
      <el-table-column prop="customer_pn" label="客户PN" width="150" align="center" />
      <el-table-column prop="material_no" label="料号" width="150" align="center" />
      <el-table-column prop="uph" label="UPH" width="80" align="center" />
      <el-table-column prop="require_qty" label="需求数量" width="100" align="center" />
      <el-table-column prop="scheduled_qty" label="已排数量" width="90" align="center" />
      <el-table-column prop="unscheduled_qty" label="未排数量" width="90" align="center" />
      <el-table-column label="线体剩余时间(h)" width="130" align="center">
        <template #default="{row}">
          <span>{{ row.line_remaining_hours }}</span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
import { ref, inject, watch, onMounted } from 'vue'
import api from '../api'

const currentTaskId = inject('currentTaskId')
const lineFilter = inject('lineFilter')
const materialFilter = inject('materialFilter')
const results = ref([])
const loading = ref(false)

onMounted(() => { if (currentTaskId.value) fetchData() })
watch(currentTaskId, () => { fetchData() })
watch(lineFilter, () => { fetchData() })
watch(materialFilter, () => { fetchData() })

async function fetchData() {
  if (!currentTaskId.value) return
  loading.value = true
  try {
    const { data } = await api.get('/schedule/results/by-line', {
      params: { task_id: currentTaskId.value, line_no: lineFilter.value, material_no: materialFilter.value }
    })
    results.value = data.items
  } finally { loading.value = false }
}

// 合并 日期+线体+初始可用时长+人力（列0-3，同组值相同）
function spanMethod({ row, rowIndex, columnIndex }) {
  if (columnIndex > 3) return { rowspan: 1, colspan: 1 }

  const prevRow = rowIndex > 0 ? results.value[rowIndex - 1] : null
  const sameGroup = prevRow && prevRow.schedule_date === row.schedule_date && prevRow.line === row.line

  if (sameGroup) return { rowspan: 0, colspan: 0 }

  let count = 1
  for (let i = rowIndex + 1; i < results.value.length; i++) {
    const r = results.value[i]
    if (r.schedule_date === row.schedule_date && r.line === row.line) count++
    else break
  }
  return { rowspan: count, colspan: 1 }
}
</script>
