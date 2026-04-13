<script setup>
defineProps({
  parseStatus: {
    type: String,
    required: true
  },
  parseSummary: {
    type: Object,
    required: true
  },
  currentTemplate: {
    type: Object,
    required: true
  }
})
</script>

<template>
  <section class="page-card">
    <div class="card-header">
      <h2>解析状态</h2>
      <el-tag :type="parseStatus === 'success' ? 'success' : 'info'">
        {{ parseStatus === 'success' ? '解析完成' : '待解析' }}
      </el-tag>
    </div>

    <div class="status-panel">
      <div class="status-item">
        <label>解析引擎</label>
        <span>{{ parseSummary.engine }}</span>
      </div>
      <div class="status-item">
        <label>完成时间</label>
        <span>{{ parseSummary.finishedAt }}</span>
      </div>
      <div class="status-item">
        <label>耗时</label>
        <span>{{ parseSummary.duration }}</span>
      </div>
      <div class="status-item">
        <label>命中字段数</label>
        <span>{{ parseSummary.matchedFields }}</span>
      </div>
      <div class="status-item wide">
        <label>当前模板处理逻辑</label>
        <span>{{ currentTemplate.postprocessRule }}</span>
      </div>
    </div>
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
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.card-header h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.status-panel {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.status-item {
  padding: 12px 14px;
  background: #fafafa;
  border: 1px solid #ebeef5;
  border-radius: 6px;
}

.status-item.wide {
  grid-column: span 2;
}

.status-item label {
  display: block;
  margin-bottom: 6px;
  font-size: 12px;
  color: #909399;
}

.status-item span {
  font-size: 14px;
  color: #303133;
}

@media (max-width: 768px) {
  .page-card {
    padding: 16px;
  }

  .status-panel {
    grid-template-columns: 1fr;
  }

  .status-item.wide {
    grid-column: span 1;
  }
}
</style>
