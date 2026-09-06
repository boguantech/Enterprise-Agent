import type { KnowledgeType } from "@/lib/api/knowledge";
import type { PlatformMetricsCatalogEntry } from "@/lib/api/publish";

export const KNOWLEDGE_TYPE_LABELS: Record<KnowledgeType, string> = {
  brand: "品牌资料",
  audience: "目标受众",
  scenario: "使用场景",
  pain_point: "用户痛点",
  selling_point: "核心卖点",
  objection: "异议处理",
  proof: "信任证据",
  faq: "常见问题",
  general: "背景资料",
};

export const OFFER_COVERAGE_MISSING_LABELS: Record<string, string> = {
  selling_point: "核心卖点",
  audience: "目标受众",
  scenario: "使用场景",
  assets: "商品素材",
  strategy_units: "创作方向",
};

export const CONTENT_ACTION_LABELS: Record<string, string> = {
  add_description: "补充商品描述",
  add_knowledge: "补充商品知识",
  add_audience: "补充目标受众",
  add_scenario: "补充使用场景",
  upload_assets: "上传商品素材",
  create_strategy: "创建创作方向",
  create_strategy_unit: "创建创作方向",
  link_knowledge: "绑定相关知识",
  link_assets: "绑定相关素材",
  generate_topics: "生成内容选题",
  done: "已就绪",
};

export const CONTENT_TYPE_LABELS: Record<string, string> = {
  article: "图文",
  text_post: "社媒图文",
  plain_text: "纯文案",
  thread: "系列短帖",
  script: "脚本",
  script_article: "图文脚本",
  script_text_post: "社媒文案",
  script_video: "视频脚本",
  topic: "选题",
  image: "图片",
  video: "视频",
  general: "通用内容",
  creation: "创作内容",
};

const CONTENT_PLATFORM_ALIASES: Record<string, string> = {
  blog: "blog",
  discord: "discord",
  douyin: "douyin",
  instagram: "instagram",
  instagram_carousel: "instagram",
  linkedin: "linkedin",
  reddit: "reddit",
  substack: "substack",
  tiktok: "tiktok",
  wechat_gzh: "wechat_official_account",
  wechat_official_account: "wechat_official_account",
  wechat_video: "wechat_channels",
  wechat_channels: "wechat_channels",
  x: "x",
  x_twitter: "x",
  xiaohongshu: "xiaohongshu",
  youtube: "youtube",
  youtube_shorts: "youtube",
};

const CONTENT_PLATFORM_LABELS: Record<string, string> = {
  blog: "博客长文",
  discord: "Discord",
  douyin: "抖音",
  instagram: "Instagram",
  linkedin: "LinkedIn",
  reddit: "Reddit",
  substack: "Substack",
  tiktok: "TikTok",
  wechat_official_account: "公众号",
  wechat_channels: "视频号",
  x: "X",
  xiaohongshu: "小红书",
  youtube: "YouTube Shorts",
};

export function knowledgeTypeLabel(value?: string | null) {
  if (!value) return "其他资料";
  return KNOWLEDGE_TYPE_LABELS[value as KnowledgeType] ?? "其他资料";
}

export function offerCoverageMissingLabel(value?: string | null) {
  if (!value) return "待补充内容";
  return OFFER_COVERAGE_MISSING_LABELS[value] ?? "待补充内容";
}

export function contentActionLabel(value?: string | null) {
  if (!value) return "待完善";
  return CONTENT_ACTION_LABELS[value] ?? "继续完善资料";
}

export function contentTypeLabel(value?: string | null) {
  if (!value) return "其他内容";
  return CONTENT_TYPE_LABELS[value] ?? "其他内容";
}

export function contentPlatformLabel(value?: string | null) {
  if (!value) return "-";
  const canonical = CONTENT_PLATFORM_ALIASES[value] ?? value;
  return CONTENT_PLATFORM_LABELS[canonical] ?? (isInternalFieldName(value) ? "其他渠道" : value);
}

export function isInternalFieldName(value?: string | null) {
  return Boolean(value && /^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$/i.test(value));
}

export function platformMetricLabel(key: string, entries: PlatformMetricsCatalogEntry[]) {
  for (const entry of entries) {
    for (const fields of Object.values(entry.metrics_by_content_type)) {
      const field = fields.find((item) => item.key === key);
      if (field) return metricFieldLabel(field);
    }
    for (const rule of Object.values(entry.rate_rules_by_content_type)) {
      if (rule.rate_key === key) {
        return metricFieldLabel({ key, label: rule.semantic_label_zh });
      }
    }
  }
  return null;
}

const METRIC_KEY_LABELS: Record<string, string> = {
  views: "播放量",
  sessions: "访问次数",
  clicks: "点击量",
  likes: "点赞数",
  comments: "评论数",
  shares: "分享数",
  saves: "收藏数",
  collects: "收藏数",
  follows: "新增关注",
  reach: "触达人数",
  impressions: "展示次数",
  recipients: "送达人数",
  opens: "打开次数",
  engaged_sessions: "有效访问次数",
  instagram_action_total: "内容互动次数",
};

export function metricFieldLabel(field: { key: string; label?: string | null }) {
  const label = String(field.label || "").trim();
  return /[\u3400-\u9fff]/.test(label) && !/(?:rate_key|denominator|numerator|engagement_rate)/i.test(label)
    ? label
    : METRIC_KEY_LABELS[field.key] || "内容表现指标";
}

export function contentPerformanceSourceLabel(value?: string | null) {
  const labels: Record<string, string> = {
    manual: "手工录入",
    platform: "平台回传",
    executor: "平台执行器",
  };
  if (!value) return "未标注";
  return labels[value] ?? (/^[a-z][a-z0-9_-]*$/i.test(value) ? "其他来源" : value);
}
