"""配置模块测试"""

import pytest
import tempfile
import os
from pathlib import Path

from src.config.settings import (
    Config,
    load_yaml,
    get_rule_config,
    get_alert_threshold
)


class TestConfig:
    """Config 类测试"""

    def test_init_empty(self):
        """测试空初始化"""
        config = Config()
        assert config.get("nonexistent", "default") == "default"

    def test_load_yaml(self):
        """测试 YAML 加载"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("""
database:
  path: "test.db"
rules:
  TestRule:
    enabled: true
    severity: "WARNING"
""")
            f.flush()
            temp_path = f.name

        try:
            config = Config(temp_path)
            assert config.get("database.path") == "test.db"
            assert config.get_rule_config("TestRule") == {"enabled": True, "severity": "WARNING"}
        finally:
            os.unlink(temp_path)

    def test_get_with_default(self):
        """测试获取默认值"""
        config = Config()
        config._config = {"key": "value"}
        assert config.get("key") == "value"
        assert config.get("nonexistent", "default") == "default"

    def test_get_nested(self):
        """测试嵌套获取"""
        config = Config()
        config._config = {
            "level1": {
                "level2": {
                    "level3": "deep_value"
                }
            }
        }
        assert config.get("level1.level2.level3") == "deep_value"
        assert config.get("level1.level2.nonexistent", "default") == "default"

    def test_is_rule_enabled(self):
        """测试规则启用检查"""
        config = Config()
        config._config = {
            "rules": {
                "EnabledRule": {"enabled": True},
                "DisabledRule": {"enabled": False}
            }
        }
        assert config.is_rule_enabled("EnabledRule") is True
        assert config.is_rule_enabled("DisabledRule") is False
        assert config.is_rule_enabled("NonExistentRule") is True  # 默认启用

    def test_db_path_property(self):
        """测试数据库路径属性"""
        config = Config()
        config._config = {"database": {"path": "custom/path.db"}}
        assert config.db_path == "custom/path.db"

    def test_output_format_property(self):
        """测试输出格式属性"""
        config = Config()
        config._config = {"output": {"format": "csv"}}
        assert config.output_format == "csv"

    def test_to_dict(self):
        """测试转换为字典"""
        config = Config()
        config._config = {"key": "value"}
        assert config.to_dict() == {"key": "value"}


class TestLoadYaml:
    """load_yaml 函数测试"""

    def test_load_valid_yaml(self):
        """测试加载有效 YAML"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("key: value\nlist:\n  - item1\n  - item2")
            f.flush()
            temp_path = f.name

        try:
            result = load_yaml(temp_path)
            assert result == {"key": "value", "list": ["item1", "item2"]}
        finally:
            os.unlink(temp_path)

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(FileNotFoundError):
            load_yaml("nonexistent.yaml")

    def test_load_empty_yaml(self):
        """测试加载空 YAML"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("")
            f.flush()
            temp_path = f.name

        try:
            result = load_yaml(temp_path)
            assert result == {}
        finally:
            os.unlink(temp_path)


class TestGetRuleConfig:
    """get_rule_config 函数测试"""

    def test_get_existing_rule(self):
        """测试获取已存在的规则配置"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("""
rules:
  TestRule:
    enabled: true
    severity: WARNING
""")
            f.flush()
            temp_path = f.name

        try:
            result = get_rule_config(temp_path, "TestRule")
            assert result == {"enabled": True, "severity": "WARNING"}
        finally:
            os.unlink(temp_path)

    def test_get_nonexistent_rule(self):
        """测试获取不存在的规则配置"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("""
rules:
  ExistingRule:
    enabled: true
""")
            f.flush()
            temp_path = f.name

        try:
            result = get_rule_config(temp_path, "NonExistent")
            assert result == {}
        finally:
            os.unlink(temp_path)


class TestGetAlertThreshold:
    """get_alert_threshold 函数测试"""

    def test_get_alert_thresholds(self):
        """测试获取告警阈值"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("""
alert_thresholds:
  info: 0
  warning: 5
  critical: 1
""")
            f.flush()
            temp_path = f.name

        try:
            result = get_alert_threshold(temp_path)
            assert result == {"info": 0, "warning": 5, "critical": 1}
        finally:
            os.unlink(temp_path)

    def test_get_empty_alert_thresholds(self):
        """测试获取空的告警阈值"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("")
            f.flush()
            temp_path = f.name

        try:
            result = get_alert_threshold(temp_path)
            assert result == {}
        finally:
            os.unlink(temp_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])