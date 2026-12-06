"""Configuración por variables de entorno (ver .env.example)."""
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv es opcional
    pass


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'si', 'sí')


def _normalize_db_url(url: str) -> str:
    """Los proveedores suelen dar mysql://...; SQLAlchemy necesita el driver pymysql."""
    if url.startswith('mysql://'):
        return 'mysql+pymysql://' + url[len('mysql://'):]
    return url


class Settings:
    def __init__(self) -> None:
        self.app_env = os.getenv('APP_ENV', 'development')
        self.database_url = _normalize_db_url(os.getenv('DATABASE_URL', 'sqlite:///./thesis_tracker.db'))
        secret = os.getenv('JWT_SECRET', '')
        if not secret:
            if self.app_env == 'production':
                raise RuntimeError('JWT_SECRET es obligatorio cuando APP_ENV=production')
            secret = 'dev-only-secret-change-me-0123456789abcdef'
        self.jwt_secret = secret
        self.bcrypt_rounds = max(4, int(os.getenv('BCRYPT_ROUNDS', '12')))  # 12 en producción; bajo solo en pruebas
        self.access_minutes = int(os.getenv('ACCESS_MINUTES', '15'))
        self.refresh_days = int(os.getenv('REFRESH_DAYS', '7'))
        self.refresh_days_remember = int(os.getenv('REFRESH_DAYS_REMEMBER', '30'))
        self.invitation_days = int(os.getenv('INVITATION_DAYS', '14'))
        self.invitations_per_day = int(os.getenv('INVITATIONS_PER_DAY', '10'))
        self.login_max_attempts = int(os.getenv('LOGIN_MAX_ATTEMPTS', '8'))
        self.login_window_seconds = int(os.getenv('LOGIN_WINDOW_SECONDS', '600'))
        self.public_url = os.getenv('PUBLIC_URL', 'http://127.0.0.1:8000').rstrip('/')
        self.email_backend = os.getenv('EMAIL_BACKEND', 'console')  # console | brevo
        self.brevo_api_key = os.getenv('BREVO_API_KEY', '')
        self.email_from = os.getenv('EMAIL_FROM', 'no-reply@example.com')
        self.email_from_name = os.getenv('EMAIL_FROM_NAME', 'Seguimiento de titulación')
        origins = os.getenv('CORS_ORIGINS', 'http://127.0.0.1:5173,http://localhost:5173')
        self.cors_origins = [o.strip() for o in origins.split(',') if o.strip()]
        self.auto_create_schema = _bool('AUTO_CREATE_SCHEMA', True)


settings = Settings()


def check_institutional_email(email: str) -> str:
    """Solo se aceptan correos del dominio institucional (ALLOWED_EMAIL_DOMAIN).

    No se verifica que el buzón exista: en una versión futura la institución aportará su directorio de
    usuarios. Con ALLOWED_EMAIL_DOMAIN vacío no se restringe nada (útil en pruebas)."""
    domain = os.getenv('ALLOWED_EMAIL_DOMAIN', 'yachaytech.edu.ec').strip().lower().lstrip('@')
    if domain and not str(email).lower().endswith('@' + domain):
        raise ValueError(f'Usa tu correo institucional (@{domain})')
    return email
