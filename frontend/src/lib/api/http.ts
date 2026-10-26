import type { AxiosError } from "axios";

export type ApiErrorPayload = {
  detail?: string;
  message?: string;
  title?: string;
  error?: {
    detail?: string;
    message?: string;
    title?: string;
  };
};

export function toUserFacingErrorMessage(value: unknown, fallback = "请求失败，请稍后重试") {
  const text = typeof value === "string" ? value : value instanceof Error ? value.message : "";
  if (!text) return fallback;

  // Exact backend copy, mapped before the generic fallbacks so a Chinese UI
  // never surfaces these English details verbatim.
  const exact: Record<string, string> = {
    "REVIEW_VERSION_CONFLICT": "审核内容已更新，请刷新后重新确认。",
    "REVIEW_VERSION_REQUIRED": "缺少当前审核版本，请刷新页面。",
    "IDEMPOTENCY_PAYLOAD_CONFLICT": "本次操作内容与已有提交不同，请刷新后重新确认。",
    "IDEMPOTENCY_IN_PROGRESS": "本次操作仍在处理中，请稍后刷新状态。",
    "Incorrect email or password": "邮箱或密码不正确",
    "DAM access is not enabled": "未开通素材资产域访问权限",
    "Content access is not enabled": "未开通内容域访问权限",
    "Admin privileges required": "需要管理员权限",
    "Global admin privileges required": "需要全局管理员权限",
  };
  if (exact[text]) return exact[text];

  if (/Unsupported Oransim platform/i.test(text)) {
    return "当前渠道暂不支持效果预测，请更换渠道后重试。";
  }

  if (/illegal header|bearer\s*['`]?\s*|empty credential|credential.*required|api.?key.*required/i.test(text)) {
    return "请先填写有效的连接凭证。";
  }

  if (/status code 4\d\d|bad request|upstream.*reject|upstream.*4\d\d/i.test(text)) {
    return "上游连接未通过，请检查配置与权限。";
  }

  if (/key|auth|unauthorized|response.status|response_status|所属分组已停用|401|403/i.test(text)) {
    return "当前生成服务暂不可用，请稍后再试或联系管理员处理。";
  }

  if (/status code 5\d\d|Internal Server Error/i.test(text)) {
    return "请求暂未完成，请稍后重试或联系管理员处理。";
  }

  if (/status code 404|not found|404/i.test(text)) {
    return fallback;
  }

  if (/timeout|exceeded|network|ECONNABORTED/i.test(text)) {
    return "请求处理时间较长，请稍后刷新或重试。";
  }

  if (/Only delivered|Only failed|Only confirmed|already confirmed|already rejected|cannot be confirmed|cannot be rejected|Confirmed jobs cannot|Rejected jobs cannot|max retries/i.test(text)) {
    return "当前任务状态不支持此操作，请刷新后重试。";
  }

  return text;
}

export function getApiErrorMessage(error: unknown, fallback = "请求失败，请稍后重试") {
  const axiosError = error as AxiosError<ApiErrorPayload>;
  const data = axiosError.response?.data;
  if (typeof data?.error?.detail === "string") return toUserFacingErrorMessage(data.error.detail, fallback);
  if (typeof data?.error?.message === "string") return toUserFacingErrorMessage(data.error.message, fallback);
  if (typeof data?.error?.title === "string") return toUserFacingErrorMessage(data.error.title, fallback);
  if (typeof data?.detail === "string") return toUserFacingErrorMessage(data.detail, fallback);
  if (typeof data?.message === "string") return toUserFacingErrorMessage(data.message, fallback);
  if (typeof data?.title === "string") return toUserFacingErrorMessage(data.title, fallback);
  if (axiosError.message) return toUserFacingErrorMessage(axiosError.message, fallback);
  return fallback;
}

export function unwrapData<T>(response: { data: T }) {
  return response.data;
}
