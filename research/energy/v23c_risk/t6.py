"""Nạp cùng các hàm T6 như bản đóng gói, tránh phụ thuộc msvcrt."""
from .build import portable

exec(compile(portable(), "v23c_risk_t6", "exec"))
