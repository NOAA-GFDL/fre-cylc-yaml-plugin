"""
Tests for the fre-cylc-yaml pre-configure plugin.

These unit tests call ``read_yaml.pre_configure`` directly. End-to-end
checks against an installed workflow (plugin registered, YAML values
rendered, ``-s`` overriding the YAML) run in the CI workflow,
``.github/workflows/parse_yaml_and_pytest.yml``.
"""
import logging

import pytest
from cylc.flow.exceptions import WorkflowConfigError

import read_yaml

def write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def test_no_yaml_does_nothing(tmp_path, caplog):
    """Workflows without flow.yaml are untouched."""
    with caplog.at_level(logging.DEBUG, logger="cylc"):
        assert read_yaml.pre_configure(srcdir=tmp_path) == {}
    assert f"No flow.yaml in {tmp_path}; YAML plugin doing nothing" in caplog.text


def test_no_srcdir_does_nothing():
    assert read_yaml.pre_configure(srcdir=None) == {}


def test_yaml_becomes_jinja2_template_variables(tmp_path):
    write(tmp_path / "flow.yaml", "A: 1\nB: {c: [x, y]}\n")
    assert read_yaml.pre_configure(srcdir=tmp_path) == {
        "template_variables": {"A": 1, "B": {"c": ["x", "y"]}},
        "templating_detected": "jinja2",
    }


def test_empty_yaml_warns_and_does_nothing(tmp_path, caplog):
    write(tmp_path / "flow.yaml", "# only a comment\n")
    with caplog.at_level(logging.WARNING, logger="cylc"):
        assert read_yaml.pre_configure(srcdir=tmp_path) == {}
    expected = f"{tmp_path / 'flow.yaml'} is empty; no template variables loaded"
    assert expected in caplog.text


@pytest.mark.parametrize("text", ["- a\n- b\n", "just a string\n", "42\n"])
def test_non_mapping_yaml_is_an_error(tmp_path, text):
    write(tmp_path / "flow.yaml", text)
    with pytest.raises(WorkflowConfigError, match="expected a mapping"):
        read_yaml.pre_configure(srcdir=tmp_path)


@pytest.mark.parametrize("name", ["experiment.yaml", "flow.yml", "Flow.yaml"])
def test_other_names_are_ignored(tmp_path, name):
    """Only the exact name flow.yaml opts a workflow in."""
    write(tmp_path / name, "A: 1\n")
    assert read_yaml.pre_configure(srcdir=tmp_path) == {}


def test_other_yaml_files_alongside_are_fine(tmp_path):
    write(tmp_path / "flow.yaml", "A: 1\n")
    write(tmp_path / "unrelated.yaml", "B: 2\n")
    result = read_yaml.pre_configure(srcdir=tmp_path)
    assert result["template_variables"] == {"A": 1}


def test_symlink_to_named_yaml(tmp_path, caplog):
    """The recommended way to give the configuration a meaningful name."""
    write(tmp_path / "c96-amip.yaml", "A: 1\n")
    (tmp_path / "flow.yaml").symlink_to("c96-amip.yaml")
    with caplog.at_level(logging.INFO, logger="cylc"):
        result = read_yaml.pre_configure(srcdir=tmp_path)
    assert result["template_variables"] == {"A": 1}
    assert "flow.yaml -> c96-amip.yaml" in caplog.text


def test_broken_symlink_is_an_error(tmp_path):
    (tmp_path / "flow.yaml").symlink_to("missing.yaml")
    with pytest.raises(WorkflowConfigError, match="broken symlink"):
        read_yaml.pre_configure(srcdir=tmp_path)
