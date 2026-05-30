<template>
  <div>
    <el-row :gutter="20">
      <el-col :span="6" v-for="card in cards" :key="card.title">
        <el-card shadow="hover">
          <div style="text-align:center">
            <div style="font-size:32px;color:#409EFF">{{ card.count }}</div>
            <div style="margin-top:8px;color:#909399">{{ card.title }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>
    <el-card style="margin-top:20px">
      <h3>快捷操作</h3>
      <el-row :gutter="12" style="margin-top:12px">
        <el-col :span="4"><el-button type="primary" @click="$router.push('/materials')">料号维护</el-button></el-col>
        <el-col :span="4"><el-button type="success" @click="$router.push('/demands')">需求导入</el-button></el-col>
        <el-col :span="4"><el-button type="warning" @click="$router.push('/schedule')">排产结果</el-button></el-col>
      </el-row>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'

const cards = ref([
  { title: '料号数量', count: 0 },
  { title: '本月需求', count: 0 },
  { title: '排产任务', count: 0 },
  { title: '活跃线体', count: 0 },
])

onMounted(async () => {
  try {
    const [mRes, dRes, sRes, lRes] = await Promise.all([
      api.get('/materials/', { params: { page_size: 1 } }),
      api.get('/demands/', { params: { page_size: 1 } }),
      api.get('/schedule/tasks'),
      api.get('/lines/'),
    ])
    cards.value[0].count = mRes.data.total || 0
    cards.value[1].count = dRes.data.total || 0
    cards.value[2].count = sRes.data.length || 0
    cards.value[3].count = lRes.data.length || 0
  } catch (e) { /* ignore */ }
})
</script>
