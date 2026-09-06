from __future__ import annotations

import hashlib
import hmac
import json
import os
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import text

from app.config import settings


class BrowserRuntimeError(RuntimeError):
    pass


async def acquire_account_task_lock(session: Any, account: Any) -> None:
    if not hasattr(session, "execute"):
        return
    key = (
        f"content.platform-account:{getattr(account, 'workspace_id', '')}:"
        f"{getattr(account, 'platform', '')}:{getattr(account, 'id', '')}"
    )
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:account_key))"),
        {"account_key": key},
    )


def account_profile_ref(account: Any) -> str:
    workspace_id = str(getattr(account, "workspace_id", "")).strip()
    platform = str(getattr(account, "platform", "")).strip()
    account_id = str(getattr(account, "id", "")).strip()
    if not workspace_id or not platform or not account_id:
        raise BrowserRuntimeError("平台账号信息不完整，无法准备登录环境")
    return str(Path(settings.CONTENT_EXECUTOR_PROFILE_ROOT) / workspace_id / platform / account_id)


def ensure_profile_writable(profile_ref: str) -> Path:
    profile = Path(profile_ref)
    try:
        profile.mkdir(parents=True, exist_ok=True)
        probe = profile / ".content-profile-write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
    except OSError as exc:
        raise BrowserRuntimeError("平台账号持久登录态不可写，请检查存储配置") from exc
    return profile


def read_worker_runtime_readiness(*, max_age_seconds: int = 20) -> dict[str, Any]:
    path = Path(settings.CONTENT_BROWSER_RUNTIME_READINESS_FILE)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        checked_at = float(value.get("checked_at") or 0)
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return {}
    if not isinstance(value, dict) or checked_at <= 0 or time.time() - checked_at > max(5, max_age_seconds):
        return {}
    return value


def worker_runtime_identity_ready(readiness: dict[str, Any]) -> bool:
    worker_id = str(readiness.get("worker_id") or "").strip()
    worker_instance_id = str(readiness.get("worker_instance_id") or "").strip()
    return worker_id.startswith("content-worker-browser") and bool(worker_instance_id)


def novnc_assets_ready() -> bool:
    url = f"{settings.CONTENT_BROWSER_NOVNC_ASSET_URL.rstrip('/')}/core/rfb.js"
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            response.read()
            return 200 <= int(response.status) < 300
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False


def browser_account_runtime_status() -> tuple[bool, str | None]:
    if not settings.CONTENT_BROWSER_RUNTIME_ENABLED:
        return False, "云端浏览器服务未启用"
    readiness = read_worker_runtime_readiness()
    if readiness.get("worker_ready") is not True or not worker_runtime_identity_ready(readiness):
        return False, "云端浏览器 worker 未运行当前版本"
    for key, message in (
        ("opencli_ready", "OpenCLI 未就绪"),
        ("chromium_ready", "Chromium 未就绪"),
        ("xvfb_ready", "浏览器显示服务未就绪"),
        ("x11vnc_ready", "浏览器会话服务未就绪"),
        ("profile_root_writable", "持久登录态存储不可写"),
    ):
        if readiness.get(key) is not True:
            return False, message
    if not settings.CONTENT_BROWSER_GATEWAY_ENABLED:
        return False, "安全登录网关未启用"
    if not novnc_assets_ready():
        return False, "云端登录界面资源未就绪"
    try:
        ensure_profile_writable(settings.CONTENT_EXECUTOR_PROFILE_ROOT)
    except BrowserRuntimeError as exc:
        return False, str(exc)
    return True, None


def _session_file(profile: Path) -> Path:
    return profile / ".content-browser-session.json"


