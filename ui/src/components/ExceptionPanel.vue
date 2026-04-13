<script setup>
defineProps({
  exceptionList: {
    type: Array,
    required: true
  }
})
</script>

<template>
  <section class="page-card">
    <div class="card-header">
      <h2>异常展示</h2>
      <span class="header-tip">{{ exceptionList.length ? `${exceptionList.length} 项` : '无异常' }}</span>
    </div>

    <div class="exception-list">
      <el-alert
        v-for="item in exceptionList"
        :key="item.title"
        :title="item.title"
        :type="item.level"
        :description="item.detail"
        show-icon
        :closable="false"
        class="exception-item"
      />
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

.header-tip {
  color: #909399;
  font-size: 12px;
}

.exception-item + .exception-item {
  margin-top: 12px;
}

@media (max-width: 768px) {
  .page-card {
    padding: 16px;
  }
}
</style>
