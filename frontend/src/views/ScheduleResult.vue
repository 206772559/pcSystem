<template>
  <div>
    <el-table :data="results" border stripe v-loading="loading" :span-method="spanMethod"
      max-height="calc(100vh - 215px)">
      <el-table-column prop="schedule_date" label="排产日期" width="110" fixed="left" align="center" />
      <el-table-column prop="customer_pn" label="客户PN" width="140" fixed="left" align="center" />
      <el-table-column prop="material_no" label="料号" width="140" align="center" />
      <el-table-column prop="line" label="线体" width="100" align="center" />
      <el-table-column prop="line_initial_hours" label="线体初始可用时长(h)" width="140" align="center" />
      <el-table-column prop="uph" label="UPH" width="80" align="center" />
      <el-table-column prop="labor" label="人力" width="60" align="center" />
      <el-table-column prop="require_qty" label="需求数量" width="100" align="center" />
      <el-table-column prop="scheduled_qty" label="已排数量" width="90" align="center" />
      <el-table-column prop="unscheduled_qty" label="未排数量" width="90" align="center" />
      <el-table-column label="所需工时(h)" width="100" align="center">
        <template #default="{row}">
          <span>{{ row.need_hours }}</span>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="rPage" v-model:page-size="rPageSize" :total="rTotal"
      :page-sizes="[50,100,200,500,1000]"
      layout="total,sizes,prev,pager,next" @current-change="fetchData" @size-change="fetchData"
      style="margin-top:16px;justify-content:flex-end" />
  </div>
</template>

<script setup>
import { ref, inject, watch, onMounted } from 'vue'
import api from '../api'

const currentTaskId = inject('currentTaskId')
const pnFilter = inject('pnFilter')
const lineFilter = inject('lineFilter')
const materialFilter = inject('materialFilter')

const results = ref([])
const rTotal = ref(0); const rPage = ref(1); const rPageSize = ref(100)
const loading = ref(false)

onMounted(() => { if (currentTaskId.value) fetchData() })

watch(currentTaskId, () => { rPage.value = 1; fetchData() })
watch(pnFilter, () => { rPage.value = 1; fetchData() })
watch(lineFilter, () => { rPage.value = 1; fetchData() })
watch(materialFilter, () => { rPage.value = 1; fetchData() })

async function fetchData() {
  if (!currentTaskId.value) return
  loading.value = true
  try {
    const { data } = await api.get('/schedule/results', {
      params: { task_id: currentTaskId.value, customer_pn: pnFilter.value, line_no: lineFilter.value, material_no: materialFilter.value, page: rPage.value, page_size: rPageSize.value }
    })
    results.value = data.items; rTotal.value = data.total
  } finally { loading.value = false }
}

// 合并 排产日期(列0) + 客户PN(列1)
function spanMethod({ row, rowIndex, columnIndex }) {
  if (columnIndex > 1) return { rowspan: 1, colspan: 1 }

  const prevRow = rowIndex > 0 ? results.value[rowIndex - 1] : null

  if (columnIndex === 0) {
    // 排产日期: 相同日期+相同PN合并
    if (prevRow && prevRow.schedule_date === row.schedule_date && prevRow.customer_pn === row.customer_pn) {
      return { rowspan: 0, colspan: 0 }
    }
    let count = 1
    for (let i = rowIndex + 1; i < results.value.length; i++) {
      const r = results.value[i]
      if (r.schedule_date === row.schedule_date && r.customer_pn === row.customer_pn) count++
      else break
    }
    return { rowspan: count, colspan: 1 }
  }
  if (columnIndex === 1) {
    // 客户PN: 相同PN合并
    if (prevRow && prevRow.customer_pn === row.customer_pn && prevRow.schedule_date === row.schedule_date) {
      return { rowspan: 0, colspan: 0 }
    }
    let count = 1
    for (let i = rowIndex + 1; i < results.value.length; i++) {
      const r = results.value[i]
      if (r.customer_pn === row.customer_pn && r.schedule_date === row.schedule_date) count++
      else break
    }
    return { rowspan: count, colspan: 1 }
  }
  return { rowspan: 1, colspan: 1 }
}
</script>
