from __future__ import annotations

import ast
import json
import subprocess
from typing import Any

from app.services.workspace.windows_sandbox_provider import WindowsSandboxProvider


class PluginExecutionProvider:
    """Run a bounded plugin entrypoint only through verified Windows Sandbox."""

    MAX_INPUT_BYTES = 16_384
    MAX_OUTPUT_BYTES = 16_384
    MAX_TIMEOUT_SECONDS = 10
    ALLOWED_IMPORTS = {"json", "math", "re"}
    FORBIDDEN_NAMES = {
        "open", "eval", "exec", "compile", "globals", "locals", "vars",
        "getattr", "setattr", "delattr", "breakpoint", "input", "help",
        "memoryview", "type", "object", "__builtins__",
    }
    RUNNER = r'''
import ast
import json
import math
import re
import sys

ALLOWED_IMPORTS = {"json", "math", "re"}
SAFE_BUILTINS = {
    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict,
    "enumerate": enumerate, "float": float, "int": int, "len": len,
    "list": list, "max": max, "min": min, "range": range, "round": round,
    "set": set, "sorted": sorted, "str": str, "sum": sum, "tuple": tuple,
    "zip": zip, "Exception": Exception, "ValueError": ValueError,
    "TypeError": TypeError,
}
SAFE_MODULES = {"json": json, "math": math, "re": re}

def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in ALLOWED_IMPORTS:
        raise ImportError("plugin_import_denied")
    return SAFE_MODULES[name]

class Policy(ast.NodeVisitor):
    def visit_Import(self, node):
        if any(alias.name not in ALLOWED_IMPORTS or alias.asname for alias in node.names):
            raise ValueError("plugin_import_denied")
    def visit_ImportFrom(self, node):
        if node.level or node.module not in ALLOWED_IMPORTS or any(
            alias.name == "*" or alias.asname for alias in node.names
        ):
            raise ValueError("plugin_import_denied")
    def visit_Name(self, node):
        if node.id.startswith("__") or node.id in {
            "open", "eval", "exec", "compile", "globals", "locals",
            "vars", "getattr", "setattr", "delattr", "breakpoint",
            "input", "help", "memoryview", "type", "object",
        }:
            raise ValueError("plugin_builtin_denied")
    def visit_Attribute(self, node):
        if node.attr.startswith("__"):
            raise ValueError("plugin_dunder_access_denied")
        self.generic_visit(node)
    def visit_ClassDef(self, node):
        raise ValueError("plugin_class_denied")

def main():
    if len(sys.argv) != 3:
        raise ValueError("invalid_runner_arguments")
    source_path, input_path = sys.argv[1:]
    with open(source_path, "r", encoding="utf-8") as handle:
        source = handle.read(65537)
    if len(source.encode("utf-8")) > 65536:
        raise ValueError("plugin_source_too_large")
    tree = ast.parse(source, filename="plugin.py", mode="exec")
    Policy().visit(tree)
    with open(input_path, "r", encoding="utf-8") as handle:
        input_data = json.load(handle)
    safe_builtins = dict(SAFE_BUILTINS)
    safe_builtins["__import__"] = safe_import
    namespace = {"__builtins__": safe_builtins, "json": json, "math": math, "re": re}
    exec(compile(tree, "plugin.py", "exec"), namespace, namespace)
    handler = namespace.get("run")
    if not callable(handler):
        raise ValueError("plugin_run_entrypoint_missing")
    result = handler(input_data)
    encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > 16384:
        raise ValueError("plugin_output_too_large")
    sys.stdout.write(encoded)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.stderr.write(type(exc).__name__ + ":" + str(exc)[:160])
        raise SystemExit(2)
'''

    def __init__(self, sandbox: WindowsSandboxProvider | None = None) -> None:
        self.sandbox = sandbox or WindowsSandboxProvider()

    def status(self) -> dict[str, Any]:
        result = self.sandbox.status()
        return {
            "available": bool(result.available and result.provider == "windows_sandbox"),
            "provider": result.provider,
            "reason": result.reason,
        }

    @classmethod
    def _validate_source(cls, source: str) -> bool:
        try:
            tree = ast.parse(source, filename="plugin.py", mode="exec")
        except SyntaxError:
            return False
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name not in cls.ALLOWED_IMPORTS or alias.asname for alias in node.names):
                    return False
            elif isinstance(node, ast.ImportFrom):
                if (
                    node.level
                    or node.module not in cls.ALLOWED_IMPORTS
                    or any(alias.name == "*" or alias.asname for alias in node.names)
                ):
                    return False
            elif isinstance(node, ast.Name):
                if node.id.startswith("__") or node.id in cls.FORBIDDEN_NAMES:
                    return False
            elif isinstance(node, ast.Attribute):
                if node.attr.startswith("__"):
                    return False
            elif isinstance(node, ast.ClassDef):
                return False
        return True

    def execute(
        self,
        source: str,
        input_data: dict[str, Any],
        *,
        timeout_seconds: int = 5,
    ) -> dict[str, Any]:
        try:
            source_size = len(source.encode("utf-8")) if isinstance(source, str) else 0
        except UnicodeEncodeError:
            return {"success": False, "code": "plugin_source_invalid"}
        if not isinstance(source, str) or not source.strip() or source_size > 65_536:
            return {"success": False, "code": "plugin_source_invalid"}
        if not self._validate_source(source):
            return {"success": False, "code": "plugin_source_policy_violation"}
        if not isinstance(input_data, dict):
            return {"success": False, "code": "plugin_input_invalid"}
        try:
            input_bytes = json.dumps(
                input_data,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
        except (TypeError, ValueError):
            return {"success": False, "code": "plugin_input_invalid"}
        if len(input_bytes) > self.MAX_INPUT_BYTES:
            return {"success": False, "code": "plugin_input_too_large"}
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, int)
            or not 1 <= timeout_seconds <= self.MAX_TIMEOUT_SECONDS
        ):
            return {"success": False, "code": "plugin_timeout_out_of_bounds"}
        status = self.status()
        if not status["available"]:
            return {
                "success": False,
                "code": "plugin_sandbox_unavailable",
                "sandbox_reason": status["reason"],
            }
        try:
            result = self.sandbox.run_plugin(
                source,
                input_bytes,
                runner=self.RUNNER,
                timeout=timeout_seconds,
                max_output_bytes=self.MAX_OUTPUT_BYTES,
            )
        except subprocess.TimeoutExpired:
            return {"success": False, "code": "plugin_execution_timeout"}
        except RuntimeError as exc:
            if str(exc) == "plugin_output_too_large":
                return {"success": False, "code": "plugin_output_too_large"}
            return {"success": False, "code": "plugin_sandbox_execution_failed"}
        except (OSError, ValueError):
            return {"success": False, "code": "plugin_sandbox_execution_failed"}
        if not isinstance(result, dict) or result.get("success") is not True or "result" not in result:
            return {"success": False, "code": "plugin_sandbox_execution_failed"}
        try:
            output_size = len(
                json.dumps(result["result"], ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                .encode("utf-8")
            )
        except (TypeError, ValueError, UnicodeEncodeError):
            return {"success": False, "code": "plugin_result_invalid"}
        if output_size > self.MAX_OUTPUT_BYTES:
            return {"success": False, "code": "plugin_output_too_large"}
        return result
