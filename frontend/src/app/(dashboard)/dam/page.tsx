"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import {
  FolderOpen,
  UploadCloud,
  Search,
  Eye,
  Download,
  Trash2,
  Tag,
  Grid,
  List,
  ChevronRight,
  Plus,
  Link as LinkIcon,
  X,
  FileCheck,
  Loader2,
  FileText,
  Info,
  PlayCircle,
} from "lucide-react";
import { getApiErrorMessage } from "@/lib/api/http";
import { formatBytes } from "@/lib/format-bytes";
import { damService, type DamMedia, type DamMediaAiTags, type DamTagDimension, type DamUploadTaskDetail, type DamUploadTaskPolicy } from "@/lib/api/dam";
import {
  DAM_FOLDER_DOWNLOAD_FAILED_MESSAGE,
  downloadDamFolder,
  downloadDamTargetsInSequence,
  openDamDownload,
  resolveDamDownloadUrl,
} from "@/lib/dam-download";
import { useGeneralStore } from "@/lib/store";

interface MediaFile {
  id: string;
  name: string;
  type: "image" | "video" | "document";
  size: string;
  uploadedAt: string;
  tags: string[];
  /** 真实标签投影，用于按 (dimension_id, value) 预选结构化选项。 */
  tagRefs: Array<{ value: string; dimension_id: string | null; source: string }>;
  parentFolderId?: string;
  note?: string;
  scriptIds: string[];
  /** D-03 投影的真实生命周期字段：非 available 的素材没有短期访问 URL。 */
  availability: "available" | "unavailable" | "deleted";
  /** D-04 单对象投影的真实资源版本；列表行为 undefined，抽屉读取后填充。 */
  resourceVersion?: number;
}

/** 抽屉的单对象读取状态：详情数据不来自列表行内快照。 */
interface MediaDetail {
  file: MediaFile;
  loading: boolean;
  error: string | null;
}

/** 预览控件在 URL 不可获取时给出的稳定业务原因（按真实 lifecycle 字段分档）。 */
const MEDIA_PREVIEW_AVAILABILITY_REASON: Record<
  Exclude<MediaFile["availability"], "available">,
  string
> = {
  unavailable: "该素材当前标记为暂不可用。",
  deleted: "该素材已删除。",
};

interface MediaPreview {
  file: MediaFile;
  /** 后端 D-05 下发的一次性短期访问 URL；null 表示尚未取到或取不到。 */
  url: string | null;
  /** url 为 null 时的稳定业务原因；正在获取时为 null。 */
  reason: string | null;
}

interface Folder {
  id: string;
  name: string;
  fileCount: number;
  totalSize: string;
  parentId: string | null; // 树形结构根节点为 null
  associatedScriptId?: string;
  associatedScriptTitle?: string;
}

const emptyFiles: MediaFile[] = [];

const AI_TAG_STATUS_LABELS: Record<string, string> = {
  not_requested: "未请求打标",
  pending: "等待打标",
  running: "正在打标",
  completed: "打标完成",
  failed: "打标失败",
};

function aiTagStatusLabel(status: string): string {
  return AI_TAG_STATUS_LABELS[status] ?? status;
}

/**
 * 单一投影器：D-03 列表行与 D-04 单对象读取产出同一种 `MediaFile`，
 * 避免"列表一份、详情另一份"导致两个面互相矛盾。
 */
function mapMediaFile(media: DamMedia): MediaFile {
  return {
    id: media.id,
    name: media.original_filename || media.title,
    type: (media.file_type === "video" ? "video" : media.file_type === "image" ? "image" : "document") as MediaFile["type"],
    size: formatBytes(media.file_size),
    uploadedAt: new Date(media.created_at).toLocaleString("zh-CN"),
    tags: [...media.custom_tags, ...media.tags.map((tag) => tag.value)],
    tagRefs: media.tags.map((tag) => ({
      value: tag.value,
      dimension_id: tag.dimension_id,
      source: tag.source,
    })),
    parentFolderId: media.folder_name || undefined,
    scriptIds: media.script_submission_ids,
    availability: media.availability,
    resourceVersion: media.resource_version,
  };
}

/**
 * 单一上传执行器：创建/续传两条入口共用「直传 → confirm → 重载」三步，
 * 避免两条入口对该流程给出不同语义。
 *
 * 返回是否成功落库，调用方据此收口未落库横幅——不留下一个已经成功的"待续传"提示。
 */
async function runUploadTask(
  workspaceId: string,
  policy: DamUploadTaskPolicy,
  file: File,
  setUploading: (busy: boolean) => void,
  triggerToast: (message: string) => void,
  reload: () => Promise<void>,
): Promise<boolean> {
  try {
    const form = new FormData();
    Object.entries(policy.fields).forEach(([key, value]) => form.append(key, value));
    form.append("file", file);
    const uploadResponse = await fetch(policy.upload_url, { method: "POST", body: form });
    if (!uploadResponse.ok) throw new Error(`STORAGE_UPLOAD_${uploadResponse.status}`);
    await damService.confirmUploadTask(workspaceId, policy.task_id);
    await reload();
    triggerToast("素材上传完成，已写入素材库。");
    return true;
  } catch (error) {
    console.error("Failed to upload DAM media", error);
    triggerToast("素材上传未完成，请检查权限、OSS 配置或重试。");
    return false;
  } finally {
    setUploading(false);
  }
}

