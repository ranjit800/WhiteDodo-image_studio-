import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def resolve_settings_env_file(configured_path: str | None) -> Path:
    """Resolve an explicitly selected settings file relative to the backend root."""
    if not configured_path:
        return BACKEND_ROOT / ".env"

    env_file = Path(configured_path).expanduser()
    if not env_file.is_absolute():
        env_file = BACKEND_ROOT / env_file
    return env_file.resolve()


SETTINGS_ENV_FILE = resolve_settings_env_file(os.getenv("SKU_PLATFORM_ENV_FILE"))


class Settings(BaseSettings):
    app_name: str = "SKU Content & Task Management Platform"
    app_env: Literal["local", "development", "staging", "production"] = "local"
    api_prefix: str = "/api"
    frontend_origin: AnyHttpUrl = "http://localhost:5173"
    frontend_app_url: str = "http://localhost:5173"
    cors_allowed_origins: str = ""

    mongodb_uri: str
    mongodb_db_name: str = "sku_platform"

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7

    admin_api_key: str | None = None

    # Emergency kill switch (app/api/routes/system.py, app/core/lockdown.py). Off and
    # un-armable unless explicitly enabled with all three arm secrets set. The arm
    # Name+Email+Password typed into the admin Create User form reveals the controls.
    # kill_switch_service_name is the systemd unit to stop on a hard lockdown; with the
    # background worker in its own unit, list both, comma-separated
    # ("image-studio-api,image-studio-worker"), so a hard lockdown also stops generation.
    kill_switch_enabled: bool = False
    kill_switch_arm_name: str | None = None
    kill_switch_arm_email: str | None = None
    kill_switch_arm_password: str | None = None
    kill_switch_service_name: str | None = None

    cloudflare_r2_endpoint_url: AnyHttpUrl
    cloudflare_r2_access_key_id: str
    cloudflare_r2_secret_access_key: str
    cloudflare_r2_persistent_bucket: str
    cloudflare_r2_ephemeral_bucket: str
    cloudflare_r2_connect_timeout_seconds: float = 10.0
    cloudflare_r2_read_timeout_seconds: float = 20.0
    # One boto3 client is shared by every R2Storage in a process (services/storage.py),
    # so its connection pool must cover all the threads that use it at once.
    cloudflare_r2_max_pool_connections: int = Field(default=64, ge=10, le=512)

    # Process layout. The API process runs the background workers itself (job pools,
    # New QC, QC 2.0) unless this is false; production runs them in one separate
    # `python -m app.worker` process instead, so the API can use several Gunicorn workers.
    embedded_workers_enabled: bool = True
    # Threads behind asyncio.to_thread (R2, Drive, thumbnails, image resizing).
    blocking_io_threads: int = Field(default=64, ge=8, le=256)

    pdf_analysis_concurrency: int = Field(default=2, ge=1, le=8)
    pdf_analysis_ai_concurrency: int = Field(default=4, ge=1, le=16)
    pdf_analysis_timeout_seconds: float = Field(default=90, ge=10, le=600)
    pdf_analysis_max_attempts: int = Field(default=2, ge=1, le=5)
    pdf_extraction_timeout_seconds: float = Field(default=60, ge=10, le=600)
    pdf_extraction_workers: int = Field(default=4, ge=1, le=16)
    pdf_text_chunk_chars: int = Field(default=60000, ge=5000, le=500000)
    pdf_text_preview_chars: int = Field(default=100000, ge=1000, le=1000000)
    pdf_ocr_min_page_chars: int = Field(default=40, ge=0, le=1000)
    tesseract_cmd: str | None = None
    # bsdtar (libarchive) turns RAR / 7z / TAR uploads into ZIPs (services/
    # archive_convert.py). Unset: `bsdtar` on PATH, or Windows' built-in tar.exe.
    bsdtar_cmd: str | None = None
    # Converting a large upload in the background worker; in-request uploads stop sooner.
    archive_conversion_timeout_seconds: float = Field(default=900, ge=10, le=7200)
    pdf_job_lease_seconds: int = Field(default=180, ge=30, le=3600)

    # One configured service account used for every project's Google Drive access -
    # not per-user OAuth. The source/destination Drive folders must be shared with
    # this service account's email before a project can sync.
    google_drive_auth_mode: Literal["service_account", "oauth", "auto"] = "service_account"
    google_drive_service_account_json_path: str | None = None
    # Parent folder in a Google Shared Drive. In service-account mode every project
    # receives its own managed child folder here, so users never need to provide a
    # writable My Drive destination.
    google_drive_shared_drive_root_folder_id: str | None = None
    google_drive_oauth_client_json_path: str | None = None
    google_drive_oauth_token_json_path: str = "./google-drive-token.json"
    google_drive_oauth_redirect_uri: str | None = None

    ai_text_default_provider: Literal["openai", "gemini"] = "gemini"
    openai_api_key: str | None = None
    openai_text_model_id: str = "gpt-4.1-mini"
    gemini_api_key: str | None = None
    gemini_text_model_id: str = "gemini-3.1-flash-lite"

    section_visual_prompt_provider: Literal["openai", "gemini"] | None = None
    section_visual_prompt_openai_model_id: str | None = None
    section_visual_prompt_gemini_model_id: str | None = None
    section_visual_prompt_max_images: int = Field(default=12, ge=1, le=20)
    section_visual_prompt_concurrency: int = Field(default=4, ge=1, le=8)
    section_visual_prompt_timeout_seconds: float = Field(default=120, ge=10, le=300)

    guideline_visual_intelligence_enabled: bool = False
    guideline_visual_intelligence_provider: Literal["openai", "gemini"] = "openai"
    guideline_visual_intelligence_openai_model_id: str = "gpt-4.1-mini"
    guideline_visual_intelligence_gemini_model_id: str = "gemini-3.1-flash-lite"
    guideline_visual_intelligence_max_attempts: int = Field(default=2, ge=1, le=5)
    guideline_image_section_classification_enabled: bool = True
    guideline_image_section_classification_batch_size: int = Field(default=8, ge=1, le=12)
    guideline_image_section_classification_concurrency: int = Field(default=2, ge=1, le=4)
    guideline_image_section_classification_timeout_seconds: float = Field(
        default=90, ge=10, le=300
    )
    guideline_image_section_classification_min_confidence: float = Field(
        default=0.45, ge=0, le=1
    )

    # Task-execution image generation (app/services/ai_image_generation.py). Reuses
    # the API keys above - only the model ids and retry/moderation knobs are new.
    ai_image_default_provider: Literal["openai", "gemini"] = "openai"
    openai_image_model_id: str = "gpt-image-2"
    openai_image_moderation: Literal["low", "auto"] = "low"
    openai_request_timeout_seconds: float = 180.0
    openai_fast_max_attempts: int = 3
    gemini_image_model_id: str = "gemini-3.1-flash-image"
    gemini_fast_max_attempts: int = 3

    # Advisory image QC. This never changes task status or makes the human decision.
    qc_assist_enabled: bool = True
    qc_assist_provider: Literal["openai"] = "openai"
    qc_model: str = "gpt-4.1-2025-04-14"
    qc_reasoning_effort: Literal["low", "medium", "high", "xhigh"] = "high"
    qc_adjudication_reasoning_effort: Literal["high", "xhigh"] = "xhigh"
    qc_log_prompts: bool = False
    qc_assist_openai_model_id: str = "gpt-4.1-2025-04-14"
    qc_assist_temperature: float = Field(default=0.1, ge=0, le=2)
    qc_assist_max_output_tokens: int = Field(default=32768, ge=256, le=65536)
    qc_assist_timeout_seconds: float = Field(default=180, ge=1, le=600)
    qc_assist_max_attempts: int = Field(default=1, ge=1, le=1)
    qc_assist_max_long_edge_px: int = Field(default=1536, ge=256, le=4096)
    qc_assist_max_originals: int = Field(default=8, ge=1, le=32)
    qc_assist_concurrency: int = Field(default=12, ge=1, le=20)
    # Accept legacy environment values; effective QC settings clamp this to two.
    qc_assist_view_concurrency: int = Field(default=3, ge=1, le=8)
    qc_assist_request_concurrency: int = Field(default=12, ge=1, le=20)
    qc_two_pass_enabled: bool = True
    qc_assist_embedded_worker_enabled: bool = True
    # Legacy environment compatibility. Focus-pass concurrency is no longer used.
    qc_assist_pass_concurrency: int = Field(default=4, ge=1, le=12)
    qc_assist_fail_threshold: int = Field(default=70, ge=0, le=100)
    qc_assist_flag_threshold: int = Field(default=85, ge=0, le=100)
    qc_assist_max_style_references: int = Field(default=3, ge=0, le=10)
    qc_assist_max_sku_views: int = Field(default=12, ge=2, le=32)
    qc_assist_sku_level_enabled: bool = True

    # Isolated New QC Flow uses the persistent R2 bucket and its own worker.
    new_qc_r2_prefix: str = "new-qc"
    new_qc_max_image_bytes: int = Field(default=25 * 1024 * 1024, ge=1)
    new_qc_max_completion_tokens: int = Field(default=16384, ge=1024)
    new_qc_timeout_seconds: float = Field(default=180, ge=10)
    new_qc_max_attempts: int = Field(default=3, ge=1, le=5)

    # Self-contained QC 2.0 pipeline. These settings are deliberately separate
    # from legacy QC so a run's selected cost profile always wins.
    qc_v2_enabled: bool = True
    qc_v2_r2_prefix: str = "qc-v2"
    qc_v2_sapiens_model_dir: str = "./models/sapiens2-seg-0.4b"
    qc_v2_openai_view_model: str = "gpt-6-luna"
    qc_v2_gemini_model: str = "gemini-3.8-flash"
    qc_v2_default_profile: Literal["economy", "balanced", "max"] = "economy"
    qc_v2_view_concurrency: int = Field(default=5, ge=1, le=20)
    qc_v2_gemini_concurrency: int = Field(default=8, ge=1, le=20)
    qc_v2_worker_lease_seconds: int = Field(default=180, ge=30, le=3600)
    qc_v2_worker_poll_seconds: float = Field(default=2, ge=0.25, le=60)
    qc_v2_upload_url_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    qc_v2_max_file_bytes: int = Field(default=25 * 1024 * 1024, ge=1)
    qc_v2_max_archive_bytes: int = Field(default=2 * 1024 * 1024 * 1024, ge=1)
    qc_v2_max_archive_files: int = Field(default=10000, ge=1)
    qc_v2_cache_ttl_days: int = Field(default=30, ge=1, le=365)
    qc_v2_draft_ttl_hours: int = Field(default=24, ge=1, le=168)
    qc_v2_currency: str = "INR"
    qc_v2_usd_to_inr: float = Field(default=84.0, gt=0)
    qc_v2_gemini_input_usd_per_m: float = Field(default=0.75, ge=0)
    qc_v2_gemini_output_usd_per_m: float = Field(default=3.75, ge=0)
    qc_v2_openai_input_usd_per_m: float = Field(default=0.0, ge=0)
    qc_v2_openai_output_usd_per_m: float = Field(default=0.0, ge=0)
    # The most one SKU may spend on AI checks, per profile (qc_v2.models.sku_cap_inr).
    qc_v2_economy_sku_budget_inr: float = Field(default=9.0, gt=0)
    qc_v2_balanced_sku_budget_inr: float = Field(default=22.0, gt=0)
    qc_v2_max_sku_budget_inr: float = Field(default=32.0, gt=0)
    # Optional: lowers every profile's SKU budget above to at most this.
    qc_v2_sku_budget_inr: float | None = Field(default=None, gt=0)
    qc_v2_global_budget_inr: float | None = Field(default=None, gt=0)

    # Comma-separated SKU codes whose exact final image-generation request should be
    # printed to the backend console. Raw image bytes and signed URLs are never logged.
    generation_debug_sku_codes: str = ""

    # Additive rollout switch. When disabled, the original flat Employee task list
    # and assignment behavior remain available without deleting grouping records.
    task_grouping_enabled: bool = True
    # Images one Work Lot run generates at the same time.
    work_lot_generation_concurrency: int = Field(default=16, ge=1, le=64)
    # Work Lot runs a worker process executes at the same time. A run is one Generate
    # click (a cell, a row or the whole lot), so this is separate from the per-run limit.
    work_lot_run_concurrency: int = Field(default=40, ge=1, le=200)
    # Image-generation calls in flight across all runs of a process (services/
    # generation_limiter.py). Size it to the OpenAI tier's images-per-minute limit.
    image_generation_max_in_flight: int = Field(default=48, ge=1, le=500)
    # Of those, slots only cell and row runs may use, so a single-cell Generate starts
    # promptly even while several whole-lot runs keep the rest busy.
    image_generation_reserved_small_runs: int = Field(default=8, ge=0, le=499)
    work_lot_automation_generation_enabled: bool = True
    # Additive Team Leader execution + Employee review workflow. Disabling this
    # leaves the existing Employee Generation experience unchanged.
    team_leader_direct_generation_enabled: bool = True
    # Lot Setups: a lot's own views, prompts, engine, sections and backgrounds, for
    # projects whose source holds several product types. Gates only creating setups and
    # the setup UI; lots that already use a setup keep resolving it when this is off.
    lot_setups_enabled: bool = True
    # Client revision (services/client_revision.py): after a project is delivered, the Team
    # Leader sends chosen SKUs back to unassigned for the client's changes. Gates only
    # starting a revision and its UI; revisions already open finish normally when off.
    client_revisions_enabled: bool = True
    # Asking for an account from the login page (services/signup.py). A public form, so
    # it can be closed, and its limits are app-wide: raise the hourly one for a large
    # onboarding. Accounts already accepted are unaffected.
    signup_enabled: bool = True
    signup_requests_per_hour: int = Field(default=30, ge=1)
    signup_max_pending: int = Field(default=200, ge=1)
    work_lot_generation_lease_seconds: int = Field(default=300, ge=30, le=3600)
    work_lot_generation_retry_rounds: int = Field(default=3, ge=0, le=5)
    work_lot_generation_retry_cooldown_seconds: float = Field(default=10, ge=0, le=300)
    openai_batch_poll_interval_seconds: float = Field(default=15, ge=1, le=300)
    gemini_batch_poll_interval_seconds: float = Field(default=15, ge=1, le=300)
    work_lot_batch_chunk_size: int = Field(default=500, ge=1, le=10000)
    manual_output_max_bytes: int = Field(default=25 * 1024 * 1024, ge=1, le=100 * 1024 * 1024)
    segmentation_device: Literal["auto", "cuda", "cpu"] = "auto"
    segmentation_cuda_min_free_bytes: int = Field(
        default=3 * 1024 * 1024 * 1024,
        ge=0,
    )
    segmentation_lock_path: str = Field(
        default_factory=lambda: str(Path(tempfile.gettempdir()) / "sku-platform-segmentation.lock")
    )

    model_config = SettingsConfigDict(
        env_file=SETTINGS_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def secure_cookies(self) -> bool:
        return self.app_env in {"staging", "production"}

    @property
    def qc_assist_model_id(self) -> str:
        return self.qc_model

    @property
    def effective_section_visual_prompt_provider(self) -> Literal["openai", "gemini"]:
        return self.section_visual_prompt_provider or self.ai_text_default_provider

    @property
    def effective_section_visual_prompt_openai_model_id(self) -> str:
        return self.section_visual_prompt_openai_model_id or self.openai_text_model_id

    @property
    def effective_section_visual_prompt_gemini_model_id(self) -> str:
        return self.section_visual_prompt_gemini_model_id or self.gemini_text_model_id


@lru_cache
def get_settings() -> Settings:
    return Settings()
