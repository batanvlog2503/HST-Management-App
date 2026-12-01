import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from filelock import FileLock
from sqlalchemy import URL
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, backup, excel, overview
from .database import ROOT, database_url, make_engine, migrate, session_factory
from .models import Company
from .resources import RESOURCES, make_router

logger = logging.getLogger("uvicorn.error")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
                               "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
FIELDS = {
    "username": "Tên đăng nhập", "display_name": "Tên hiển thị", "password": "Mật khẩu",
    "code": "Mã", "name": "Tên", "address": "Địa chỉ", "floors": "Số tầng", "floor": "Tầng",
    "area": "Diện tích", "status": "Trạng thái", "email": "Email", "phone": "Điện thoại",
    "plate": "Biển số", "title": "Tiêu đề", "due_date": "Hạn hoàn thành", "role": "Vai trò",
    "building_id": "Tòa nhà", "unit_id": "Căn hộ", "resident_id": "Cư dân",
}


def env_list(name: str) -> list[str]:
    return [item.strip().rstrip("/") for item in os.getenv(name, "").split(",") if item.strip()]


# Triển khai công khai (ví dụ Render + Vercel). Mặc định để trống: chỉ chạy loopback.
ALLOWED_ORIGINS = env_list("NONIMAKE_ALLOWED_ORIGINS")
EXTRA_HOSTS = env_list("NONIMAKE_ALLOWED_HOSTS") + env_list("RENDER_EXTERNAL_HOSTNAME")


def create_app(data_dir: Path | None = None, url=None, *, test_mode=False, demo_mode=None, backup_dir: Path | None = None, automatic_hours: int | None = None):
    is_demo = os.getenv("NONIMAKE_DEMO") == "1" if demo_mode is None else demo_mode
    default_directory = ROOT / "data" / ("demo" if is_demo else "production")
    directory = (data_dir or Path(os.getenv("NONIMAKE_DATA_DIR", str(default_directory)))).resolve()
    default_url = URL.create("sqlite", database=str(directory / "building-os.sqlite3")) if is_demo else database_url(directory)
    database = make_engine(url or default_url)
    backup_path = (backup_dir or Path(os.getenv("NONIMAKE_BACKUP_DIR", str(directory / "backups")))).resolve()
    hours = automatic_hours if automatic_hours is not None else int(os.getenv("NONIMAKE_BACKUP_HOURS", "0" if test_mode else "24"))

    async def manage_backups(app, stop):
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=60)
            except TimeoutError:
                try:
                    async with app.state.api_lock:
                        await asyncio.to_thread(backup.automatic_backup, app)
                    app.state.automatic_backup_error = ""
                except Exception as error:
                    app.state.automatic_backup_error = "Sao lưu tự động thất bại. Kiểm tra khóa, dung lượng và quyền ghi."
                    logger.error("Không thể sao lưu tự động (%s).", type(error).__name__)

    @asynccontextmanager
    async def lifespan(app):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            with FileLock(str(directory / "process.lock"), timeout=0, mode=0o600):
                migrate(database)
                app.state.session_factory = session_factory(database)
                with app.state.session_factory() as db:
                    company = db.get(Company, 1)
                    if company is not None and company.demo != is_demo:
                        raise RuntimeError("Chế độ DEMO và vận hành phải dùng hai cơ sở dữ liệu riêng.")
                app.state.backup_dir = backup_path
                backup_path.mkdir(parents=True, exist_ok=True, mode=0o700)
                app.state.demo_mode = is_demo
                app.state.backup_key = backup.load_key(directory, backup_path)
                app.state.api_lock = asyncio.Lock()
                app.state.automatic_backup_hours = hours
                app.state.automatic_backup_error = ""
                stop = asyncio.Event()
                job = asyncio.create_task(manage_backups(app, stop)) if hours > 0 else None
                try:
                    yield
                finally:
                    stop.set()
                    if job is not None:
                        await job
        finally:
            database.dispose()

    app = FastAPI(title="NONIMAKE BUILDING OS", version="1.0.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        is_api = request.url.path.startswith("/api/")
        if is_api and request.method not in ("GET", "HEAD", "OPTIONS"):
            expected = f"{request.url.scheme}://{request.headers.get('host')}"
            if request.headers.get("x-nonimake-request") != "1" or request.headers.get("origin", expected) not in (expected, *ALLOWED_ORIGINS):
                return JSONResponse({"detail": "Nguồn yêu cầu không hợp lệ."}, status_code=403,
                                    headers={**SECURITY_HEADERS, "Cache-Control": "no-store"})
            excel_upload = request.url.path.startswith("/api/excel/") and request.url.path.endswith("/import")
            backup_upload = request.url.path == "/api/backups/import"
            limit = backup.MAX_BYTES if backup_upload else excel.MAX_FILE if excel_upload else 448 * 1024
            length = request.headers.get("content-length", "0")
            if (not length.isascii() or not length.isdecimal() or len(length) > 10 or int(length) > limit
                    or ("transfer-encoding" in request.headers and not (excel_upload or backup_upload))):
                return JSONResponse({"detail": "Yêu cầu vượt quá kích thước cho phép."}, status_code=413,
                                    headers={**SECURITY_HEADERS, "Cache-Control": "no-store"})
        if is_api:
            async with app.state.api_lock:
                response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
        else:
            response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            response.headers[key] = value
        return response

    app.add_middleware(TrustedHostMiddleware,
                       allowed_hosts=["127.0.0.1", "localhost", "[::1]"] + (["testserver"] if test_mode else []) + EXTRA_HOSTS)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        invalid = error.errors()[0]
        location = str(invalid["loc"][-1])
        message = invalid["msg"]
        if invalid["type"] == "string_pattern_mismatch":
            message = "Chỉ dùng chữ cái Latin, chữ số và ký hiệu hợp lệ."
        elif invalid["type"] == "missing":
            message = "Trường này là bắt buộc."
        elif not any(c in message for c in "àáảãạăâèéêđườữộốị"):
            message = "Kiểm tra định dạng, độ dài hoặc giá trị đã nhập."
        field = FIELDS.get(location)
        return JSONResponse({"detail": f"{field} · {message}" if field else message}, status_code=422)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": "1.0.0", "database": database.dialect.name, "app": "nonimake-building-os", "demo": is_demo}

    app.include_router(auth.router, prefix="/api")
    app.include_router(overview.router, prefix="/api")
    app.include_router(backup.router, prefix="/api")
    app.include_router(excel.router, prefix="/api")
    for entity, spec in RESOURCES.items():
        app.include_router(make_router(entity, spec), prefix="/api")

    dist = ROOT / "frontend" / "dist"
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        if (dist / "index.html").is_file():
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
        return JSONResponse({"detail": "Chưa có bản giao diện đã biên dịch."}, status_code=503)

    return app


app = create_app()
