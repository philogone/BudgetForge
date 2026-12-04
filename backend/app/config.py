from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://budgetforge:budgetforge@localhost:5432/budgetforge"
    secret_key: str = "dev-secret-key-change-me-dev-secret-key-change-me"
    access_token_expire_minutes: int = 480
    max_upload_mb: int = 10
    pdf_storage_dir: str = "/data/pdfs"
    first_admin_email: str = "admin@example.com"
    first_admin_password: str = "admin"
    seed_demo: bool = False
    testing: bool = False
    # écart maximal toléré entre TVA calculée et TVA saisie (arrondi facture)
    vat_rounding_tolerance: Decimal = Decimal("1.00")


settings = Settings()
