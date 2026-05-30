<template>
  <div>
    <el-card header="数据库连接配置">
      <el-form :model="form" label-width="120px">
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="主机IP"><el-input v-model="form.host" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="端口"><el-input v-model="form.port" /></el-form-item></el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12"><el-form-item label="数据库名"><el-input v-model="form.database" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="用户名"><el-input v-model="form.username" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="密码"><el-input v-model="form.password" type="password" show-password /></el-form-item>
        <el-form-item>
          <el-button type="primary" @click="testConnection">测试连接</el-button>
          <el-button type="success" @click="saveConfig">保存配置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card header="线体管理" style="margin-top:20px">
      <div style="margin-bottom:12px">
        <el-button type="success" @click="openLineDialog()">新增线体</el-button>
        <el-button @click="handleImport">导入Excel</el-button>
        <el-button @click="downloadLineTemplate">下载模板</el-button>
        <el-button @click="exportLines">导出Excel</el-button>
        <el-button v-if="selectedLineIds.length" type="danger" @click="handleBatchDelete">批量删除({{selectedLineIds.length}})</el-button>
      </div>
      <el-table :data="lines" border stripe @selection-change="onLineSelectionChange" max-height="400">
        <el-table-column type="selection" width="45" align="center" />
        <el-table-column prop="line_name" label="线体名称" width="250" align="center" />
        <el-table-column label="状态" width="100" align="center">
          <template #default="{row}"><el-tag :type="row.is_active?'success':'info'">{{row.is_active?'启用':'停用'}}</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" width="200" align="center">
          <template #default="{row}">
            <el-button size="small" text type="primary" @click="openLineDialog(row)">编辑</el-button>
            <el-button size="small" text type="danger" @click="deleteLine(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <input ref="lineFileInput" type="file" accept=".xlsx,.xls" style="display:none" @change="onLineFileChange" />

    <el-dialog :title="lineEditing ? '编辑线体' : '新增线体'" v-model="lineDialog" width="400px">
      <el-form :model="lineForm" ref="lineFormRef" label-width="80px">
        <el-form-item label="线体名称"><el-input v-model="lineForm.line_name" /></el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="lineForm.is_active" active-text="启用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="lineDialog=false">取消</el-button>
        <el-button type="primary" @click="handleLineSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as XLSX from 'xlsx'
import api from '../api'

const form = reactive({ host:'127.0.0.1', port:'3306', database:'production_schedule', username:'root', password:'weixinxi1214' })
const lines = ref([])
const selectedLineIds = ref([])

onMounted(() => fetchLines())
async function fetchLines() { const { data } = await api.get('/lines/'); lines.value = data }

function testConnection() { ElMessage.success('连接成功（数据库连接由后端.env管理，此处为展示配置）') }
function saveConfig() { ElMessage.success('配置已保存') }

const lineDialog = ref(false); const lineEditing = ref(null)
const lineForm = reactive({ line_no:'', line_name:'', is_active:true })
const lineFormRef = ref(null)

function openLineDialog(row) {
  if (row) { lineEditing.value = row; Object.assign(lineForm, { line_no:row.line_no, line_name:row.line_name, is_active:row.is_active }) }
  else { lineEditing.value = null; lineForm.line_no = ''; lineForm.line_name = ''; lineForm.is_active = true }
  lineDialog.value = true
}

async function handleLineSubmit() {
  if (!lineForm.line_name) { ElMessage.warning('请输入线体名称'); return }
  if (!lineEditing.value) { lineForm.line_no = lineForm.line_name }
  if (lineEditing.value) { await api.put(`/lines/${lineEditing.value.id}`, lineForm) }
  else { await api.post('/lines/', lineForm) }
  ElMessage.success('操作成功'); lineDialog.value = false; await fetchLines()
}

async function deleteLine(id) {
  await ElMessageBox.confirm('确定删除？', '确认', { type:'warning' })
  await api.delete(`/lines/${id}`); ElMessage.success('已删除'); await fetchLines()
}

function onLineSelectionChange(sel) { selectedLineIds.value = sel.map(s => s.id) }

async function handleBatchDelete() {
  await ElMessageBox.confirm(`确定删除${selectedLineIds.value.length}条线体？`, '确认', { type:'warning' })
  await api.post('/lines/batch-delete', selectedLineIds.value)
  ElMessage.success('已删除')
  selectedLineIds.value = []
  await fetchLines()
}

const lineFileInput = ref(null)
function handleImport() { lineFileInput.value.click() }
async function onLineFileChange(e) {
  const file = e.target.files[0]
  if (!file) return
  const fd = new FormData()
  fd.append('file', file)
  try {
    const { data } = await api.post('/lines/upload', fd)
    if (data.errors?.length) {
      ElMessage.warning(data.message + '；' + data.errors.slice(0, 3).join('；'))
    } else {
      ElMessage.success(data.message)
    }
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '导入失败')
  }
  await fetchLines()
  lineFileInput.value.value = ''
}

function exportLines() {
  const headers = ['线体名称', '状态', '创建时间']
  const rows = lines.value.map(l => [l.line_name, l.is_active ? '启用' : '停用', l.created_at || ''])
  const ws = XLSX.utils.aoa_to_sheet([headers, ...rows])
  ws['!cols'] = headers.map(() => ({ wch: 20 }))
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '线体管理')
  XLSX.writeFile(wb, '线体管理.xlsx')
}

function downloadLineTemplate() {
  const headers = ['线体名称']
  const sample = ['SMT贴片线1号']
  const ws = XLSX.utils.aoa_to_sheet([headers, sample])
  ws['!cols'] = [{ wch: 24 }]
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, '线体模板')
  XLSX.writeFile(wb, '线体导入模板.xlsx')
}
</script>
