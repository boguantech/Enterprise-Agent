/**
 * The single shared decision point for every DAM download action.
 *
 * The same business object is reachable from `/dam`, `/dam/videos` and
 * `/dam/audits`, but DAM keeps media files and finished videos in two tables
 * behind two different download endpoints. If each page decided for itself
 * which endpoint to call, one object would resolve to different endpoints (and
 * therefore different results) depending on where it was clicked. Single-object
 * download, batch download and the folder archive entry all resolve through
 * this module.
 */
import { damService } from "@/lib/api/dam";

/** DAM resource types that own a downloadable file. */
export type DamDownloadResourceType = "media" | "finished_video";

/** Which storage family the file lives in, which is what picks the endpoint. */
export type DamDownloadResourceKind = "media" | "video";

export type DamDownloadTarget = {
  /** DAM resource type (`media` / `finished_video`), not a file MIME type. */
  resourceType: string;
  id: string;
  name?: string;
};

const RESOURCE_TYPE_TO_KIND: Record<DamDownloadResourceType, DamDownloadResourceKind> = {
  media: "media",
  finished_video: "video",
};

/**
 * Map a DAM resource type to its download family.
 *
 * Returns `null` for review targets without a file payload (script,
 * proposal); callers must surface a stable reason instead of guessing an
 * endpoint.
 */
export function resolveDamDownloadKind(resourceType: string): DamDownloadResourceKind | null {
  return RESOURCE_TYPE_TO_KIND[resourceType as DamDownloadResourceType] ?? null;
}

/** The Content proxy path each family is served from. */
export function resolveDamDownloadEndpoint(kind: DamDownloadResourceKind, id: string): string {
  return kind === "video"
    ? `/api/v1/dam-proxy/videos/${id}/download`
    : `/api/v1/dam-proxy/media/${id}/download`;
}

/** Resolve the short-lived download URL for one object through the signed proxy. */
export async function resolveDamDownloadUrl(
  workspaceId: string,
  resourceType: string,
  id: string,
): Promise<string> {
  const kind = resolveDamDownloadKind(resourceType);
  if (!kind) {
    throw new Error("DAM_DOWNLOAD_UNSUPPORTED_RESOURCE_TYPE");
  }
  return kind === "video"
    ? damService.getVideoDownloadUrl(workspaceId, id)
    : damService.getMediaDownloadUrl(workspaceId, id);
}

export function openDamDownload(url: string): void {
  window.open(url, "_blank", "noopener,noreferrer");
}

export type DamBatchDownloadOutcome = {
  succeeded: number;
  failed: number;
};

/**
 * Batch download by calling the single-object endpoint once per selected
 * object. DAM has no batch packaging backend (`batch-download-link` stays a
 * deliberate 503), and routing every object through the shared resolver keeps
 * batch and single-object results identical.
 */
export async function downloadDamTargetsInSequence(
  workspaceId: string,
  targets: DamDownloadTarget[],
  onProgress?: (done: number, target: DamDownloadTarget) => void,
): Promise<DamBatchDownloadOutcome> {
  let succeeded = 0;
  let failed = 0;
  for (const target of targets) {
    try {
      openDamDownload(await resolveDamDownloadUrl(workspaceId, target.resourceType, target.id));
      succeeded += 1;
    } catch {
      failed += 1;
    }
    onProgress?.(succeeded + failed, target);
  }
  return { succeeded, failed };
}

/** Worker poll cadence; matches the `dam-folder-worker` lease renewal window. */
export const DAM_FOLDER_DOWNLOAD_POLL_INTERVAL_MS = 5000;
/** Upper bound so a stuck task surfaces a reason instead of polling forever. */
export const DAM_FOLDER_DOWNLOAD_POLL_TIMEOUT_MS = 10 * 60 * 1000;

/**
 * Stable business message for a folder archive download that did not reach a
 * usable URL. Thrown as a plain ``Error`` so the page's ``getApiErrorMessage``
 * passes it through verbatim (it is not an axios error).
 */
export const DAM_FOLDER_DOWNLOAD_FAILED_MESSAGE = "文件夹打包失败，请稍后重试或联系管理员。";
export const DAM_FOLDER_DOWNLOAD_TIMEOUT_MESSAGE = "文件夹打包超时，请稍后重试。";
export const DAM_FOLDER_DOWNLOAD_EXPIRED_MESSAGE = "文件夹打包结果已过期，请重新发起下载。";
export const DAM_FOLDER_DOWNLOAD_NO_URL_MESSAGE = "文件夹打包已完成，但未返回可用的下载地址。";

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

/**
 * Folder archive download: enqueue the task, then poll to a terminal state.
 *
 * DAM builds the ZIP asynchronously (`folder_download_tasks` +
 * `dam-folder-worker`) for every folder size, so the browser never waits on a
 * synchronous archive. Resolves with the short-lived URL on `done`; every
 * other terminal state throws a stable business message.
 */
export async function downloadDamFolder(
  workspaceId: string,
  folderName: string,
  onStatus?: (status: string, filename: string) => void,
): Promise<string> {
  const created = await damService.createFolderDownload(workspaceId, folderName);
  const taskId = created.task_id;
  if (!taskId) {
    throw new Error(DAM_FOLDER_DOWNLOAD_NO_URL_MESSAGE);
  }
  onStatus?.(created.status || "pending", created.filename || `${folderName}.zip`);

  const deadline = Date.now() + DAM_FOLDER_DOWNLOAD_POLL_TIMEOUT_MS;
  for (;;) {
    const task = await damService.getFolderDownloadTask(workspaceId, taskId);
    if (task.status === "done") {
      if (!task.download_url) {
        throw new Error(DAM_FOLDER_DOWNLOAD_NO_URL_MESSAGE);
      }
      return task.download_url;
    }
    if (task.status === "failed") {
      throw new Error(task.error_message || DAM_FOLDER_DOWNLOAD_FAILED_MESSAGE);
    }
    if (task.status === "expired") {
      throw new Error(DAM_FOLDER_DOWNLOAD_EXPIRED_MESSAGE);
    }
    onStatus?.(task.status, task.filename || `${folderName}.zip`);
    if (Date.now() >= deadline) {
      throw new Error(DAM_FOLDER_DOWNLOAD_TIMEOUT_MESSAGE);
    }
    await sleep(DAM_FOLDER_DOWNLOAD_POLL_INTERVAL_MS);
  }
}
