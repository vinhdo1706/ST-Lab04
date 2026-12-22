"""Thiết lập tài khoản mẫu do đề cung cấp cho API học tập cục bộ."""
import os


def configure():
    # Mật khẩu test do notebook khung cung cấp; không phải thông tin đăng nhập thật.
    os.environ.setdefault("API_BASE", "http://127.0.0.1:8000")
    for role, email, password in (
        ("STAFF","staff@edu.vn","Staff@123"),
        ("SV1","sv01@edu.vn","Sv01@123"),
        ("SV2","sv02@edu.vn","Sv02@123"),
        ("SV3","sv03@edu.vn","Sv03@123"),
    ):
        os.environ.setdefault(f"{role}_EMAIL",email)
        os.environ.setdefault(f"{role}_PASSWORD",password)
