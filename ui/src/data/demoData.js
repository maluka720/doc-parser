export const documentTemplates = [
  {
    label: '采购合同',
    value: 'contract',
    mappingRule: '合同字段映射模板',
    preprocessRule: '正文 + 表格 + 签署区联合提取',
    postprocessRule: '金额标准化、日期格式统一、付款条款保留原文',
    description: '这里选择的是业务文档模板，不是文件格式。不同模板会决定提示词、字段映射和录入前处理规则。',
    previewTitle: '采购合同'
  },
  {
    label: '营业执照',
    value: 'license',
    mappingRule: '工商主体信息模板',
    preprocessRule: '优先识别统一社会信用代码与主体字段',
    postprocessRule: '主体名称清洗、证照号码校验、地址字段规整',
    description: '适用于证照类材料，重点提取主体名称、证照编号、住所、法定代表人等核心字段。',
    previewTitle: '营业执照'
  },
  {
    label: '发票文件',
    value: 'invoice',
    mappingRule: '票据字段映射模板',
    preprocessRule: '优先识别票面结构和金额税额区域',
    postprocessRule: '发票金额拆分、税额校验、开票日期标准化',
    description: '适用于票据类材料，重点提取发票代码、发票号码、金额、税额、购销双方信息。',
    previewTitle: '增值税发票'
  }
]

export const demoUploadedFiles = [
  {
    name: '供应商采购合同-华东区域.pdf',
    size: '2.8 MB',
    uploadedAt: '2026-04-09 10:12',
    status: '上传成功'
  }
]

export const demoParseSummary = {
  engine: 'OCR + 大模型字段提取',
  finishedAt: '2026-04-09 10:14:32',
  duration: '18 秒',
  matchedFields: 6
}

export const demoExtractedFields = [
  {
    field: '合同编号',
    value: 'PO-2026-HDQ-018',
    source: '第 1 页标题区',
    confidence: '98%'
  },
  {
    field: '甲方名称',
    value: '上海云枢供应链有限公司',
    source: '第 1 页主体信息',
    confidence: '94%'
  },
  {
    field: '乙方名称',
    value: '苏州星河设备制造有限公司',
    source: '第 1 页主体信息',
    confidence: '96%'
  },
  {
    field: '签约日期',
    value: '2026-03-28',
    source: '第 2 页签署栏',
    confidence: '82%'
  },
  {
    field: '合同金额',
    value: 'CNY 1,286,000.00',
    source: '第 3 页付款条款',
    confidence: '88%'
  },
  {
    field: '付款方式',
    value: '30% 预付款，70% 验收后 15 日内支付',
    source: '第 3 页付款条款',
    confidence: '79%'
  }
]

export const demoExceptionList = [
  {
    level: 'warning',
    title: '签约日期置信度偏低',
    detail: '签署栏存在遮挡，建议人工核对日期。'
  },
  {
    level: 'warning',
    title: '付款方式为长文本字段',
    detail: '当前已提取完整语句，建议后续增加规则化拆分。'
  },
  {
    level: 'error',
    title: '补充扫描件未参与本次解析',
    detail: '当前静态页仅展示主文档结果，后续可扩展多文件合并解析。'
  }
]
