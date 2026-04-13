<script setup>
const model = defineModel()

defineProps({
  templates: {
    type: Array,
    required: true
  },
  currentTemplate: {
    type: Object,
    required: true
  }
})

defineEmits(['start-parse', 'reset'])
</script>

<template>
  <header class="page-header">
    <div>
      <h1>文档解析 Demo</h1>
      <p>上传文档后进行预览，模拟解析，并按业务文档模板输出结构化结果与异常信息。</p>
    </div>

    <div class="page-actions">
      <el-select v-model="model" class="type-select">
        <el-option
          v-for="item in templates"
          :key="item.value"
          :label="item.label"
          :value="item.value"
        />
      </el-select>
      <el-button @click="$emit('reset')">重置</el-button>
      <el-button type="primary" @click="$emit('start-parse')">开始解析</el-button>
    </div>
  </header>

  <section class="template-card">
    <div class="template-item">
      <label>业务文档类型</label>
      <span>{{ currentTemplate.label }}</span>
    </div>
    <div class="template-item">
      <label>映射模板</label>
      <span>{{ currentTemplate.mappingRule }}</span>
    </div>
    <div class="template-item">
      <label>预处理规则</label>
      <span>{{ currentTemplate.preprocessRule }}</span>
    </div>
    <div class="template-item wide">
      <label>说明</label>
      <span>{{ currentTemplate.description }}</span>
    </div>
  </section>
</template>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 16px;
  padding: 20px 24px;
  background: #ffffff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.page-header h1 {
  margin: 0 0 8px;
  font-size: 24px;
  font-weight: 600;
  color: #303133;
}

.page-header p {
  margin: 0;
  color: #606266;
  font-size: 14px;
}

.page-actions {
  display: flex;
  gap: 12px;
  align-items: center;
}

.type-select {
  width: 180px;
}

.template-card {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
  padding: 16px 20px;
  background: #ffffff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.template-item {
  padding: 12px 14px;
  background: #fafafa;
  border: 1px solid #ebeef5;
  border-radius: 6px;
}

.template-item.wide {
  grid-column: span 4;
}

.template-item label {
  display: block;
  margin-bottom: 6px;
  font-size: 12px;
  color: #909399;
}

.template-item span {
  font-size: 14px;
  color: #303133;
}

@media (max-width: 1080px) {
  .page-header {
    flex-direction: column;
  }

  .template-card {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .template-item.wide {
    grid-column: span 2;
  }
}

@media (max-width: 768px) {
  .page-header {
    padding: 16px;
  }

  .page-actions {
    width: 100%;
    flex-direction: column;
    align-items: stretch;
  }

  .type-select {
    width: 100%;
  }

  .template-card {
    grid-template-columns: 1fr;
    padding: 16px;
  }

  .template-item.wide {
    grid-column: span 1;
  }
}
</style>
