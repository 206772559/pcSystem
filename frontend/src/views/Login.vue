<template>
  <div class="login-wrapper">
    <el-card class="login-card" shadow="always">
      <h2 style="text-align:center;margin-bottom:24px">排产管理系统</h2>

      <!-- 登录模式 -->
      <el-form v-if="!isRegister" :model="loginForm" :rules="loginRules" ref="loginFormRef" label-width="0" autocomplete="off">
        <el-form-item prop="username">
          <el-input v-model="loginForm.username" placeholder="用户名" autocomplete="username" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="loginForm.password" type="password" placeholder="密码" show-password
            autocomplete="current-password" @keyup.enter="handleLogin" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" style="width:100%" :loading="loading" @click="handleLogin">登 录</el-button>
        </el-form-item>
        <div style="text-align:center">
          还没有账号？<el-button link type="primary" @click="switchToRegister">立即注册</el-button>
        </div>
      </el-form>

      <!-- 注册模式 -->
      <el-form v-else :model="regForm" :rules="regRules" ref="regFormRef" label-width="0" autocomplete="off">
        <el-form-item prop="username">
          <el-input v-model="regForm.username" placeholder="用户名" />
        </el-form-item>
        <el-form-item prop="real_name">
          <el-input v-model="regForm.real_name" placeholder="真实姓名" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="regForm.password" type="password" placeholder="密码" show-password />
        </el-form-item>
        <el-form-item prop="confirm_password">
          <el-input v-model="regForm.confirm_password" type="password" placeholder="确认密码" show-password
            @keyup.enter="handleRegister" />
        </el-form-item>
        <el-form-item>
          <el-button type="success" style="width:100%" :loading="loading" @click="handleRegister">注 册</el-button>
        </el-form-item>
        <div style="text-align:center">
          已有账号？<el-button link type="primary" @click="switchToLogin">去登录</el-button>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'
import { ElMessage } from 'element-plus'
import api from '../api'

const auth = useAuthStore()
const router = useRouter()
const loading = ref(false)
const isRegister = ref(false)

// ── 登录表单 ──
const loginForm = reactive({ username: 'admin', password: 'admin123' })
const loginFormRef = ref(null)
const loginRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  const valid = await loginFormRef.value.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    await auth.login(loginForm.username, loginForm.password)
    ElMessage.success('登录成功')
    router.push('/')
  } finally {
    loading.value = false
  }
}

// ── 注册表单 ──
const regForm = reactive({ username: '', real_name: '', password: '', confirm_password: '' })
const regFormRef = ref(null)
const validateConfirm = (_rule, value, callback) => {
  if (value !== regForm.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}
const regRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 2, max: 50, message: '用户名长度2-50个字符', trigger: 'blur' },
  ],
  real_name: [{ required: true, message: '请输入真实姓名', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 4, message: '密码至少4位', trigger: 'blur' },
  ],
  confirm_password: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' },
  ],
}

async function handleRegister() {
  const valid = await regFormRef.value.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    const { data } = await api.post('/auth/register', regForm)
    auth.token = data.access_token
    auth.user = data.user
    localStorage.setItem('token', data.access_token)
    localStorage.setItem('user', JSON.stringify(data.user))
    ElMessage.success('注册成功，已自动登录')
    router.push('/')
  } catch (e) {
    // error handled by interceptor
    if (e.response?.data?.detail) {
      ElMessage.error(e.response.data.detail)
    }
  } finally {
    loading.value = false
  }
}

// ── 切换 ──
function switchToRegister() {
  isRegister.value = true
  Object.assign(regForm, { username: '', real_name: '', password: '', confirm_password: '' })
}
function switchToLogin() {
  isRegister.value = false
}
</script>

<style scoped>
.login-wrapper { display:flex; justify-content:center; align-items:center; height:100vh; background:#f0f2f5; }
.login-card { width:420px; }
</style>
