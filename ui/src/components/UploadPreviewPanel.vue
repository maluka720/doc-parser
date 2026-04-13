<script setup>
import { UploadFilled } from '@element-plus/icons-vue'

defineProps({
  uploadedFiles: {
    type: Array,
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
      <h2>上传与预览</h2>
      <span class="header-tip">支持 PDF、PNG、JPG、DOCX</span>
    </div>

    <div class="section-block">
      <el-upload drag action="#" :auto-upload="false" class="upload-panel">
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">将文件拖到此处，或 <em>点击上传</em></div>
        <template #tip>
          <div class="el-upload__tip">当前按“{{ currentTemplate.label }}”模板执行解析与字段映射</div>
        </template>
      </el-upload>
    </div>

    <div class="section-block">
      <div class="block-header">
        <span>已上传文件</span>
      </div>

      <div class="file-list">
        <div v-for="file in uploadedFiles" :key="file.name" class="file-row">
          <div>
            <div class="file-name">{{ file.name }}</div>
            <div class="file-meta">{{ file.size }} ｜ {{ file.uploadedAt }}</div>
          </div>
          <el-tag type="success">{{ file.status }}</el-tag>
        </div>
      </div>
    </div>

    <div class="section-block">
      <div class="block-header">
        <span>文档预览</span>
        <span class="block-extra">第 1 页 / 共 6 页</span>
      </div>

      <div class="preview-panel">
        <div class="preview-page">
          <div class="preview-title">{{ currentTemplate.previewTitle }}</div>
          <div class="preview-line wide"></div>
          <div class="preview-line"></div>
          <div class="preview-line"></div>
          <div class="preview-line wide"></div>
          <div class="preview-line"></div>
          <div class="preview-line"></div>
          <div class="preview-signature"></div>
        </div>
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

.card-header,
.block-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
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

.header-tip,
.block-extra,
.file-meta {
  color: #909399;
  font-size: 12px;
}

.section-block + .section-block {
  margin-top: 20px;
}

.block-header {
  margin-bottom: 12px;
  font-size: 14px;
  font-weight: 500;
  color: #303133;
}

.upload-panel {
  width: 100%;
}

.upload-panel :deep(.el-upload-dragger) {
  width: 100%;
  padding: 28px 16px;
  border-radius: 6px;
}

.file-list {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  overflow: hidden;
}

.file-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: #ffffff;
}

.file-row + .file-row {
  border-top: 1px solid #ebeef5;
}

.file-name {
  font-size: 14px;
  color: #303133;
}

.preview-panel {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  background: #fafafa;
  padding: 20px;
}

.preview-page {
  width: 100%;
  min-height: 520px;
  padding: 24px;
  background: #ffffff;
  border: 1px solid #dcdfe6;
}

.preview-title {
  margin-bottom: 20px;
  text-align: center;
  font-size: 22px;
  font-weight: 600;
  color: #303133;
}

.preview-line {
  height: 14px;
  margin-bottom: 14px;
  background: #ebeef5;
  border-radius: 4px;
}

.preview-line.wide {
  width: 100%;
}

.preview-line:not(.wide) {
  width: 72%;
}

.preview-signature {
  width: 32%;
  height: 18px;
  margin-top: 48px;
  background: #ebeef5;
  border-radius: 4px;
}

@media (max-width: 768px) {
  .page-card {
    padding: 16px;
  }

  .file-row {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
