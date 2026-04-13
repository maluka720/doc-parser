<script setup>
import { computed, ref } from 'vue'
import PageToolbar from './components/PageToolbar.vue'
import UploadPreviewPanel from './components/UploadPreviewPanel.vue'
import ParseStatusPanel from './components/ParseStatusPanel.vue'
import ResultTablePanel from './components/ResultTablePanel.vue'
import ExceptionPanel from './components/ExceptionPanel.vue'
import {
  demoExceptionList,
  demoExtractedFields,
  demoParseSummary,
  demoUploadedFiles,
  documentTemplates
} from './data/demoData'

const selectedTemplate = ref(documentTemplates[0].value)
const parseStatus = ref('success')

const currentTemplate = computed(
  () => documentTemplates.find((item) => item.value === selectedTemplate.value) ?? documentTemplates[0]
)

function startParse() {
  parseStatus.value = 'success'
}

function resetDemo() {
  parseStatus.value = 'idle'
}
</script>

<template>
  <div class="page-shell">
    <PageToolbar
      v-model="selectedTemplate"
      :templates="documentTemplates"
      :current-template="currentTemplate"
      @start-parse="startParse"
      @reset="resetDemo"
    />

    <main class="content-grid">
      <UploadPreviewPanel
        :uploaded-files="demoUploadedFiles"
        :current-template="currentTemplate"
      />

      <section class="result-column">
        <ParseStatusPanel
          :parse-status="parseStatus"
          :parse-summary="demoParseSummary"
          :current-template="currentTemplate"
        />
        <ResultTablePanel :fields="demoExtractedFields" />
        <ExceptionPanel :exception-list="demoExceptionList" />
      </section>
    </main>
  </div>
</template>