def _read_session(profile: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(_session_file(profile).read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _write_session(profile: Path, value: dict[str, Any]) -> None:
    tmp = _session_file(profile).with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    tmp.replace(_session_file(profile))


def _interactive_lease_active(session: dict[str, Any], *, now: float | None = None) -> bool:
    expires_at = float(session.get("interactive_expires_at") or 0)
    return bool(session.get("interactive_task_run_id") and expires_at > (now or time.time()))


def mark_browser_session_interactive(profile_ref: str, *, task_run_id: str, expires_at: float) -> None:
    profile = ensure_profile_writable(profile_ref)
    root = Path(settings.CONTENT_EXECUTOR_PROFILE_ROOT)
    with _slot_allocation_lock(root):
        session = _read_session(profile)
        if not session:
            raise BrowserRuntimeError("云端浏览器会话不存在，请重新准备登录入口")
        session["interactive_task_run_id"] = task_run_id
        session["interactive_expires_at"] = expires_at
        _write_session(profile, session)


def clear_browser_session_interactive(profile_ref: str, *, task_run_id: str) -> None:
    profile = Path(profile_ref)
    root = Path(settings.CONTENT_EXECUTOR_PROFILE_ROOT)
    with _slot_allocation_lock(root):
        session = _read_session(profile)
        if not session or str(session.get("interactive_task_run_id") or "") != task_run_id:
            return
        session.pop("interactive_task_run_id", None)
        session.pop("interactive_expires_at", None)
        _write_session(profile, session)


def _pid_alive(pid: Any) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _devtools_ready(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1.5) as response:
            return 200 <= int(response.status) < 300
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False


def _remote_tcp_ready(host: str, port: int) -> bool:
    if not host or port <= 0:
        return False
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError:
        return False


def _remote_devtools_ready(host: str, port: int, *, devtools_port: int) -> bool:
    if not host or port <= 0 or devtools_port <= 0:
        return False
    try:
        request = urllib.request.Request(
            f"http://{host}:{port}/json/version",
            headers={"Host": f"127.0.0.1:{devtools_port}"},
        )
        with urllib.request.urlopen(request, timeout=1.5) as response:
            return 200 <= int(response.status) < 300
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False


def _session_runtime_ready(session: dict[str, Any], heartbeat: dict[str, Any]) -> bool:
    if session.get("revoked_at"):
        return False
    if not heartbeat or heartbeat.get("worker_ready") is not True:
        return False
    session_worker = str(session.get("worker_instance_id") or "").strip()
    heartbeat_worker = str(heartbeat.get("worker_instance_id") or "").strip()
    if not session_worker or not heartbeat_worker or session_worker != heartbeat_worker:
        return False
    cdp_port = int(session.get("cdp_port") or 0)
    cdp_relay_port = int(session.get("cdp_relay_port") or 0)
    vnc_port = int(session.get("vnc_port") or 0)
    if _processes_alive(session) and _devtools_ready(cdp_port):
        return True
    worker_host = str(settings.CONTENT_BROWSER_WORKER_HOST or "").strip()
    return _remote_tcp_ready(worker_host, vnc_port) and _remote_devtools_ready(
        worker_host,
        cdp_relay_port,
        devtools_port=cdp_port,
    )


def _processes_alive(session: dict[str, Any]) -> bool:
    return all(
        _pid_alive(session.get(key))
        for key in ("xvfb_pid", "openbox_pid", "chrome_pid", "vnc_pid", "cdp_relay_pid")
    )


def _owned_by_current_worker(session: dict[str, Any]) -> bool:
    current_worker = str(os.getenv("CONTENT_BROWSER_WORKER_INSTANCE_ID") or "").strip()
    return bool(current_worker and current_worker == str(session.get("worker_instance_id") or "").strip())


def _terminate_pid(pid: Any) -> None:
    if not _pid_alive(pid):
        return
    try:
        os.kill(int(pid), signal.SIGTERM)
    except OSError:
        return
    for _ in range(20):
        if not _pid_alive(pid):
            return
        time.sleep(0.1)
    try:
        os.kill(int(pid), signal.SIGKILL)
    except OSError:
        pass


def stop_browser_session(profile_ref: str) -> None:
    profile = Path(profile_ref)
    session = _read_session(profile)
    if session:
        current_worker = str(os.getenv("CONTENT_BROWSER_WORKER_INSTANCE_ID") or "").strip()
        if current_worker and _owned_by_current_worker(session):
            for key in ("cdp_relay_pid", "vnc_pid", "chrome_pid", "openbox_pid", "xvfb_pid"):
                _terminate_pid(session.get(key))
            _session_file(profile).unlink(missing_ok=True)
            return
        if current_worker:
            _session_file(profile).unlink(missing_ok=True)
            return
        session["revoked_at"] = time.time()
        _write_session(profile, session)


def _clear_stale_chromium_locks(profile: Path) -> None:
    for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
        try:
            (profile / name).unlink(missing_ok=True)
        except OSError as exc:
            raise BrowserRuntimeError("账号浏览器 Profile 存在无法清理的旧会话锁") from exc


def _active_sessions(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    active: list[tuple[Path, dict[str, Any]]] = []
    for path in root.rglob(".content-browser-session.json"):
        session = _read_session(path.parent)
        if (
            session
            and not session.get("revoked_at")
            and _owned_by_current_worker(session)
            and _processes_alive(session)
            and _devtools_ready(int(session.get("cdp_port") or 0))
        ):
            active.append((path.parent, session))
        elif session:
            stop_browser_session(str(path.parent))
    return active


@contextmanager
def _slot_allocation_lock(root: Path):
    lock_dir = root / ".sessions"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_dir / ".slot-allocation.lock"
    deadline = time.monotonic() + 10
    fd: int | None = None
    while fd is None:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(fd, f"{os.getpid()} {time.time()}".encode("ascii"))
        except FileExistsError:
            try:
                if time.time() - lock_path.stat().st_mtime > 30:
                    lock_path.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() >= deadline:
                raise BrowserRuntimeError("云端登录会话分配繁忙，请稍后重试")
            time.sleep(0.05)
    try:
        yield
    finally:
        os.close(fd)
        lock_path.unlink(missing_ok=True)


def _allocate_slot(root: Path, reservation_id: str) -> tuple[int, Path]:
    limit = max(1, int(settings.CONTENT_BROWSER_MAX_SESSIONS))
    with _slot_allocation_lock(root):
        used = {int(session.get("slot")) for _profile, session in _active_sessions(root)}
        reservation_dir = root / ".sessions"
        for reservation in reservation_dir.glob("slot-*.reserve"):
            try:
                slot = int(reservation.stem.split("-", 1)[1])
                if time.time() - reservation.stat().st_mtime > 60:
                    reservation.unlink(missing_ok=True)
                else:
                    used.add(slot)
            except (OSError, ValueError):
                reservation.unlink(missing_ok=True)
        for slot in range(limit):
            if slot in used:
                continue
            reservation = reservation_dir / f"slot-{slot}.reserve"
            reservation.write_text(reservation_id, encoding="ascii")
            return slot, reservation
    raise BrowserRuntimeError("云端登录会话已满，请稍后重试")


def session_vnc_password(session_id: str) -> str:
    secret = (settings.CONTENT_BROWSER_HANDOFF_SECRET or settings.SECRET_KEY).encode("utf-8")
    return hmac.new(secret, f"vnc:{session_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]


def ensure_browser_session(profile_ref: str, *, target_url: str | None = None) -> dict[str, Any]:
    profile = ensure_profile_writable(profile_ref)
    session = _read_session(profile)
    if session and os.getenv("CONTENT_BROWSER_WORKER_INSTANCE_ID") and not _owned_by_current_worker(session):
        _session_file(profile).unlink(missing_ok=True)
        session = None
    if session and _interactive_lease_active(session):
        raise BrowserRuntimeError("账号登录会话正在使用中，请结束扫码操作后再验证或创建草稿")
    if session and session.get("interactive_task_run_id"):
        session.pop("interactive_task_run_id", None)
        session.pop("interactive_expires_at", None)
        _write_session(profile, session)
    if (
        session
        and not session.get("revoked_at")
        and _processes_alive(session)
        and _devtools_ready(int(session.get("cdp_port") or 0))
    ):
        session["last_used_at"] = time.time()
        _write_session(profile, session)
        if target_url:
            _open_target(int(session["cdp_port"]), target_url)
        return session
    if session:
        stop_browser_session(str(profile))
    _clear_stale_chromium_locks(profile)

    root = Path(settings.CONTENT_EXECUTOR_PROFILE_ROOT)
    session_id = uuid.uuid4().hex
    slot, slot_reservation = _allocate_slot(root, session_id)
    display_number = 100 + slot
    display = f":{display_number}"
    vnc_port = int(settings.CONTENT_BROWSER_VNC_PORT_BASE) + slot
    cdp_port = int(settings.CONTENT_BROWSER_CDP_PORT_BASE) + slot
    cdp_relay_port = int(settings.CONTENT_BROWSER_CDP_RELAY_PORT_BASE) + slot
    session_dir = root / ".sessions" / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    password_file = session_dir / "vnc.pass"
    log_dir = session_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    started_processes: list[subprocess.Popen[bytes]] = []

    def start(args: list[str], *, env: dict[str, str] | None = None, log_name: str) -> subprocess.Popen[bytes]:
        log_handle = (log_dir / log_name).open("ab")
        try:
            process = subprocess.Popen(args, env=env, stdout=log_handle, stderr=subprocess.STDOUT)
            started_processes.append(process)
            return process
        except OSError as exc:
            for process in reversed(started_processes):
                _terminate_pid(process.pid)
            slot_reservation.unlink(missing_ok=True)
            raise BrowserRuntimeError("云端浏览器运行组件启动失败") from exc
        finally:
            log_handle.close()

    xvfb = start(
        ["Xvfb", display, "-screen", "0", settings.CONTENT_BROWSER_SCREEN_GEOMETRY],
        log_name="xvfb.log",
    )
    env = {**os.environ, "DISPLAY": display}
    openbox = start(["openbox"], env=env, log_name="openbox.log")
    password = session_vnc_password(session_id)
    try:
        subprocess.run(
            ["x11vnc", "-storepasswd", password, str(password_file)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.chmod(password_file, 0o600)
    except (OSError, subprocess.CalledProcessError) as exc:
        _terminate_pid(openbox.pid)
        _terminate_pid(xvfb.pid)
        slot_reservation.unlink(missing_ok=True)
        raise BrowserRuntimeError("云端浏览器会话凭证初始化失败") from exc

    vnc = start(
        [
            "x11vnc", "-display", display, "-forever", "-shared", "-listen", "0.0.0.0",
            "-noxdamage", "-nowf", "-threads",
            "-rfbport", str(vnc_port), "-rfbauth", str(password_file),
        ],
        env=env,
        log_name="x11vnc.log",
    )
    chromium = str(settings.CONTENT_BROWSER_CHROMIUM_BIN).strip() or "chromium"
    chrome_args = [
        chromium,
        f"--user-data-dir={profile}",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu",
        "--window-size=1440,900",
        "--remote-debugging-address=0.0.0.0",
        f"--remote-debugging-port={cdp_port}",
    ]
    extension_dir = Path(str(settings.OPENCLI_BROWSER_EXTENSION_DIR))
    if extension_dir.is_dir() and any(extension_dir.iterdir()):
        chrome_args.extend([
            f"--disable-extensions-except={extension_dir}",
            f"--load-extension={extension_dir}",
        ])
    chrome_args.append(target_url or "about:blank")
    chrome = start(chrome_args, env=env, log_name="chromium.log")
    cdp_relay = start(
        [
            "socat",
            f"TCP-LISTEN:{cdp_relay_port},fork,reuseaddr,bind=0.0.0.0",
            f"TCP:127.0.0.1:{cdp_port}",
        ],
        env=env,
        log_name="cdp-relay.log",
    )
    next_session = {
        "schema_version": "content.browser-session.v2",
        "session_id": session_id,
        "slot": slot,
        "display": display,
        "vnc_port": vnc_port,
        "cdp_port": cdp_port,
        "cdp_relay_port": cdp_relay_port,
        "xvfb_pid": xvfb.pid,
        "openbox_pid": openbox.pid,
        "chrome_pid": chrome.pid,
        "vnc_pid": vnc.pid,
        "cdp_relay_pid": cdp_relay.pid,
        "profile": str(profile),
        "started_at": time.time(),
        "last_used_at": time.time(),
        "worker_instance_id": os.getenv("CONTENT_BROWSER_WORKER_INSTANCE_ID") or socket.gethostname(),
    }
    try:
        _write_session(profile, next_session)
    except OSError as exc:
        for key in ("cdp_relay_pid", "vnc_pid", "chrome_pid", "openbox_pid", "xvfb_pid"):
            _terminate_pid(next_session.get(key))
        raise BrowserRuntimeError("云端浏览器会话状态保存失败") from exc
    finally:
        slot_reservation.unlink(missing_ok=True)
    for _ in range(60):
        if _processes_alive(next_session) and _devtools_ready(cdp_port):
            return next_session
        time.sleep(0.25)
    stop_browser_session(str(profile))
    raise BrowserRuntimeError("云端浏览器未能在限定时间内就绪")


def browser_session_info(profile_ref: str) -> dict[str, Any]:
    profile = ensure_profile_writable(profile_ref)
    session = _read_session(profile)
    if not session:
        raise BrowserRuntimeError("云端浏览器会话不存在，请重新准备登录入口")
    if settings.CONTENT_BROWSER_RUNTIME_ENABLED:
        heartbeat = read_worker_runtime_readiness()
        if not _session_runtime_ready(session, heartbeat):
            stop_browser_session(str(profile))
            raise BrowserRuntimeError("云端浏览器会话已失效，请重新准备登录入口")
    elif not (_processes_alive(session) and _devtools_ready(int(session.get("cdp_port") or 0))):
        raise BrowserRuntimeError("云端浏览器会话已失效，请重新准备登录入口")
    return session


def profile_session_ready(profile_ref: str) -> bool:
    try:
        browser_session_info(profile_ref)
    except BrowserRuntimeError:
        return False
    return True


def opencli_environment(profile_ref: str) -> dict[str, str]:
    session = browser_session_info(profile_ref)
    return {
        **os.environ,
        "OPENCLI_CDP_ENDPOINT": f"http://127.0.0.1:{int(session['cdp_port'])}",
        "DISPLAY": str(session["display"]),
    }


def reap_idle_browser_sessions() -> int:
    root = Path(settings.CONTENT_EXECUTOR_PROFILE_ROOT)
    if not root.exists():
        return 0
    idle_seconds = max(60, int(settings.CONTENT_BROWSER_SESSION_IDLE_SECONDS))
    now = time.time()
    reaped = 0
    for session_path in root.rglob(".content-browser-session.json"):
        session = _read_session(session_path.parent)
        if not session:
            continue
        if session.get("revoked_at"):
            stop_browser_session(str(session_path.parent))
            reaped += 1
            continue
        if now - float(session.get("last_used_at") or now) <= idle_seconds:
            continue
        stop_browser_session(str(session_path.parent))
        reaped += 1
    return reaped


def _open_target(port: int, target_url: str) -> bool:
    encoded = urllib.parse.quote(target_url, safe="")
    try:
        request = urllib.request.Request(f"http://127.0.0.1:{port}/json/new?{encoded}", method="PUT")
        with urllib.request.urlopen(request, timeout=5) as response:
            return 200 <= int(response.status) < 300
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False
