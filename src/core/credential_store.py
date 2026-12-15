# -*- coding: utf-8 -*-
"""Windows 凭据管理器封装；不会将密钥写入普通配置文件。"""

import ctypes
import sys
from ctypes import wintypes


class CredentialStoreError(RuntimeError):
    pass


class _FileTime(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FileTime),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


class CredentialStore:
    """管理当前 Windows 用户范围内的通用凭据。"""

    TARGET_PREFIX = "ForestSurveySystem/AI/"
    CRED_TYPE_GENERIC = 1
    CRED_PERSIST_LOCAL_MACHINE = 2

    def __init__(self):
        if sys.platform != "win32":
            raise CredentialStoreError("AI 密钥安全存储目前仅支持 Windows 凭据管理器。")
        self._advapi = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        self._cred_write = self._advapi.CredWriteW
        self._cred_write.argtypes = [ctypes.POINTER(_Credential), wintypes.DWORD]
        self._cred_write.restype = wintypes.BOOL
        self._cred_read = self._advapi.CredReadW
        self._cred_read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_Credential))]
        self._cred_read.restype = wintypes.BOOL
        self._cred_delete = self._advapi.CredDeleteW
        self._cred_delete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._cred_delete.restype = wintypes.BOOL
        self._cred_free = self._advapi.CredFree
        self._cred_free.argtypes = [ctypes.c_void_p]
        self._cred_free.restype = None

    @classmethod
    def _target(cls, name):
        return cls.TARGET_PREFIX + str(name)

    def set_secret(self, name, value):
        secret = str(value or "")
        if not secret:
            self.delete_secret(name)
            return
        raw = secret.encode("utf-16-le")
        blob = (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)
        credential = _Credential()
        credential.Flags = 0
        credential.Type = self.CRED_TYPE_GENERIC
        credential.TargetName = self._target(name)
        credential.Comment = "伐区调查管理系统 AI 服务密钥"
        credential.CredentialBlobSize = len(raw)
        credential.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte))
        credential.Persist = self.CRED_PERSIST_LOCAL_MACHINE
        credential.AttributeCount = 0
        credential.Attributes = None
        credential.TargetAlias = None
        credential.UserName = "AI 服务密钥"
        if not self._cred_write(ctypes.byref(credential), 0):
            raise CredentialStoreError(f"保存密钥失败，系统错误代码：{ctypes.get_last_error()}")

    def get_secret(self, name):
        result = ctypes.POINTER(_Credential)()
        if not self._cred_read(self._target(name), self.CRED_TYPE_GENERIC, 0, ctypes.byref(result)):
            error = ctypes.get_last_error()
            if error == 1168:
                return ""
            raise CredentialStoreError(f"读取密钥失败，系统错误代码：{error}")
        try:
            credential = result.contents
            raw = ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize)
            return raw.decode("utf-16-le")
        finally:
            self._cred_free(result)

    def delete_secret(self, name):
        if not self._cred_delete(self._target(name), self.CRED_TYPE_GENERIC, 0):
            error = ctypes.get_last_error()
            if error != 1168:
                raise CredentialStoreError(f"删除密钥失败，系统错误代码：{error}")
