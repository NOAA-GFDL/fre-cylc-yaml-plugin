"""
Cylc pre-configure plugin: load workflow configuration from YAML.

If a file named ``flow.yaml`` sits next to ``flow.cylc``, its top-level
keys are handed to the workflow as Jinja2 template variables.

If ``flow.schema.yaml`` (a JSON Schema written in YAML) also sits next
to ``flow.cylc``, ``flow.yaml`` is validated against it before the
workflow is rendered, and Cylc stops with a readable error if it fails.

Why a fixed file name: Cylc calls pre-configure plugins on *every* parse
of ``flow.cylc`` (``cylc install``, ``validate``, ``play``, ``reload``,
``view``, ``graph``...), with ``srcdir`` set to the directory being
parsed: the source directory at install time, the run directory after.
Only ``cylc install`` knows a workflow name, so the YAML must be
discoverable from ``srcdir`` alone. ``cylc install`` copies ``flow.yaml``
into the run directory along with ``flow.cylc``.

Workflows without ``flow.yaml`` are left untouched, so the plugin is safe
to install in a shared Cylc environment.

Values set natively (``cylc play -s KEY=VALUE`` or ``--set-file``)
override values from ``flow.yaml``.
"""
from pathlib import Path

import yaml
from cylc.flow import LOG
from cylc.flow.exceptions import WorkflowConfigError

CONFIG_FILE = "flow.yaml"
SCHEMA_FILE = "flow.schema.yaml"


def _load_yaml(path):
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _validate(config, schema_path):
    """Validate config against a JSON Schema; raise one readable error."""
    # jsonschema is a required dependency. It is imported here, not at the
    # top, so that a broken environment only affects workflows that ship a
    # schema, not every workflow parsed with this plugin installed.
    try:
        import jsonschema  # pylint: disable=import-outside-toplevel
    except ImportError as exc:
        raise WorkflowConfigError(
            f"{schema_path} found but jsonschema is not installed, so "
            f"{CONFIG_FILE} cannot be validated. Install jsonschema in "
            f"this Cylc environment (it is a dependency of this plugin)."
        ) from exc
    schema = _load_yaml(schema_path)
    validator_cls = jsonschema.validators.validator_for(schema)
    validator = validator_cls(schema)
    errors = sorted(validator.iter_errors(config), key=lambda e: list(e.path))
    if errors:
        lines = [
            f"  {'/'.join(str(p) for p in err.path) or '<top>'}: {err.message}"
            for err in errors
        ]
        raise WorkflowConfigError(
            f"{CONFIG_FILE} failed validation against {SCHEMA_FILE}:\n"
            + "\n".join(lines)
        )
    LOG.debug(f"{CONFIG_FILE} passed validation against {SCHEMA_FILE}")


def pre_configure(srcdir=None, opts=None, rundir=None):
    """
    Return the contents of ``<srcdir>/flow.yaml`` as Jinja2 template
    variables, or nothing if that file does not exist.

    :param srcdir: directory containing the flow.cylc being parsed
                   (source dir at install, run dir afterwards)
    :param opts: Cylc CLI options (unused)
    :param rundir: run directory, where Cylc provides it (unused)
    :return: dict with 'template_variables' and 'templating_detected',
             or an empty dict
    """
    # pylint: disable=unused-argument
    if srcdir is None:
        return {}
    yml = Path(srcdir) / CONFIG_FILE
    if not yml.is_file():
        LOG.debug(f"No {CONFIG_FILE} in {srcdir}; YAML plugin doing nothing")
        return {}

    config = _load_yaml(yml)
    if config is None:
        LOG.warning(f"{yml} is empty; no template variables loaded")
        return {}
    if not isinstance(config, dict):
        raise WorkflowConfigError(
            f"{yml}: expected a mapping at the top level, "
            f"got {type(config).__name__}"
        )

    schema = Path(srcdir) / SCHEMA_FILE
    if schema.is_file():
        _validate(config, schema)

    LOG.info(f"Loaded {len(config)} template variables from {yml}")
    return {
        "template_variables": config,
        "templating_detected": "jinja2",
    }
