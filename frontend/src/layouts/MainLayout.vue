<template>
  <el-container style="height:100vh">
    <el-aside width="220px" style="background:#304156">
      <div class="logo">排产管理系统</div>
      <el-menu
        :default-active="$route.path"
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409EFF"
        router
      >
        <el-menu-item index="/dashboard"><el-icon><HomeFilled /></el-icon> 首页</el-menu-item>
        <el-sub-menu index="data">
          <template #title><el-icon><Document /></el-icon> 基础数据</template>
          <el-menu-item index="/materials">料号信息</el-menu-item>
          <el-menu-item index="/pn-mappings">PN-成品对应</el-menu-item>
          <el-menu-item index="/bom">成品-子料对应</el-menu-item>
        </el-sub-menu>
        <el-sub-menu index="plan">
          <template #title><el-icon><Calendar /></el-icon> 排产配置</template>
          <el-menu-item index="/production-days">排产天数</el-menu-item>
          <el-menu-item index="/trial-changes">线体信息</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/demands"><el-icon><Upload /></el-icon> 需求导入</el-menu-item>
        <el-menu-item index="/demand-summary"><el-icon><DataBoard /></el-icon> 基础数据汇总</el-menu-item>
        <el-menu-item index="/schedule/demand"><el-icon><DataAnalysis /></el-icon> 排产结果</el-menu-item>
        <el-menu-item index="/loading"><el-icon><DataAnalysis /></el-icon> Loading计算</el-menu-item>
        <template v-if="isAdmin">
          <el-menu-item index="/users"><el-icon><User /></el-icon> 用户管理</el-menu-item>
          <el-menu-item index="/config"><el-icon><Setting /></el-icon> 系统配置</el-menu-item>
        </template>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #dcdfe6">
        <span style="font-size:16px;font-weight:bold">{{ $route.meta.title }}</span>
        <div>
          <span style="margin-right:12px">{{ user?.real_name }} ({{ user?.role_name }})</span>
          <el-button size="small" @click="handleLogout">退出</el-button>
        </div>
      </el-header>
      <el-main>
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'
import { HomeFilled, Document, Calendar, Upload, DataAnalysis, DataBoard, User, Setting } from '@element-plus/icons-vue'

const auth = useAuthStore()
const router = useRouter()
const user = computed(() => auth.user)
const isAdmin = computed(() => auth.isAdmin)

function handleLogout() {
  auth.logout()
  router.push('/login')
}
</script>

<style>
.logo { color:#fff; font-size:18px; font-weight:bold; text-align:center; padding:16px 0; border-bottom:1px solid #4a5e74; }
.el-menu { border-right:none !important; }
</style>
