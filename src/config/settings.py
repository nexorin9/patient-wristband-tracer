"""配置管理模块

支持 YAML 配置文件加载，规则开关、告警阈值等可配置化
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional
import yaml


class Config:
    """配置管理类"""

    def __init__(self, config_path: Optional[str] = None):
        self._config: Dict[str, Any] = {}
        self._config_path = config_path
        if config_path and os.path.exists(config_path):
            self._config = load_yaml(config_path)

    def load_yaml(self, config_path: str) -> Dict[str, Any]:
        """加载 YAML 配置文件

        Args:
            config_path: 配置文件路径

        Returns:
            配置字典
        """
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        self._config = config
        self._config_path = config_path
        return config

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值

        Args:
            key: 配置键（支持点号分隔，如 "rules.billing_before_execution.enabled"）
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split(".")
        value: Any = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value

    def get_rule_config(self, rule_name: str) -> Dict[str, Any]:
        """获取规则配置

        Args:
            rule_name: 规则名称

        Returns:
            规则配置字典
        """
        rules = self.get("rules", {})
        return rules.get(rule_name, {})

    def get_alert_threshold(self) -> Dict[str, Any]:
        """获取告警阈值配置

        Returns:
            告警阈值配置字典
        """
        return self.get("alert_thresholds", {})

    def is_rule_enabled(self, rule_name: str) -> bool:
        """检查规则是否启用

        Args:
            rule_name: 规则名称

        Returns:
            是否启用
        """
        rule_config = self.get_rule_config(rule_name)
        # 默认启用
        return rule_config.get("enabled", True)

    def get_severity_threshold(self, severity: str) -> int:
        """获取严重程度阈值

        Args:
            severity: 严重程度（INFO/WARNING/CRITICAL）

        Returns:
            阈值
        """
        thresholds = self.get_alert_threshold()
        return thresholds.get(severity.lower(), 0)

    @property
    def db_path(self) -> str:
        """获取数据库路径"""
        return self.get("database.path", "data/ledger.db")

    @property
    def output_format(self) -> str:
        """获取输出格式"""
        return self.get("output.format", "json")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return self._config.copy()


def load_yaml(config_path: str) -> Dict[str, Any]:
    """加载 YAML 配置文件的便捷函数

    Args:
        config_path: 配置文件路径

    Returns:
        配置字典
    """
    config_path_obj = Path(config_path)
    if not config_path_obj.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    with open(config_path_obj, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
    return config


def get_rule_config(config_path: str, rule_name: str) -> Dict[str, Any]:
    """获取指定规则的配置

    Args:
        config_path: 配置文件路径
        rule_name: 规则名称

    Returns:
        规则配置
    """
    config = load_yaml(config_path)
    return config.get("rules", {}).get(rule_name, {})


def get_alert_threshold(config_path: str) -> Dict[str, Any]:
    """获取告警阈值配置

    Args:
        config_path: 配置文件路径

    Returns:
        告警阈值配置
    """
    config = load_yaml(config_path)
    return config.get("alert_thresholds", {})