<script setup>
defineProps({
  fields: {
    type: Array,
    required: true
  }
})
</script>

<template>
  <section class="page-card">
    <div class="card-header">
      <h2>结果展示</h2>
    </div>

    <el-table :data="fields" border stripe>
      <el-table-column prop="field" label="字段名" min-width="120" />
      <el-table-column prop="value" label="提取结果" min-width="220" />
      <el-table-column prop="source" label="来源位置" min-width="180" />
      <el-table-column prop="confidence" label="置信度" width="100" />
    </el-table>
  </section>
</template>

<style scoped>
.page-card {
  background: #ffffff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 20px;
}

.card-header {
  margin-bottom: 16px;
}

.card-header h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

:deep(.el-table .cell) {
  font-size: 13px;
}

@media (max-width: 768px) {
  .page-card {
    padding: 16px;
  }
}
</style>