export default function DamPage() {
  const [viewMode, setViewMode] = useState<"folder" | "grid">("folder");
  const [currentFolder, setCurrentFolder] = useState<Folder | null>(null);
  const [folderHistory, setFolderHistory] = useState<Folder[]>([]);
  
  // 搜索和过滤
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");

  const [folders, setFolders] = useState<Folder[]>([]);
  const [files, setFiles] = useState<MediaFile[]>(emptyFiles);
  const [availableScripts, setAvailableScripts] = useState<{ id: string; title: string }[]>([]);
  const [scriptsError, setScriptsError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<{ done: number; total: number } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const folderInputRef = useRef<HTMLInputElement>(null);
  /** 已创建但未落库的上传任务：凭据过期后按 id 复读状态再决定续传还是收口。 */
  const [resumableUpload, setResumableUpload] = useState<{ taskId: string; file: File } | null>(null);
  const workspaceId = useGeneralStore((state) => state.currentWorkspace?.id || "");

  // 下载状态：文件夹归档为异步任务（创建 + 轮询），批量下载为串行逐文件。
  const [folderDownloadBusy, setFolderDownloadBusy] = useState(false);
  const [batchDownloadBusy, setBatchDownloadBusy] = useState(false);
  const [selectedFileIds, setSelectedFileIds] = useState<Set<string>>(new Set());
  const [imagePreviewUrls, setImagePreviewUrls] = useState<Record<string, string>>({});
  const [zoomImage, setZoomImage] = useState<{ name: string; url: string } | null>(null);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadedWorkspace, setLoadedWorkspace] = useState("");
  const loadSequence = useRef(0);
  const loadMedia = useCallback(async () => {
    if (!workspaceId) {
      setLoading(false);
      setLoadError(null);
      setLoadedWorkspace("");
      setFiles(emptyFiles);
      setFolders([]);
      return;
    }
    const sequence = ++loadSequence.current;
    setLoading(true);
    setLoadError(null);
    try {
    const response = await damService.getMediaList({ workspace_id: workspaceId, page: 1, page_size: 100 });
    const nextFiles = response.data.map(mapMediaFile);
    const folderResponse = await damService.getFolders({ workspace_id: workspaceId, page: 1, page_size: 100 });
    if (sequence !== loadSequence.current) return;
    setFiles(nextFiles);
    setLoadedWorkspace(workspaceId);
    const previews = await Promise.all(nextFiles.filter((file) => file.type === "image" || file.type === "video").map(async (file) => {
      try {
        return [file.id, await damService.getMediaPreviewUrl(workspaceId, file.id)] as const;
      } catch {
        return null;
      }
    }));
    if (sequence !== loadSequence.current) return;
    setImagePreviewUrls(Object.fromEntries(previews.filter((item) => item !== null)));
    setFolders(folderResponse.data.map((folder) => ({
      id: folder.name,
      name: folder.name.split("/").at(-1) || folder.name,
      fileCount: folder.total_files,
      totalSize: formatBytes(folder.total_size),
      parentId: folder.name.includes("/") ? folder.name.slice(0, folder.name.lastIndexOf("/")) : null,
    })));
    } catch (error) {
      if (sequence === loadSequence.current) setLoadError(getApiErrorMessage(error, "素材列表暂不可用，请重试。"));
    } finally {
      if (sequence === loadSequence.current) setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    const timer = window.setTimeout(() => void loadMedia(), 0);
    if (!workspaceId) {
      return () => window.clearTimeout(timer);
    }
    let cancelled = false;
    void damService.getApprovedScripts(workspaceId)
        .then((response) => setAvailableScripts(response.data.map((script) => ({ id: script.publishing_job_id || script.id || "", title: script.title }))))
        .catch((error) => {
          if (!cancelled) setScriptsError(getApiErrorMessage(error, "可关联脚本暂不可用。"));
        });
    return () => {
      window.clearTimeout(timer);
      cancelled = true;
      loadSequence.current += 1;
    };
  }, [workspaceId, loadMedia]);
  const [toast, setToast] = useState<string | null>(null);

  // 文件夹懒加载状态

  // 详情抽屉状态 (Tab 切换管理)
  const [selectedFileId, setSelectedFileId] = useState("");
  const [mediaDetail, setMediaDetail] = useState<MediaDetail | null>(null);
  const [drawerTab, setDrawerTab] = useState<"info" | "scripts" | "ai">("info");

  // 上传任务详情：按 task_id 单对象读取的权威状态。
  // 注意 task_id 与 media_file_id **不是同一个值**（DAM 落库时 MediaFile 用自己的主键，
  // `upload_task_id` 是另一个列），且 D-04 素材投影不返回 `upload_task_id`——
  // 因此任务 id 只能在创建上传任务时取得，详情面也只能挂在创建/续传这条链上。
  const [taskState, setTaskState] = useState<DamUploadTaskDetail | null>(null);
  const [taskStateLoading, setTaskStateLoading] = useState(false);
  const [taskStateError, setTaskStateError] = useState<string | null>(null);

  /**
   * 打开抽屉：先以列表行做即时骨架，再按 id 调 **D-04 单对象读取**取最新投影。
   * 抽屉的详情数据源是这次单对象读取的结果，不是列表行内快照。
   */
  const openMediaDetail = useCallback((file: MediaFile) => {
    setSelectedFileId(file.id);
    setDrawerTab("info");
    setMediaDetail({ file, loading: true, error: null });
  }, []);

  const loadMediaDetail = useCallback(async () => {
    if (!workspaceId || !selectedFileId) return;
    setMediaDetail((current) =>
      current && current.file.id === selectedFileId ? { ...current, loading: true, error: null } : current
    );
    try {
      const media = await damService.getMedia(workspaceId, selectedFileId);
      // 单对象投影是权威值：抽屉展示它，列表行也同步为它，避免两个面相矛盾。
      const projected = mapMediaFile(media);
      setMediaDetail((current) => (current?.file.id === selectedFileId ? { file: projected, loading: false, error: null } : current));
      setFiles((current) => current.map((file) => (file.id === projected.id ? projected : file)));
    } catch (error) {
      const message = getApiErrorMessage(error, "该素材的详情暂不可读，请重试。");
      setMediaDetail((current) => (current?.file.id === selectedFileId ? { ...current, loading: false, error: message } : current));
    }
  }, [workspaceId, selectedFileId]);

  useEffect(() => {
    if (!selectedFileId) return;
    void loadMediaDetail();
  }, [selectedFileId, loadMediaDetail]);

  const selectedFile = mediaDetail?.file ?? null;

  const closeMediaDetail = useCallback(() => {
    setSelectedFileId("");
    setMediaDetail(null);
  }, []);

  // 标签面板真实事实：目录、结构化选择、AI 打标结果
  const [tagDimensions, setTagDimensions] = useState<DamTagDimension[]>([]);
  const [tagCatalogError, setTagCatalogError] = useState<string | null>(null);
  const [tagPanelBusy, setTagPanelBusy] = useState(false);
  const [tagPickerOpen, setTagPickerOpen] = useState(false);
  const [selectedTagOptionIds, setSelectedTagOptionIds] = useState<string[]>([]);
  const [cityValue, setCityValue] = useState("");
  const [tagSaveError, setTagSaveError] = useState<string | null>(null);
  const [aiTags, setAiTags] = useState<DamMediaAiTags | null>(null);
  const [aiTagsError, setAiTagsError] = useState<string | null>(null);
  const [newDimensionName, setNewDimensionName] = useState("");
  const [newOptionValue, setNewOptionValue] = useState<Record<string, string>>({});

  // 视频预览模态框（半屏 Modal 浏览器，播放后端 D-05 下发的短期访问 URL）
  const [previewVideo, setPreviewVideo] = useState<MediaPreview | null>(null);

  // 短期访问 URL 不随列表投影下发：DAM 合同只在 D-05 短期访问链路返回它，
  // 且合同要求 URL 不得写入长期字段。故打开预览时才按对象取一次。
  const openVideoPreview = useCallback(
    async (file: MediaFile) => {
      setPreviewVideo({ file, url: null, reason: null });
      if (file.availability !== "available") {
        setPreviewVideo({ file, url: null, reason: MEDIA_PREVIEW_AVAILABILITY_REASON[file.availability] });
        return;
      }
      try {
        const url = await resolveDamDownloadUrl(workspaceId, "media", file.id);
        setPreviewVideo((current) =>
          current?.file.id === file.id ? { file, url, reason: url ? null : "该素材暂无可用在线预览地址。" } : current
        );
      } catch (error) {
        const reason = getApiErrorMessage(error, "该素材的在线预览地址暂不可用，请稍后重试。");
        setPreviewVideo((current) => (current?.file.id === file.id ? { file, url: null, reason } : current));
      }
    },
    [workspaceId]
  );

  // 搜索防抖 300ms
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(search);
    }, 300);
    return () => clearTimeout(handler);
  }, [search]);

  const triggerToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2500);
  };

  const loadTagCatalog = useCallback(async () => {
    if (!workspaceId) return;
    try {
      const catalog = await damService.getTagDimensions({ workspace_id: workspaceId, page: 1, page_size: 100 });
      setTagDimensions(catalog.data);
      setTagCatalogError(null);
    } catch (error) {
      setTagDimensions([]);
      setTagCatalogError(getApiErrorMessage(error, "标签目录暂不可用，请重试。"));
    }
  }, [workspaceId]);

  const loadAiTags = useCallback(async () => {
    if (!workspaceId || !selectedFileId) return;
    setAiTagsError(null);
    try {
      setAiTags(await damService.getMediaAiTags(workspaceId, selectedFileId));
    } catch (error) {
      setAiTags(null);
      setAiTagsError(getApiErrorMessage(error, "AI 打标状态暂不可读。"));
    }
  }, [workspaceId, selectedFileId]);

  useEffect(() => {
    if (drawerTab !== "ai" || !selectedFileId) return;
    void loadTagCatalog();
    void loadAiTags();
  }, [drawerTab, selectedFileId, loadTagCatalog, loadAiTags]);

  /**
   * 按 `task_id` 复读上传任务的**真实状态**（`upload-tasks/{id}` 单对象读取）。
   * `task_id` 来自创建上传任务的返回，是这条链上唯一可靠的句柄——
   * DAM 落库时 MediaFile 用自己的主键，D-04 素材投影也不返回 `upload_task_id`。
   */
  const loadTaskState = useCallback(async (taskId: string) => {
    if (!workspaceId || !taskId) return;
    setTaskStateLoading(true);
    setTaskStateError(null);
    try {
      setTaskState(await damService.getUploadTask(workspaceId, taskId));
    } catch (error) {
      setTaskState(null);
      setTaskStateError(getApiErrorMessage(error, "该上传任务已不存在或状态不可读。"));
    } finally {
      setTaskStateLoading(false);
    }
  }, [workspaceId]);

  // 待续传上传任务的状态：只在横幅可见（`resumableUpload` 存在）时按 task_id 复读。
  const resumableTaskId = resumableUpload?.taskId || "";
  useEffect(() => {
    if (!resumableTaskId) return;
    void loadTaskState(resumableTaskId);
  }, [resumableTaskId, loadTaskState]);

  const openTagPicker = () => {
    if (!selectedFile) return;
    const manualRefs = selectedFile.tagRefs.filter((ref) => ref.source === "manual" && ref.dimension_id);
    const preselected: string[] = [];
    for (const ref of manualRefs) {
      const dimension = tagDimensions.find((item) => item.id === ref.dimension_id);
      const option = dimension?.options.find((item) => item.value === ref.value);
      if (option && !preselected.includes(option.id)) preselected.push(option.id);
    }
    setSelectedTagOptionIds(preselected);
    setCityValue("");
    setTagSaveError(null);
    setTagPickerOpen(true);
  };

  const toggleTagOption = (optionId: string) => {
    setSelectedTagOptionIds((current) =>
      current.includes(optionId) ? current.filter((id) => id !== optionId) : [...current, optionId]
    );
  };

  const applyUpdatedMedia = (updated: {
    id: string;
    custom_tags: string[];
    tags: Array<{ value: string; dimension_id: string | null; source: string }>;
  }) => {
    const tags = [...updated.custom_tags, ...updated.tags.map((tag) => tag.value)];
    const tagRefs = updated.tags.map((tag) => ({
      value: tag.value,
      dimension_id: tag.dimension_id,
      source: tag.source,
    }));
    setFiles((current) => current.map((file) => (file.id === updated.id ? { ...file, tags, tagRefs } : file)));
    setMediaDetail((current) =>
      current && current.file.id === updated.id ? { ...current, file: { ...current.file, tags, tagRefs } } : current
    );
  };

  const saveMediaTags = async () => {
    if (!selectedFile || !workspaceId) return;
    setTagPanelBusy(true);
    setTagSaveError(null);
    try {
      const updated = await damService.saveMediaTags(
        workspaceId,
        selectedFile.id,
        selectedTagOptionIds,
        cityValue.trim()
      );
      applyUpdatedMedia(updated);
      setTagPickerOpen(false);
      triggerToast("素材标签已保存。");
    } catch (error) {
      setTagSaveError(getApiErrorMessage(error, "标签保存失败，请重试。"));
    } finally {
      setTagPanelBusy(false);
    }
  };

  const retryMediaAiTags = async () => {
    if (!selectedFile || !workspaceId) return;
    setTagPanelBusy(true);
    setAiTagsError(null);
    try {
      setAiTags(await damService.retryMediaAiTags(workspaceId, selectedFile.id));
      triggerToast("已请求重新打标，等待 AI worker 处理。");
    } catch (error) {
      setAiTagsError(getApiErrorMessage(error, "重新打标请求失败，请重试。"));
    } finally {
      setTagPanelBusy(false);
    }
  };

  const createDimension = async () => {
    const name = newDimensionName.trim();
    if (!name || !workspaceId) return;
    setTagPanelBusy(true);
    setTagCatalogError(null);
    try {
      await damService.createTagDimension(workspaceId, { name });
      setNewDimensionName("");
      await loadTagCatalog();
      triggerToast("标签维度已创建。");
    } catch (error) {
      setTagCatalogError(getApiErrorMessage(error, "新增标签维度失败。"));
    } finally {
      setTagPanelBusy(false);
    }
  };

  const deleteDimension = async (dimensionId: string) => {
    if (!workspaceId) return;
    setTagPanelBusy(true);
    setTagCatalogError(null);
    try {
      await damService.deleteTagDimension(workspaceId, dimensionId);
      await loadTagCatalog();
      triggerToast("标签维度已删除。");
    } catch (error) {
      setTagCatalogError(getApiErrorMessage(error, "删除标签维度失败。"));
    } finally {
      setTagPanelBusy(false);
    }
  };

  const createOption = async (dimensionId: string) => {
    const value = (newOptionValue[dimensionId] || "").trim();
    if (!value || !workspaceId) return;
    setTagPanelBusy(true);
    setTagCatalogError(null);
    try {
      await damService.createTagOption(workspaceId, dimensionId, { value });
      setNewOptionValue((current) => ({ ...current, [dimensionId]: "" }));
      await loadTagCatalog();
      triggerToast("标签选项已创建。");
    } catch (error) {
      setTagCatalogError(getApiErrorMessage(error, "新增标签选项失败。"));
    } finally {
      setTagPanelBusy(false);
    }
  };

  const deleteOption = async (dimensionId: string, optionId: string) => {
    if (!workspaceId) return;
    setTagPanelBusy(true);
    setTagCatalogError(null);
    try {
      await damService.deleteTagOption(workspaceId, dimensionId, optionId);
      await loadTagCatalog();
      triggerToast("标签选项已删除。");
    } catch (error) {
      setTagCatalogError(getApiErrorMessage(error, "删除标签选项失败。"));
    } finally {
      setTagPanelBusy(false);
    }
  };

  const handleDownload = async (file: Pick<MediaFile, "id" | "name">) => {
    try {
      triggerToast(`正在获取 ${file.name} 的临时下载地址...`);
      // Every download resolves its endpoint through the shared decision
      // module, so `/dam`, `/dam/videos` and `/dam/audits` agree on one object.
      openDamDownload(await resolveDamDownloadUrl(workspaceId, "media", file.id));
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "下载地址获取失败，请稍后重试。"));
    }
  };

  const handleZoomImage = async (file: Pick<MediaFile, "id" | "name">) => {
    const cached = imagePreviewUrls[file.id];
    if (cached) {
      setZoomImage({ name: file.name, url: cached });
      return;
    }
    try {
      const url = await damService.getMediaPreviewUrl(workspaceId, file.id);
      setImagePreviewUrls((current) => ({ ...current, [file.id]: url }));
      setZoomImage({ name: file.name, url });
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "该图片的预览地址暂不可用，请稍后重试。"));
    }
  };

  /**
   * 文件夹归档下载：创建异步打包任务 → 轮询到终态 → 打开短期地址。
   * 后端对任意尺寸的文件夹都走 `dam-folder-worker`，没有同步 ZIP 路径。
   */
  const handleFolderDownload = async (folderName: string) => {
    if (!workspaceId) {
      triggerToast("请先选择 Workspace。");
      return;
    }
    if (folderDownloadBusy) return;
    setFolderDownloadBusy(true);
    triggerToast(`已创建「${folderName}」的打包任务，正在等待打包完成...`);
    try {
      const url = await downloadDamFolder(workspaceId, folderName, (status) => {
        if (status === "running") triggerToast(`正在打包「${folderName}」...`);
      });
      openDamDownload(url);
      triggerToast(`「${folderName}」打包完成，已开始下载。`);
    } catch (error) {
      triggerToast(getApiErrorMessage(error, DAM_FOLDER_DOWNLOAD_FAILED_MESSAGE));
    } finally {
      setFolderDownloadBusy(false);
    }
  };

  /** 批量下载：逐条走共享判定出的单对象端点，不调用后端批量端点。 */
  const toggleFileSelected = (fileId: string) => {
    setSelectedFileIds((current) => {
      const next = new Set(current);
      if (next.has(fileId)) {
        next.delete(fileId);
      } else {
        next.add(fileId);
      }
      return next;
    });
  };

  const handleBatchDownload = async () => {
    const targets = filteredFiles
      .filter((file) => selectedFileIds.has(file.id))
      .map((file) => ({ resourceType: "media" as const, id: file.id, name: file.name }));
    if (targets.length === 0) {
      triggerToast("请先勾选需要下载的素材。");
      return;
    }
    if (batchDownloadBusy) return;
    setBatchDownloadBusy(true);
    triggerToast(`正在逐个获取 ${targets.length} 个素材的下载地址...`);
    try {
      const { succeeded, failed } = await downloadDamTargetsInSequence(workspaceId, targets);
      setSelectedFileIds(new Set());
      triggerToast(
        failed === 0
          ? `已开始下载 ${succeeded} 个素材。`
          : `已开始下载 ${succeeded} 个素材，${failed} 个获取下载地址失败。`,
      );
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "批量下载未完成，请稍后重试。"));
    } finally {
      setBatchDownloadBusy(false);
    }
  };

  const handleDeleteMedia = async (file: Pick<MediaFile, "id" | "name">) => {
    try {
      await damService.deleteMedia(workspaceId, file.id);
      setFiles((current) => current.filter((item) => item.id !== file.id));
      if (selectedFile?.id === file.id) { setSelectedFileId(""); setMediaDetail(null); }
      triggerToast(`已删除素材：${file.name}`);
    } catch (error) {
      triggerToast(getApiErrorMessage(error, "素材删除失败，请重试。"));
    }
  };

  const handleUploadFile = async (file: File) => {
    if (!workspaceId) {
      triggerToast("请先选择 Workspace。");
      return;
    }
    setUploading(true);
    let policy: DamUploadTaskPolicy | null = null;
    try {
      policy = await damService.createUploadTask({
        workspace_id: workspaceId,
        filename: file.name,
        file_size: file.size,
        content_type: file.type,
        resource_type: "media",
        folder_name: currentFolder?.id || "",
      });
    } catch (error) {
      console.error("Failed to create DAM upload task", error);
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
      triggerToast("素材上传未完成，请检查权限、OSS 配置或重试。");
      return;
    }
    setResumableUpload({ taskId: policy.task_id, file });
    const completed = await runUploadTask(workspaceId, policy, file, setUploading, triggerToast, loadMedia);
    if (completed) setResumableUpload(null);
  };

  /**
   * 文件夹上传：浏览器只给出每个文件的相对路径，DAM 仍是一文件一 UploadTask。
   * 目录名进入 folder_name（支持 "父/子" 层级），文件在目录内的相对位置进入
   * relative_path；逐个直传 + confirm，最后统一刷新一次列表。
   */
  const handleUploadFolder = async (fileList: FileList) => {
    if (!workspaceId) {
      triggerToast("请先选择 Workspace。");
      return;
    }
    const files = Array.from(fileList);
    if (files.length === 0) return;
    const rootName = files[0].webkitRelativePath.split("/")[0] || "素材文件夹";
    const folderName = currentFolder ? `${currentFolder.id}/${rootName}` : rootName;
    setUploading(true);
    setUploadProgress({ done: 0, total: files.length });
    let succeeded = 0;
    let failed = 0;
    try {
      for (const [index, file] of files.entries()) {
        try {
          const policy = await damService.createUploadTask({
            workspace_id: workspaceId,
            filename: file.name,
            file_size: file.size,
            content_type: file.type,
            resource_type: "media",
            folder_name: folderName,
            relative_path: file.webkitRelativePath.split("/").slice(1).join("/"),
          });
          const form = new FormData();
          Object.entries(policy.fields).forEach(([key, value]) => form.append(key, value));
          form.append("file", file);
          const uploadResponse = await fetch(policy.upload_url, { method: "POST", body: form });
          if (!uploadResponse.ok) throw new Error(`STORAGE_UPLOAD_${uploadResponse.status}`);
          await damService.confirmUploadTask(workspaceId, policy.task_id);
          succeeded += 1;
        } catch (error) {
          console.error("Failed to upload folder file", file.name, error);
          failed += 1;
        }
        setUploadProgress({ done: index + 1, total: files.length });
      }
      await loadMedia();
      triggerToast(
        failed === 0
          ? `已上传文件夹「${rootName}」，共 ${succeeded} 个文件。`
          : `文件夹「${rootName}」上传完成 ${succeeded} 个，失败 ${failed} 个。`,
      );
    } finally {
      setUploading(false);
      setUploadProgress(null);
    }
  };

  /**
   * 已创建但未落库的上传任务可续传/重试。
   *
   * 复读任务的**真实状态**（`getUploadTask` 单对象读取），不依赖创建时返回的凭据：
   * - `pending`：`upload_url` 早已过期，重新取一份新凭据后再跑第 2、3 步；
   * - `ready`：DAM 侧已落库，直接读终态，不再重复确认；
   * - `failed` / `orphaned` / `deleted`：终态，不再重试，给出稳定业务原因。
   */
  const resumeUploadTask = async () => {
    if (!resumableUpload || !workspaceId || uploading) return;
    const { taskId, file } = resumableUpload;
    setUploading(true);
    try {
      const task = await damService.getUploadTask(workspaceId, taskId);
      if (task.status === "ready") {
        setResumableUpload(null);
        await loadMedia();
        triggerToast(`「${task.original_filename || file.name}」已完成落库。`);
        return;
      }
      if (task.status !== "pending") {
        setResumableUpload(null);
        triggerToast(`该上传任务已进入终态（${task.status}），无法续传，请重新上传。`);
        return;
      }
      // `pending` 任务的 upload_url 已过期，按 id 重新取一份新凭据后再跑直传+确认。
      const policy = await damService.createUploadTask({
        workspace_id: workspaceId,
        filename: file.name,
        file_size: file.size,
        content_type: file.type,
        resource_type: "media",
        folder_name: currentFolder?.id || "",
      });
      setResumableUpload({ taskId: policy.task_id, file });
      const completed = await runUploadTask(workspaceId, policy, file, setUploading, triggerToast, loadMedia);
      if (completed) setResumableUpload(null);
    } catch (error) {
      console.error("Failed to resume DAM upload task", error);
      triggerToast(getApiErrorMessage(error, "上传任务重试失败，请稍后重试。"));
      setUploading(false);
    }
  };

  // 文件夹导航只使用已从真实 API 返回的数据
  const handleFolderClick = (fold: Folder) => {
    setFolderHistory((prev) => [...prev, fold]);
    setCurrentFolder(fold);
  };

  // 面包屑返回上一级或根目录
  const handleBreadcrumbClick = (fold: Folder | null) => {
    if (fold === null) {
      setCurrentFolder(null);
      setFolderHistory([]);
    } else {
      const idx = folderHistory.findIndex((h) => h.id === fold.id);
      if (idx !== -1) {
        setFolderHistory(folderHistory.slice(0, idx + 1));
        setCurrentFolder(fold);
      }
    }
  };

  // 详情抽屉中：绑定与解绑脚本
  const handleToggleScriptLink = async (scriptId: string) => {
    if (!selectedFile) return;
    const script = availableScripts.find((s) => s.id === scriptId);
    const nextIds = selectedFile.scriptIds.includes(scriptId)
      ? selectedFile.scriptIds.filter((id) => id !== scriptId)
      : [...selectedFile.scriptIds, scriptId];
    try {
      const scriptIds = await damService.linkMediaScripts(workspaceId, selectedFile.id, nextIds);
      setMediaDetail((current) => (current && current.file.id === selectedFile.id ? { ...current, file: { ...current.file, scriptIds } } : current));
      setFiles((prev) => prev.map((file) => file.id === selectedFile.id ? { ...file, scriptIds } : file));
      triggerToast(script ? `${nextIds.includes(scriptId) ? "已关联" : "已解除关联"}：${script.title}` : "脚本关联已更新");
    } catch {
      triggerToast("脚本关联失败：仅支持已确认且同 Workspace 的脚本。");
    }
  };

  // 按条件过滤文件夹
  const filteredFolders = (loadedWorkspace === workspaceId && !loadError && !loading ? folders : []).filter((f) => {
    if (viewMode !== "folder") return false;
    // 如果没有进入文件夹，只显示第一级（parentId 为 null）
    if (currentFolder === null) {
      return f.parentId === null && f.name.toLowerCase().includes(debouncedSearch.toLowerCase());
    }
    // 如果已经进入文件夹，显示 parentId 等于当前文件夹 ID 的子目录
    return f.parentId === currentFolder.id && f.name.toLowerCase().includes(debouncedSearch.toLowerCase());
  });

  // 按条件过滤文件
  const filteredFiles = (loadedWorkspace === workspaceId && !loadError && !loading ? files : []).filter((file) => {
    if (viewMode === "folder" && (file.parentFolderId || null) !== (currentFolder?.id || null)) return false;
    const matchesSearch =
      file.name.toLowerCase().includes(debouncedSearch.toLowerCase()) ||
      file.tags.some((t) => t.includes(debouncedSearch));
    const matchesType = typeFilter === "all" || file.type === typeFilter;
    return matchesSearch && matchesType;
  });

  return (
    <div className="space-y-6 relative">
      {loading && <p role="status">正在读取素材…</p>}
      {loadError && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{loadError}<button onClick={() => void loadMedia()} className="ml-4 underline">重试</button></div>}
      {scriptsError && <p role="alert" className="text-sm text-red-700">{scriptsError}</p>}
      {/* Toast Alert */}
      {toast && (
        <div className="fixed top-4 right-4 z-50 px-4 py-3 bg-slate-800 text-white rounded-lg shadow-lg text-sm flex items-center gap-2">
          <FileCheck className="w-4 h-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">素材中台</h1>
          <p className="text-sm text-slate-500 mt-1 font-medium">
            上传并归档原始拍摄的照片和视频，按文件夹整理，并可关联到脚本。
          </p>
        </div>

        <div className="flex items-center gap-2">
          {/* View Mode Toggle */}
          <div className="flex border border-slate-200 rounded-lg bg-white p-0.5 shrink-0">
            <button
              onClick={() => {
                setViewMode("folder");
                setCurrentFolder(null);
                setFolderHistory([]);
              }}
              className={`p-1.5 rounded transition-colors ${
                viewMode === "folder" ? "bg-slate-100 text-blue-600" : "text-slate-400 hover:text-slate-600"
              }`}
              title="分层懒加载文件夹"
            >
              <List className="w-4 h-4" />
            </button>
            <button
              onClick={() => {
                setViewMode("grid");
                setCurrentFolder(null);
                setFolderHistory([]);
              }}
              className={`p-1.5 rounded transition-colors ${
                viewMode === "grid" ? "bg-slate-100 text-blue-600" : "text-slate-400 hover:text-slate-600"
              }`}
              title="平铺网格流"
            >
              <Grid className="w-4 h-4" />
            </button>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void handleUploadFile(file);
            }}
          />
          <input
            ref={folderInputRef}
            type="file"
            multiple
            className="hidden"
            {...({ webkitdirectory: "true", directory: "true" } as Record<string, string>)}
            onChange={(event) => {
              const files = event.target.files;
              if (files && files.length > 0) void handleUploadFolder(files);
              event.target.value = "";
            }}
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => folderInputRef.current?.click()}
            className="px-4 py-2 border border-blue-200 bg-blue-50 hover:bg-blue-100 disabled:cursor-not-allowed disabled:opacity-60 text-blue-700 text-sm font-medium rounded-lg transition-colors flex items-center gap-2 cursor-pointer"
            title="选择整个文件夹，保留文件夹名称与内部相对路径"
          >
            <FolderOpen className="w-4 h-4" />
            <span>上传文件夹</span>
          </button>
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60 text-white text-sm font-medium rounded-lg transition-colors flex items-center gap-2 cursor-pointer"
          >
            {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <UploadCloud className="w-4 h-4" />}
            <span>
              {uploading
                ? uploadProgress
                  ? `上传中 ${uploadProgress.done}/${uploadProgress.total}`
                  : "上传中..."
                : "上传素材"}
            </span>
          </button>
        </div>
      </div>

      {/* 未落库的上传任务：续传/重试前先按 id 复读任务真实状态。 */}
      {resumableUpload && (
        <div className="flex flex-col gap-2 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <span>
              「{resumableUpload.file.name}」的上传任务未完成落库。续传前会读取该任务在服务端的真实状态。
            </span>
            <span className="flex shrink-0 items-center gap-2">
              <button
                type="button"
                disabled={uploading}
                onClick={() => void resumeUploadTask()}
                className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-amber-700 disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer"
              >
                {uploading ? "续传中…" : "重试上传任务"}
              </button>
              <button
                type="button"
                disabled={uploading}
                onClick={() => setResumableUpload(null)}
                className="rounded-lg border border-amber-200 bg-white px-3 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-100 disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer"
              >
                不再重试
              </button>
            </span>
          </div>
          <div className="text-xs">
            {taskStateLoading ? (
              <span className="inline-flex items-center gap-2 text-amber-800">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                正在读取上传任务的真实状态…
              </span>
            ) : taskStateError ? (
              <span role="alert" className="text-red-700">
                {taskStateError}
                <button onClick={() => void loadTaskState(resumableUpload.taskId)} className="ml-2 underline">重试</button>
              </span>
            ) : taskState ? (
              <dl className="flex flex-wrap gap-x-4 gap-y-1 text-amber-900">
                <div className="flex items-center gap-1.5">
                  <dt className="text-amber-700">服务端任务状态</dt>
                  <dd className="font-semibold">{taskState.status}</dd>
                </div>
                <div className="flex items-center gap-1.5">
                  <dt className="text-amber-700">预期大小</dt>
                  <dd className="font-semibold">{taskState.expected_size} B</dd>
                </div>
                <div className="flex items-center gap-1.5">
                  <dt className="text-amber-700">落库素材</dt>
                  <dd className="font-semibold">{taskState.media_file_id || "尚未落库"}</dd>
                </div>
                {taskState.error_message && (
                  <div className="flex items-center gap-1.5">
                    <dt className="text-amber-700">处理说明</dt>
                    <dd className="font-semibold text-red-700">{taskState.error_message}</dd>
                  </div>
                )}
              </dl>
            ) : (
              <button
                type="button"
                disabled={uploading}
                onClick={() => void loadTaskState(resumableUpload.taskId)}
                className="underline disabled:cursor-not-allowed disabled:opacity-60"
              >
                读取该上传任务的服务端状态
              </button>
            )}
          </div>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="flex flex-nowrap gap-3 overflow-x-auto">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            placeholder="搜索素材名、标签或分类..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2.5 border border-slate-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
          />
          {search && (
            <button onClick={() => setSearch("")} className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-600">
              清除
            </button>
          )}
        </div>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="px-3 py-2.5 border border-slate-200 rounded-lg text-sm text-slate-600 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 appearance-none min-w-[120px] cursor-pointer"
        >
          <option value="all">所有格式</option>
          <option value="image">图片</option>
          <option value="video">视频</option>
          <option value="document">文档</option>
        </select>

        {/* 批量下载：逐个调用共享判定出的单对象端点，后端无批量打包能力。 */}
        <button
          type="button"
          disabled={batchDownloadBusy || selectedFileIds.size === 0}
          onClick={() => void handleBatchDownload()}
          className="px-4 py-2.5 rounded-lg border border-slate-200 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 flex items-center gap-2 shrink-0 cursor-pointer"
        >
          {batchDownloadBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
          <span>{batchDownloadBusy ? "下载中..." : `批量下载 (${selectedFileIds.size})`}</span>
        </button>
      </div>

      {/* Breadcrumb for folder view */}
      {viewMode === "folder" && (
        <div className="flex items-center gap-2 text-sm text-slate-500 font-medium bg-white px-4 py-3 rounded-lg border border-slate-100 shadow-sm select-none">
          <button onClick={() => handleBreadcrumbClick(null)} className="hover:text-blue-600 transition-colors">
            全部素材
          </button>
          {folderHistory.map((fold, idx) => (
            <span key={fold.id} className="flex items-center gap-2">
              <ChevronRight className="w-3.5 h-3.5 text-slate-300" />
              <button
                onClick={() => handleBreadcrumbClick(fold)}
                className={`transition-colors ${
                  idx === folderHistory.length - 1 ? "text-slate-800 font-bold" : "hover:text-blue-600"
                }`}
              >
                {fold.name}
              </button>
            </span>
          ))}

        </div>
      )}

      {/* ── 列表/网格流展示 ── */}

      {/* 1. 文件夹树形列表模式 */}
      {viewMode === "folder" && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm divide-y divide-slate-100">
          {/* 子文件夹渲染 */}
          {filteredFolders.map((fold) => (
            <div
              key={fold.id}
              onClick={() => handleFolderClick(fold)}
              className="flex flex-col sm:flex-row sm:items-center justify-between p-4 hover:bg-slate-50 transition-colors cursor-pointer gap-3"
            >
              <div className="flex items-center gap-3">
                <div className="p-2 bg-blue-50 border border-blue-100 rounded-lg text-blue-600 shrink-0">
                  <FolderOpen className="w-5 h-5 fill-current" />
                </div>
                <div>
                  <h3 className="font-bold text-slate-800 text-sm">{fold.name}</h3>
                  <div className="text-xs text-slate-400 mt-1 flex items-center gap-3">
                    <span>{fold.fileCount} 个文件</span>
                    <span>•</span>
                    <span>共 {fold.totalSize}</span>
                    {fold.associatedScriptTitle && (
                      <>
                        <span>•</span>
                        <span className="text-blue-600 font-semibold">{fold.associatedScriptTitle}</span>
                      </>
                    )}
                  </div>
                </div>
              </div>
              <button
                type="button"
                disabled={folderDownloadBusy}
                onClick={(event) => {
                  event.stopPropagation();
                  void handleFolderDownload(fold.id);
                }}
                className="shrink-0 flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer"
                title={`打包下载文件夹 ${fold.name}`}
              >
                {folderDownloadBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
                <span>{folderDownloadBusy ? "打包中..." : "下载整个文件夹"}</span>
              </button>
            </div>
          ))}

          {/* 若处于某个文件夹内，也把属于它的文件呈现在下方 */}
          {filteredFiles.length > 0 && (
            <div className="p-4 bg-slate-50/30">
              <h4 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">文件素材 ({filteredFiles.length})</h4>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {filteredFiles.map((file) => (
                  <FileCard
                    key={file.id}
                    file={file}
                    selected={selectedFileIds.has(file.id)}
                    previewUrl={imagePreviewUrls[file.id]}
                    onToggleSelected={() => toggleFileSelected(file.id)}
                    onOpenDetail={() => openMediaDetail(file)}
                    onPreviewVideo={() => void openVideoPreview(file)}
                    onZoomImage={() => void handleZoomImage(file)}
                    onDownload={() => handleDownload(file)}
                    onDelete={() => void handleDeleteMedia(file)}
                  />
                ))}
              </div>
            </div>
          )}

          {!loading && !loadError && filteredFolders.length === 0 && filteredFiles.length === 0 && (
            <div className="p-12 text-center text-slate-400 text-sm">该目录暂空，支持继续点进其他子文件夹</div>
          )}
        </div>
      )}

      {/* 2. 平铺网格流 */}
      {viewMode === "grid" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {loading || loadError ? null : filteredFiles.length === 0 ? (
            <div className="col-span-full bg-white border border-slate-200 rounded-xl p-12 text-center text-slate-400 text-sm">
              暂无匹配的素材文件
            </div>
          ) : (
            filteredFiles.map((file) => (
              <FileCard
                key={file.id}
                file={file}
                selected={selectedFileIds.has(file.id)}
                previewUrl={imagePreviewUrls[file.id]}
                onToggleSelected={() => toggleFileSelected(file.id)}
                onOpenDetail={() => openMediaDetail(file)}
                onPreviewVideo={() => void openVideoPreview(file)}
                onZoomImage={() => void handleZoomImage(file)}
                onDownload={() => handleDownload(file)}
                onDelete={() => void handleDeleteMedia(file)}
              />
            ))
          )}
        </div>
      )}

      {/* ── 详情抽屉 Drawer (独立 Tab 标签页管理关联关系) ── */}
      {selectedFile && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/35 select-none" onClick={closeMediaDetail}>
          <div
            className="w-full max-w-lg bg-white h-full shadow-2xl flex flex-col p-6 animate-slide-in relative select-text"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Drawer Header */}
            <div className="flex items-center justify-between border-b pb-4">
              <div className="space-y-1">
                <h3 className="text-base font-bold text-slate-900 truncate max-w-sm" title={selectedFile.name}>
                  {selectedFile.name}
                </h3>
                <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded uppercase font-semibold">
                  {selectedFile.type === "image" ? "图片素材" : selectedFile.type === "video" ? "视频成片" : "文档附件"}
                </span>
              </div>
              <button onClick={closeMediaDetail} className="p-1 hover:bg-slate-100 rounded-full text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* 单对象读取状态：抽屉详情由 D-04 单对象读取驱动，不用列表行内快照冒充详情。 */}
            {mediaDetail?.loading && (
              <p role="status" className="mt-3 flex items-center gap-2 text-xs text-slate-400">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>正在读取该素材的最新投影…</span>
              </p>
            )}
            {mediaDetail?.error && (
              <p role="alert" className="mt-3 text-xs text-red-600">
                {mediaDetail.error}
                <button onClick={() => void loadMediaDetail()} className="ml-2 underline">重试</button>
              </p>
            )}

            {/* Tab Navs */}
            <div className="flex border-b border-slate-200 mt-4">
              {[
                { id: "info", name: "基本属性", icon: Info },
                { id: "scripts", name: "关联的拍摄脚本", icon: LinkIcon },
                { id: "ai", name: "AI 智能打标", icon: Tag },
              ].map((tab) => {
                const Icon = tab.icon;
                const isSelected = drawerTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    onClick={() => setDrawerTab(tab.id as "info" | "scripts" | "ai")}
                    className={`flex-1 py-2.5 border-b-2 text-xs font-bold transition-all flex items-center justify-center gap-1.5 cursor-pointer ${
                      isSelected
                        ? "border-blue-600 text-blue-600"
                        : "border-transparent text-slate-400 hover:text-slate-600"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span>{tab.name}</span>
                  </button>
                );
              })}
            </div>

            {/* Tab Contents */}
            <div className="flex-1 overflow-y-auto py-4 space-y-4 text-left">
              {drawerTab === "info" && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-4 bg-slate-50/50 p-4 rounded-xl border border-slate-100 text-xs">
                    <div>
                      <span className="text-slate-400">文件大小</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedFile.size}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">上传日期</span>
                      <p className="font-semibold text-slate-800 mt-0.5">{selectedFile.uploadedAt}</p>
                    </div>
                    <div>
                      <span className="text-slate-400">资源版本</span>
                      <p className="font-semibold text-slate-800 mt-0.5">
                        {selectedFile.resourceVersion === undefined ? "读取中…" : `v${selectedFile.resourceVersion}`}
                      </p>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">素材描述与备注</span>
                    <p className="text-sm text-slate-600 leading-relaxed bg-white border p-3 rounded-lg min-h-[80px]">
                      {selectedFile.note || "暂无备注。"}
                    </p>
                  </div>
                </div>
              )}

              {drawerTab === "scripts" && (
                <div className="space-y-3">
                  <p className="text-xs text-slate-400 leading-normal">
                    可在详情中绑定或解除与当前企业已发布拍摄脚本的关联。
                  </p>
                  <div className="space-y-2">
                    {availableScripts.length === 0 && (
                      <p className="rounded-lg border border-dashed border-slate-200 px-3 py-6 text-center text-sm text-slate-400">
                        暂无关联的拍摄脚本
                      </p>
                    )}
                    {availableScripts.map((script) => {
                      // 如果 file.parentFolderId 匹配了脚本，代表已关联
                      const isLinked = selectedFile.scriptIds.includes(script.id);
                      return (
                        <div
                          key={script.id}
                          className={`p-3 rounded-xl border flex items-center justify-between text-xs transition-all ${
                            isLinked
                              ? "bg-blue-50/50 border-blue-200 text-blue-700"
                              : "bg-white border-slate-200 text-slate-700"
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                            <span className="font-medium">{script.title}</span>
                          </div>
                          <button
                            onClick={() => handleToggleScriptLink(script.id)}
                            className={`px-3 py-1 rounded-lg text-[10px] font-bold border transition-colors cursor-pointer ${
                              isLinked
                                ? "bg-blue-100 hover:bg-blue-200 border-blue-300 text-blue-800"
                                : "bg-white hover:bg-slate-50 border-slate-200 text-slate-600"
                            }`}
                          >
                            {isLinked ? "解除关联" : "建立关联"}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {drawerTab === "ai" && (
                <div className="space-y-4">
                  <div>
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">AI 智能打标</span>
                    <p className="text-xs text-slate-500 mt-2 leading-relaxed">
                      AI 标签由 DAM worker 持久化；人工标签由你在此选择并保存，保存时会替换全部人工标签并保留 AI 标签。
                    </p>
                  </div>

                  {/* 素材标签库 + 人工标签写入 */}
                  <div>
                    <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block mb-2">素材标签库</span>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedFile.tags.length === 0 && (
                        <span className="text-xs text-slate-400">暂无已持久化的 AI/人工标签。</span>
                      )}
                      {selectedFile.tags.map((tag) => (
                        <span key={tag} className="text-xs bg-slate-100 text-slate-700 px-2.5 py-1 rounded-lg flex items-center gap-1">
                          <Tag className="w-3 h-3 text-slate-400" />
                          <span>{tag}</span>
                        </span>
                      ))}
                      <button
                        onClick={() => (tagPickerOpen ? setTagPickerOpen(false) : openTagPicker())}
                        disabled={tagPanelBusy || tagDimensions.length === 0}
                        className="text-xs border border-dashed border-slate-300 hover:border-slate-400 text-slate-500 hover:text-slate-700 px-2 py-1 rounded-lg flex items-center gap-1 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                      >
                        <Plus className="w-3 h-3" />
                        <span>{tagPickerOpen ? "收起标签选择" : "添加标签"}</span>
                      </button>
                    </div>

                    {tagPickerOpen && (
                      <div className="mt-3 space-y-3 rounded-xl border border-slate-200 bg-slate-50/60 p-3">
                        {tagDimensions.map((dimension) => (
                          <div key={dimension.id}>
                            <span className="text-[11px] font-bold text-slate-500">{dimension.name}</span>
                            <div className="mt-1.5 flex flex-wrap gap-1.5">
                              {dimension.options.length === 0 && (
                                <span className="text-[11px] text-slate-400">该维度暂无选项。</span>
                              )}
                              {dimension.options.map((option) => {
                                const checked = selectedTagOptionIds.includes(option.id);
                                return (
                                  <button
                                    key={option.id}
                                    onClick={() => toggleTagOption(option.id)}
                                    className={`text-xs px-2.5 py-1 rounded-lg border transition-colors cursor-pointer ${
                                      checked
                                        ? "border-blue-300 bg-blue-50 text-blue-700"
                                        : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                                    }`}
                                  >
                                    {option.value}
                                  </button>
                                );
                              })}
                            </div>
                          </div>
                        ))}

                        <div>
                          <label className="text-[11px] font-bold text-slate-500" htmlFor="dam-tag-city">
                            城市（写入地域维度，可留空）
                          </label>
                          <input
                            id="dam-tag-city"
                            value={cityValue}
                            onChange={(event) => setCityValue(event.target.value)}
                            placeholder="如：上海"
                            className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
                          />
                        </div>

                        {tagSaveError && (
                          <p role="alert" className="text-xs text-red-600">{tagSaveError}</p>
                        )}

                        <div className="flex justify-end gap-2">
                          <button
                            onClick={() => setTagPickerOpen(false)}
                            disabled={tagPanelBusy}
                            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-600 hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
                          >
                            取消
                          </button>
                          <button
                            onClick={() => void saveMediaTags()}
                            disabled={tagPanelBusy || (selectedTagOptionIds.length === 0 && !cityValue.trim())}
                            className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                          >
                            {tagPanelBusy ? "正在保存" : "保存标签"}
                          </button>
                        </div>
                      </div>
                    )}

                    {tagCatalogError && (
                      <p role="alert" className="mt-2 text-xs text-red-600">
                        {tagCatalogError}
                        <button onClick={() => void loadTagCatalog()} className="ml-2 underline">重试</button>
                      </p>
                    )}
                  </div>

                  {/* AI 打标状态与重跑 */}
                  <div className="rounded-xl border border-slate-200 p-3">
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">AI 打标状态</span>
                      <button
                        onClick={() => void retryMediaAiTags()}
                        disabled={tagPanelBusy || aiTags?.status === "running"}
                        className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                      >
                        重新打标
                      </button>
                    </div>
                    {aiTagsError ? (
                      <p role="alert" className="mt-2 text-xs text-red-600">
                        {aiTagsError}
                        <button onClick={() => void loadAiTags()} className="ml-2 underline">重试</button>
                      </p>
                    ) : aiTags ? (
                      <dl className="mt-2 space-y-1 text-xs text-slate-600">
                        <div className="flex items-center gap-2">
                          <dt className="text-slate-400">状态</dt>
                          <dd className="font-semibold text-slate-800">{aiTagStatusLabel(aiTags.status)}</dd>
                        </div>
                        <div className="flex items-center gap-2">
                          <dt className="text-slate-400">尝试次数</dt>
                          <dd className="font-semibold text-slate-800">{aiTags.attempts}</dd>
                        </div>
                        {aiTags.error && (
                          <div className="flex items-start gap-2">
                            <dt className="text-slate-400">失败原因</dt>
                            <dd className="font-semibold text-red-600 break-all">{aiTags.error}</dd>
                          </div>
                        )}
                      </dl>
                    ) : (
                      <p className="mt-2 text-xs text-slate-400">正在读取打标状态…</p>
                    )}
                  </div>

                  {/* 标签目录维护 */}
                  <details className="rounded-xl border border-slate-200 p-3">
                    <summary className="cursor-pointer text-xs font-bold text-slate-400 uppercase tracking-wider">
                      标签目录维护
                    </summary>
                    <div className="mt-3 space-y-3">
                      {tagDimensions.map((dimension) => (
                        <div key={dimension.id} className="rounded-lg border border-slate-100 p-2">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-slate-700">
                              {dimension.name}
                              {dimension.is_system && <span className="ml-1 text-[10px] text-slate-400">系统维度</span>}
                            </span>
                            <button
                              onClick={() => void deleteDimension(dimension.id)}
                              disabled={tagPanelBusy}
                              className="text-[11px] text-red-600 hover:underline disabled:opacity-50 cursor-pointer"
                            >
                              删除维度
                            </button>
                          </div>
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {dimension.options.map((option) => (
                              <span
                                key={option.id}
                                className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600"
                              >
                                {option.value}
                                <button
                                  onClick={() => void deleteOption(dimension.id, option.id)}
                                  disabled={tagPanelBusy}
                                  aria-label={`删除选项 ${option.value}`}
                                  className="text-slate-400 hover:text-red-600 disabled:opacity-50 cursor-pointer"
                                >
                                  ×
                                </button>
                              </span>
                            ))}
                          </div>
                          <div className="mt-2 flex gap-2">
                            <input
                              value={newOptionValue[dimension.id] || ""}
                              onChange={(event) =>
                                setNewOptionValue((current) => ({ ...current, [dimension.id]: event.target.value }))
                              }
                              placeholder="新增选项"
                              className="flex-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs outline-none focus:border-blue-500"
                            />
                            <button
                              onClick={() => void createOption(dimension.id)}
                              disabled={tagPanelBusy || !(newOptionValue[dimension.id] || "").trim()}
                              className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                            >
                              添加选项
                            </button>
                          </div>
                        </div>
                      ))}

                      <div className="flex gap-2">
                        <input
                          value={newDimensionName}
                          onChange={(event) => setNewDimensionName(event.target.value)}
                          placeholder="新增维度名称"
                          className="flex-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs outline-none focus:border-blue-500"
                        />
                        <button
                          onClick={() => void createDimension()}
                          disabled={tagPanelBusy || !newDimensionName.trim()}
                          className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                        >
                          新增维度
                        </button>
                      </div>
                    </div>
                  </details>
                </div>
              )}
            </div>

            {/* Drawer Footer */}
            <div className="border-t pt-4 flex gap-2">
              <button
                onClick={() => handleDownload(selectedFile)}
                className="flex-1 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <Download className="w-4 h-4" />
                <span>下载到本地</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── 视频预览模态框（半屏 Modal 浏览器）：播放后端短期访问 URL ── */}
      {previewVideo && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4"
          onClick={() => setPreviewVideo(null)}
        >
          <div
            className="bg-white rounded-xl shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Header */}
            <div className="flex items-center justify-between p-4 border-b border-slate-100 bg-slate-50">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-blue-600" />
                <span className="font-bold text-sm text-slate-800 truncate max-w-md" title={previewVideo.file.name}>{previewVideo.file.name}</span>
              </div>
              <button onClick={() => setPreviewVideo(null)} className="text-slate-400 hover:text-slate-600 p-1 hover:bg-slate-200/50 rounded-full">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Content：真实播放器或稳定的业务原因 */}
            <div className="bg-slate-900 aspect-video flex flex-col items-center justify-center p-6 text-center text-white relative">
              {previewVideo.url ? (
                <video
                  src={previewVideo.url}
                  controls
                  playsInline
                  preload="metadata"
                  className="w-full h-full object-contain bg-black"
                >
                  当前浏览器不支持内联视频播放，可下载后本地查看。
                </video>
              ) : (
                <div className="z-10 space-y-4 max-w-md">
                  <div className="w-16 h-16 rounded-full bg-white/20 border border-white/30 flex items-center justify-center mx-auto text-white shadow-lg backdrop-blur-xs select-none">
                    <Loader2 className="w-6 h-6 animate-pulse" />
                  </div>
                  <div className="space-y-1.5">
                    <h4 className="font-bold text-base">在线预览暂不可用</h4>
                    <p className="text-xs text-slate-300 leading-relaxed">
                      {previewVideo.reason ?? "正在获取该素材的在线预览地址…"}
                    </p>
                  </div>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-100 flex justify-end gap-2 bg-slate-50">
              <button
                onClick={() => {
                  void handleDownload(previewVideo.file);
                  setPreviewVideo(null);
                }}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-lg transition-colors flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>下载素材</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── 图片原图查看器：双击缩略图或点眼睛打开，背景/关闭按钮退出 ── */}
      {zoomImage && (
        <div
          className="fixed inset-0 z-[60] flex items-center justify-center bg-black/85 p-4"
          onClick={() => setZoomImage(null)}
          role="dialog"
          aria-label="查看原图"
        >
          <div className="relative flex h-full w-full items-center justify-center" onClick={(e) => e.stopPropagation()}>
            {/* eslint-disable-next-line @next/next/no-img-element -- DAM preview URLs are short-lived signed object URLs. */}
            <img
              src={zoomImage.url}
              alt={zoomImage.name}
              className="max-h-[92vh] max-w-[94vw] object-contain"
            />
            <div className="absolute left-1/2 top-4 flex -translate-x-1/2 items-center gap-3 rounded-full bg-black/60 px-4 py-2 text-xs text-white">
              <span className="max-w-[70vw] truncate" title={zoomImage.name}>{zoomImage.name}</span>
              <span className="text-slate-300">点击背景关闭</span>
            </div>
            <button
              type="button"
              onClick={() => setZoomImage(null)}
              className="absolute right-4 top-4 rounded-full bg-black/60 p-2 text-white hover:bg-black/80"
              aria-label="关闭原图"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// 独立的 FileCard 组件
function FileCard({
  file,
  selected,
  previewUrl,
  onToggleSelected,
  onOpenDetail,
  onPreviewVideo,
  onZoomImage,
  onDownload,
  onDelete,
}: {
  file: MediaFile;
  selected: boolean;
  previewUrl?: string;
  onToggleSelected: () => void;
  onOpenDetail: () => void;
  onPreviewVideo: () => void;
  onZoomImage: () => void;
  onDownload: () => void;
  onDelete: () => void;
}) {
  return (
    <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm flex flex-col group select-none">
      {/* File Thumbnail */}
      <div className="aspect-video bg-slate-100 border-b border-slate-100 flex items-center justify-center relative overflow-hidden shrink-0">
        {previewUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- DAM preview URLs are short-lived signed object URLs.
          <img
            src={previewUrl}
            alt=""
            className="h-full w-full cursor-zoom-in object-cover"
            title="双击查看原图"
            onDoubleClick={onZoomImage}
          />
        ) : file.type === "video" ? (
          <div className="absolute inset-0 bg-black/10 flex items-center justify-center">
            <div className="w-10 h-10 rounded-full bg-white/95 flex items-center justify-center shadow-lg text-slate-800">
              <PlayCircle className="w-5 h-5 text-slate-800 ml-0.5 fill-current" />
            </div>
          </div>
        ) : (
          <FolderOpen className="w-10 h-10 text-slate-300" />
        )}
        <span className="absolute top-2 left-2 text-[10px] uppercase font-bold px-2 py-0.5 bg-black/60 text-white rounded">
          {file.type === "image" ? "图片" : file.type === "video" ? "视频" : "文档"}
        </span>
        {/* 批量下载选择框：只决定下载范围，不改变任何服务端状态。 */}
        <label
          className="absolute top-2 right-2 flex h-5 w-5 items-center justify-center rounded bg-white/90 shadow-sm cursor-pointer"
          title={`选择 ${file.name} 进行批量下载`}
          onClick={(event) => event.stopPropagation()}
        >
          <input
            type="checkbox"
            checked={selected}
            onChange={onToggleSelected}
            aria-label={`选择 ${file.name} 进行批量下载`}
            className="h-3.5 w-3.5 cursor-pointer accent-blue-600"
          />
        </label>
      </div>

      {/* Content */}
      <div className="p-4 flex-1 flex flex-col justify-between text-left">
        <div>
          <h3 className="font-bold text-slate-800 text-sm truncate" title={file.name}>
            {file.name}
          </h3>
          <div className="text-[10px] text-slate-400 mt-1.5 flex items-center justify-between font-medium">
            <span>大小: {file.size}</span>
          </div>

          {/* Tags */}
          <div className="flex flex-wrap gap-1 mt-3">
            {file.tags.map((tag) => (
              <span key={tag} className="text-[9px] bg-slate-100 text-slate-500 px-1.5 py-0.5 rounded-lg flex items-center gap-0.5 font-bold">
                <Tag className="w-2.5 h-2.5 text-slate-400" />
                <span>{tag}</span>
              </span>
            ))}
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center justify-end gap-2 pt-4 mt-4 border-t border-slate-50">
          <button
            onClick={onOpenDetail}
            className="p-1.5 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
            title="查看属性与关联脚本"
          >
            <Info className="w-4 h-4" />
          </button>
          {file.type === "image" && (
            <button
              onClick={onZoomImage}
              className="p-1.5 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
              title="查看原图"
            >
              <Eye className="w-4 h-4" />
            </button>
          )}
          {file.type === "video" && (
            <button
              onClick={onPreviewVideo}
              disabled={file.availability !== "available"}
              className="p-1.5 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              title={
                file.availability === "available"
                  ? "在线预览视频"
                  : MEDIA_PREVIEW_AVAILABILITY_REASON[file.availability]
              }
            >
              <Eye className="w-4 h-4" />
            </button>
          )}
          <button
            onClick={onDownload}
            className="p-1.5 hover:bg-slate-100 rounded text-slate-400 hover:text-slate-600 transition-colors cursor-pointer"
            title="下载素材"
          >
            <Download className="w-4 h-4" />
          </button>
          <button
            onClick={() => {
              if (confirm(`确定要删除素材 ${file.name} 吗？`)) {
                onDelete();
              }
            }}
            className="p-1.5 hover:bg-red-50 rounded text-slate-400 hover:text-red-600 transition-colors cursor-pointer"
            title="删除"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
