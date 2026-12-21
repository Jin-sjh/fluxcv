"""认证接口的请求模型"""

from pydantic import BaseModel


class RegisterRequest(BaseModel):
    """注册请求：格式校验（长度、字符集、字节数）由账号服务负责"""

    username: str
    password: str


class LoginRequest(BaseModel):
    """登录请求"""

    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    """修改密码请求"""

    old_password: str
    new_password: str
