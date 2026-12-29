"""
Custom Exceptions Module
Defines application-specific exceptions for consistent error handling
"""

from typing import Optional, Dict, Any


class FluxCVException(Exception):
    """Base exception for fluxCV application"""
    
    def __init__(
        self,
        message: str,
        code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        status_code: int = 400,
        headers: Optional[Dict[str, str]] = None
    ):
        self.message = message
        self.code = code or "INTERNAL_ERROR"
        self.details = details or {}
        self.status_code = status_code
        self.headers = headers or {}
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for API response"""
        return {
            "status": "error",
            "code": self.code,
            "message": self.message,
            "details": self.details
        }


class ProfileNotFoundException(FluxCVException):
    """Raised when user profile is not found"""
    
    def __init__(self, user_id: str):
        super().__init__(
            message=f"User profile not found: {user_id}",
            code="PROFILE_NOT_FOUND",
            details={"user_id": user_id}
        )


class LLMException(FluxCVException):
    """Raised when LLM API call fails"""
    
    def __init__(self, message: str, original_error: Optional[str] = None):
        super().__init__(
            message=message,
            code="LLM_ERROR",
            details={"original_error": original_error} if original_error else {}
        )


class ConfigurationException(FluxCVException):
    """Raised when configuration is invalid or missing"""
    
    def __init__(self, message: str, config_key: Optional[str] = None):
        super().__init__(
            message=message,
            code="CONFIGURATION_ERROR",
            details={"config_key": config_key} if config_key else {}
        )


class ValidationException(FluxCVException):
    """Raised when input validation fails"""
    
    def __init__(self, message: str, field: Optional[str] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            details={"field": field} if field else {}
        )


class DatabaseException(FluxCVException):
    """Raised when database operation fails"""
    
    def __init__(self, message: str, operation: Optional[str] = None):
        super().__init__(
            message=message,
            code="DATABASE_ERROR",
            details={"operation": operation} if operation else {}
        )


class AuthenticationException(FluxCVException):
    """Raised when authentication fails"""
    
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(
            message=message,
            code="AUTHENTICATION_ERROR"
        )


class RateLimitException(FluxCVException):
    """Raised when rate limit is exceeded"""
    
    def __init__(self, retry_after: Optional[int] = None):
        super().__init__(
            message="Rate limit exceeded",
            code="RATE_LIMIT_EXCEEDED",
            details={"retry_after": retry_after} if retry_after else {}
        )


class UsernameTaken(FluxCVException):
    """Raised when registering an already-taken username (case-folded match)"""

    def __init__(self, message: str = "Username already taken", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="USERNAME_TAKEN",
            details=details,
            status_code=409
        )


class AuthNotConfigured(FluxCVException):
    """The server has no JWT secret: auth flows refuse to sign or verify sessions"""

    log_level = "warning"

    def __init__(self, message: str = "服务端未设置 FLUXCV_JWT_SECRET，请在服务端 .env 中配置后重启"):
        super().__init__(
            message=message,
            code="AUTH_NOT_CONFIGURED",
            status_code=503,
        )


class RateLimited(FluxCVException):
    """Auth endpoint refused because a rate-limit window is exhausted."""

    log_level = "warning"

    def __init__(self, retry_after: int, message: str = "尝试过于频繁，请稍后再试"):
        seconds = max(1, int(retry_after))
        super().__init__(
            message=message,
            code="RATE_LIMITED",
            details={"retry_after": seconds},
            status_code=429,
            headers={"Retry-After": str(seconds)},
        )


class InvalidCredentials(FluxCVException):
    """Login refused: unknown username, wrong password, or a disabled demo account.

    Wrong-old-password in change-password reuses the same code with 400.
    """

    log_level = "warning"

    def __init__(self, message: str = "用户名或密码不正确", status_code: int = 401):
        super().__init__(
            message=message,
            code="INVALID_CREDENTIALS",
            status_code=status_code,
        )


class AccountNotFound(FluxCVException):
    """Admin account governance action targeted an unknown user_id."""

    log_level = "warning"

    def __init__(self, user_id: str):
        super().__init__(
            message=f"账号不存在: {user_id}",
            code="ACCOUNT_NOT_FOUND",
            details={"user_id": user_id},
            status_code=404,
        )


class DemoAccountProtected(FluxCVException):
    """The preset demo account cannot be deleted or adjusted by admin governance."""

    log_level = "warning"

    def __init__(
        self,
        user_id: Optional[str] = None,
        message: str = "演示账号不可删除",
    ):
        super().__init__(
            message=message,
            code="DEMO_ACCOUNT_PROTECTED",
            details={"user_id": user_id} if user_id else {},
            status_code=409,
        )


class InsufficientCredits(FluxCVException):
    """A normal account has fewer than one credit; refuse before calling upstream."""

    log_level = "warning"

    def __init__(self, balance: int, required: int = 1):
        super().__init__(
            message="积分不足，请联系管理员调整后再试",
            code="INSUFFICIENT_CREDITS",
            details={"balance": int(balance), "required": int(required)},
            status_code=402,
        )


class AccessDenied(FluxCVException):
    """A valid session tried to touch another user's data."""

    log_level = "warning"

    def __init__(self, message: str = "无权访问其他用户的数据"):
        super().__init__(
            message=message,
            code="ACCESS_DENIED",
            status_code=403,
        )


class PointLibraryException(FluxCVException):
    """Raised by the experience point library; carries its own HTTP status code"""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message=message, code=code, details=details, status_code=status_code)


class ExperienceStructureException(FluxCVException):
    """Raised when experience extraction fails; carries its own HTTP status code"""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message=message, code=code, details=details, status_code=status_code)


class ResumeStructureException(FluxCVException):
    """Raised when a resume structure cannot be built; carries its own HTTP status code"""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message=message, code=code, details=details, status_code=status_code)


class ResumeSelectionException(FluxCVException):
    """Raised when a resume selection cannot be produced; carries its own HTTP status code"""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message=message, code=code, details=details, status_code=status_code)


class ResumeSnapshotException(FluxCVException):
    """Raised when a resume snapshot operation is refused; carries its own HTTP status code"""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message=message, code=code, details=details, status_code=status_code)


class LogoUploadException(FluxCVException):
    """Raised when a logo upload is refused; carries its own HTTP status code"""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message=message, code=code, details=details, status_code=status_code)


class ResumeImportException(FluxCVException):
    """Raised when a resume import operation fails; carries its own HTTP status code"""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message=message, code=code, details=details, status_code=status_code)

