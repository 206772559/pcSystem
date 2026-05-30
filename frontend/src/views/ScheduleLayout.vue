<template>
  <div>
    <el-card style="margin-bottom:8px">
      <el-form :inline="true" class="compact-form">
        <el-form-item label="需求版本">
          <el-select v-model="selectedVersion" placeholder="选择需求版本" style="width:130px" size="default">
            <el-option v-for="v in versions" :key="v" :label="v" :value="v" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="running" @click="runSchedule">一键排产</el-button>
        </el-form-item>
        <el-form-item label="任务">
          <el-select v-model="currentTaskId" @change="onTaskChange" style="width:150px" size="default">
            <el-option v-for="t in tasks" :key="t.task_id" :label="t.task_id+' ('+t.created_at+')'" :value="t.task_id" />
          </el-select>
        </el-form-item>
        <el-form-item label="客户PN">
          <el-input v-model="pnFilter" clearable @change="onFilterChange" style="width:120px" />
        </el-form-item>
        <el-form-item label="线体">
          <el-select v-model="lineFilter" clearable @change="onFilterChange" style="width:120px" filterable placeholder="全部线体">
            <el-option v-for="l in lines" :key="l.line_no" :label="l.line_no" :value="l.line_no" />
          </el-select>
        </el-form-item>
        <el-form-item label="料号">
          <el-select v-model="materialFilter" clearable @change="onFilterChange" style="width:150px" filterable placeholder="全部料号">
            <el-option v-for="m in materialList" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="success" @click="handleExport" :disabled="!currentTaskId">导出</el-button>
        </el-form-item>
      </el-form>
      <el-tabs v-model="activeTab" @tab-change="onTabChange" style="margin-top:-8px">
        <el-tab-pane label="排产—需求" name="demand" />
        <el-tab-pane label="排产—线体" name="line" />
        <el-tab-pane label="结果汇总" name="summary" />
      </el-tabs>
    </el-card>

    <router-view :key="currentTaskId" />
  </div>
</template>

<script setup>
import { ref, onMounted, provide } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter, useRoute } from 'vue-router'
import api from '../api'

const router = useRouter()
const route = useRoute()

const versions = ref([])
const selectedVersion = ref('')
const running = ref(false)
const tasks = ref([])
const currentTaskId = ref('')
const pnFilter = ref('')
const lineFilter = ref('')
const materialFilter = ref('')
const activeTab = ref('demand')
const lines = ref([])
const materialList = ref([])

provide('currentTaskId', currentTaskId)
provide('pnFilter', pnFilter)
provide('lineFilter', lineFilter)
provide('materialFilter', materialFilter)

onMounted(async () => {
  const [fRes, tRes, lRes, mRes] = await Promise.all([
    api.get('/demands/filters'),
    api.get('/schedule/tasks'),
    api.get('/lines/'),
    api.get('/materials/', { params: { page_size: 500 } }),
  ])
  versions.value = fRes.data.versions || []
  if (versions.value.length) selectedVersion.value = versions.value[0]
  tasks.value = tRes.data
  if (tRes.data.length) { currentTaskId.value = tRes.data[0].task_id }
  lines.value = lRes.data || []
  materialList.value = (mRes.data.items || []).map(m => m.material_no)
  activeTab.value = route.path.includes('line') ? 'line' : route.path.includes('summary') ? 'summary' : 'demand'
})

async function runSchedule() {
  if (!selectedVersion.value) { ElMessage.warning('请选择需求版本'); return }
  running.value = true
  try {
    const { data } = await api.post('/schedule/run', {
      version: selectedVersion.value,
    })
    ElMessage.success(data.message || `排产完成，共${data.count}条结果`)
    currentTaskId.value = data.task_id
    const tRes = await api.get('/schedule/tasks')
    tasks.value = tRes.data
  } finally { running.value = false }
}

function onTaskChange() {
  // children react to currentTaskId change via inject
}

function onFilterChange() {
  // children react to pnFilter change
}

function onTabChange(name) {
  if (name === 'line') router.push('/schedule/line')
  else if (name === 'summary') router.push('/schedule/summary')
  else router.push('/schedule/demand')
}

function handleExport() {
  if (!currentTaskId.value) return
  window.open(`http://127.0.0.1:8001/api/v1/schedule/results/export?task_id=${currentTaskId.value}`, '_blank')
}
</script>

<style scoped>
.compact-form .el-form-item {
  margin-right: 8px;
  margin-bottom: 0;
}
.compact-form:last-child {
  margin-bottom: 0;
}
</style>
