"""
Tests for the fre-cylc-yaml pre-configure plugin.

Unit tests call ``read_yaml.pre_configure`` directly. Integration tests
run Cylc's own parser, which finds the plugin through its entry point,
so the package must be installed (``pip install .``).
"""
import logging
import sys
from types import SimpleNamespace

import pytest
from cylc.flow.exceptions import WorkflowConfigError

import read_yaml

SCHEMA = """\
$schema: https://json-schema.org/draft/2020-12/schema
type: object
additionalProperties: false
required: [RUN_MODE, NTASKS]
properties:
  RUN_MODE: {enum: [retro, realtime]}
  NTASKS: {type: integer, minimum: 1}
"""


def write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------- unit


def test_no_yaml_does_nothing(tmp_path):
    """Workflows without flow.yaml are untouched."""
    assert read_yaml.pre_configure(srcdir=tmp_path) == {}


def test_no_srcdir_does_nothing():
    assert read_yaml.pre_configure(srcdir=None) == {}


def test_yaml_becomes_jinja2_template_variables(tmp_path):
    write(tmp_path / "flow.yaml", "A: 1\nB: {c: [x, y]}\n")
    assert read_yaml.pre_configure(srcdir=tmp_path) == {
        "template_variables": {"A": 1, "B": {"c": ["x", "y"]}},
        "templating_detected": "jinja2",
    }


@pytest.mark.parametrize(
    "opts",
    [
        None,
        SimpleNamespace(),                       # validate/play: no name
        SimpleNamespace(workflow_name=None),     # install, no name given
        SimpleNamespace(workflow_name="other"),  # name must not matter
    ],
    ids=["none", "no-attr", "name-none", "unrelated-name"],
)
def test_found_without_workflow_name(tmp_path, opts):
    """Regression: the YAML used to be located via opts.workflow_name,
    which only `cylc install` provides, so every later parse crashed."""
    write(tmp_path / "flow.yaml", "A: 1\n")
    result = read_yaml.pre_configure(srcdir=tmp_path, opts=opts)
    assert result["template_variables"] == {"A": 1}


def test_empty_yaml_warns_and_does_nothing(tmp_path, caplog):
    write(tmp_path / "flow.yaml", "# only a comment\n")
    with caplog.at_level(logging.WARNING, logger="cylc"):
        assert read_yaml.pre_configure(srcdir=tmp_path) == {}
    assert "empty" in caplog.text


@pytest.mark.parametrize("text", ["- a\n- b\n", "just a string\n", "42\n"])
def test_non_mapping_yaml_is_an_error(tmp_path, text):
    write(tmp_path / "flow.yaml", text)
    with pytest.raises(WorkflowConfigError, match="expected a mapping"):
        read_yaml.pre_configure(srcdir=tmp_path)


def test_schema_pass(tmp_path):
    write(tmp_path / "flow.schema.yaml", SCHEMA)
    write(tmp_path / "flow.yaml", "RUN_MODE: retro\nNTASKS: 4\n")
    result = read_yaml.pre_configure(srcdir=tmp_path)
    assert result["template_variables"] == {"RUN_MODE": "retro", "NTASKS": 4}


def test_schema_fail_lists_every_error(tmp_path):
    write(tmp_path / "flow.schema.yaml", SCHEMA)
    write(tmp_path / "flow.yaml", "RUN_MODE: retrodev\nNTASKS: 0\nTYPO: 1\n")
    with pytest.raises(WorkflowConfigError) as exc:
        read_yaml.pre_configure(srcdir=tmp_path)
    msg = str(exc.value)
    assert "RUN_MODE: 'retrodev' is not one of" in msg
    assert "NTASKS: 0 is less than the minimum" in msg
    assert "'TYPO' was unexpected" in msg


def test_schema_catches_yaml_type_traps(tmp_path):
    """Unquoted YES and 2:00:00 are not strings in YAML 1.1."""
    write(
        tmp_path / "flow.schema.yaml",
        "type: object\nproperties:\n"
        "  FLAG: {type: string}\n  WALLCLOCK: {type: string}\n",
    )
    write(tmp_path / "flow.yaml", "FLAG: YES\nWALLCLOCK: 2:00:00\n")
    with pytest.raises(WorkflowConfigError) as exc:
        read_yaml.pre_configure(srcdir=tmp_path)
    assert "FLAG: True is not of type 'string'" in str(exc.value)
    assert "WALLCLOCK: 7200 is not of type 'string'" in str(exc.value)


def test_no_schema_skips_validation(tmp_path):
    write(tmp_path / "flow.yaml", "RUN_MODE: anything\n")
    result = read_yaml.pre_configure(srcdir=tmp_path)
    assert result["template_variables"] == {"RUN_MODE": "anything"}


def test_schema_without_jsonschema_is_an_error(tmp_path, monkeypatch):
    """A schema must never be silently skipped."""
    monkeypatch.setitem(sys.modules, "jsonschema", None)  # import fails
    write(tmp_path / "flow.schema.yaml", SCHEMA)
    write(tmp_path / "flow.yaml", "RUN_MODE: invalid\n")
    with pytest.raises(WorkflowConfigError, match="jsonschema is not installed"):
        read_yaml.pre_configure(srcdir=tmp_path)


def test_no_schema_works_without_jsonschema(tmp_path, monkeypatch):
    """Workflows without a schema don't depend on jsonschema at runtime."""
    monkeypatch.setitem(sys.modules, "jsonschema", None)
    write(tmp_path / "flow.yaml", "A: 1\n")
    result = read_yaml.pre_configure(srcdir=tmp_path)
    assert result["template_variables"] == {"A": 1}


# --------------------------------------------------------- integration

FLOW = """\
#!jinja2
[scheduling]
    [[graph]]
        R1 = {{ TASK }}
[runtime]
    [[{{ TASK }}]]
        script = echo {{ GREETING }}
"""


@pytest.fixture
def workflow(tmp_path):
    write(tmp_path / "flow.cylc", FLOW)
    write(tmp_path / "flow.yaml", "TASK: hello\nGREETING: from-yaml\n")
    return tmp_path


def render(srcdir, template_vars=None):
    # pylint: disable=import-outside-toplevel
    from cylc.flow.parsec.fileparse import read_and_proc
    return "\n".join(
        read_and_proc(str(srcdir / "flow.cylc"), template_vars=template_vars)
    )


def test_plugin_is_registered():
    from importlib.metadata import entry_points  # pylint: disable=C0415
    values = [ep.value for ep in entry_points(group="cylc.pre_configure")]
    assert "read_yaml:pre_configure" in values


def test_cylc_renders_yaml_values(workflow):
    out = render(workflow)
    assert "R1 = hello" in out
    assert "script = echo from-yaml" in out


def test_cli_set_overrides_yaml(workflow):
    """`cylc ... -s GREETING=...` must win over flow.yaml."""
    out = render(workflow, template_vars={"GREETING": "from-cli"})
    assert "script = echo from-cli" in out
    assert "R1 = hello" in out
