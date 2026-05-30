<template>
  <div>
    <el-form :inline="true">
      <el-form-item>
        <el-button type="success" @click="openDialog()">新增用户</el-button>
      </el-form-item>
    </el-form>

    <el-table :data="list" border stripe v-loading="loading" @selection-change="onSelectionChange">
      <el-table-column type="selection" width="45" align="center" />
      <el-table-column prop="id" label="ID" width="60" align="center" />
      <el-table-column prop="username" label="用户名" width="120" align="center" />
      <el-table-column prop="real_name" label="姓名" width="100" align="center" />
      <el-table-column prop="role_name" label="角色" width="80" align="center" />
      <el-table-column label="状态" width="80" align="center">
        <template #default="{row}"><el-tag :type="row.is_active?'success':'info'">{{row.is_active?'启用':'禁用'}}</el-tag></template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="160" align="center" />
      <el-table-column label="操作" width="150" align="center">
        <template #default="{row}">
          <el-button size="small" text type="primary" @click="openDialog(row)">编辑</el-button>
          <el-button size="small" text type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" :total="total" :page-size="pageSize"
      layout="total,prev,pager,next" @current-change="fetchData" style="margin-top:16px;justify-content:flex-end" />
    <el-button v-if="selectedIds.length" type="danger" @click="handleBatchDelete" style="margin-top:12px">批量删除({{selectedIds.length}})</el-button>

    <el-dialog :title="editing?'编辑用户':'新增用户'" v-model="dialogVisible" width="450px" @close="resetForm">
      <el-form :model="form" ref="formRef" label-width="80px">
        <el-form-item label="用户名" prop="username"><el-input v-model="form.username" :disabled="!!editing" /></el-form-item>
        <el-form-item label="密码" prop="password"><el-input v-model="form.password" type="password" :placeholder="editing?'留空不修改密码':'请输入密码'" /></el-form-item>
        <el-form-item label="姓名"><el-input v-model="form.real_name" /></el-form-item>
        <el-form-item label="角色">
          <el-select v-model="form.role_id" style="width:100%"><el-option v-for="r in roles" :key="r.id" :label="r.role_name" :value="r.id" /></el-select>
        </el-form-item>
        <el-form-item label="状态" v-if="editing">
          <el-switch v-model="form.is_active" active-text="启用" inactive-text="禁用" :active-value="true" :inactive-value="false" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible=false">取消</el-button>
        <el-button type="primary" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const list = ref([]); const total = ref(0); const page = ref(1); const pageSize = ref(20)
const loading = ref(false); const roles = ref([])
const selectedIds = ref([])

onMounted(() => { fetchRoles(); fetchData() })
async function fetchRoles() { const { data } = await api.get('/users/roles'); roles.value = data }
async function fetchData() {
  loading.value = true
  try {
    const { data } = await api.get('/users/', { params: { page:page.value, page_size:pageSize.value } })
    list.value = data.items; total.value = data.total
  } finally { loading.value = false }
}

const dialogVisible = ref(false); const editing = ref(null)
const form = reactive({ username:'', password:'', real_name:'', role_id:'', is_active:true })
const formRef = ref(null)

function openDialog(row) {
  resetForm()
  if (row) { editing.value = row; Object.assign(form, { username:row.username, password:'', real_name:row.real_name, role_id: row.role_id, is_active:row.is_active }) }
  dialogVisible.value = true
}
function resetForm() { editing.value = null; Object.assign(form, { username:'', password:'', real_name:'', role_id:'', is_active:true }) }

async function handleSubmit() {
  if (!form.real_name || !form.role_id) { ElMessage.warning('请填写必填项'); return }
  if (!editing.value && !form.password) { ElMessage.warning('请输入密码'); return }
  if (editing.value) { await api.put(`/users/${editing.value.id}`, form) }
  else { await api.post('/users/', form) }
  ElMessage.success('操作成功'); dialogVisible.value = false; await fetchData()
}

async function handleDelete(id) {
  await ElMessageBox.confirm('确定删除该用户？', '确认', { type:'warning' })
  await api.delete(`/users/${id}`); ElMessage.success('已删除'); await fetchData()
}

function onSelectionChange(sel) { selectedIds.value = sel.map(s => s.id) }

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedIds.value.length}个用户？`, '确认', { type:'warning' })
  await api.post('/users/batch-delete', selectedIds.value)
  ElMessage.success('已删除')
  selectedIds.value = []
  await fetchData()
}
</script>
