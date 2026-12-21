"""
Cylc pre-configure plugin: load workflow configuration from YAML.

If a file named ``flow.yaml`` sits next to ``flow.cylc``, its top-level
keys are handed to the workflow as Jinja2 template variables. Other YAML
files are ignored.

To give the configuration a meaningful name, keep the real file next to
``flow.cylc`` and make ``flow.yaml`` a relative symlink to it::

    flow.yaml -> c96-amip.yaml

``cylc install`` copies both into the run directory and keeps the link.

Why a fixed file name: Cylc calls pre-configure plugins on *every* parse
of ``flow.cylc`` (``cylc install``, ``validate``, ``play``, ``reload``,
``view``, ``graph``...), with ``srcdir`` set to the directory being
parsed: the source directory at install time, the run directory after.
Only ``cylc install`` knows a workflow name, so the YAML must be
discoverable from ``srcdir`` alone. A fixed name also makes using the
plugin a deliberate choice, as ``rose-suite.conf`` does for cylc-rose:
workflows without ``flow.yaml`` are left untouched, so the plugin is
safe to install in a shared Cylc environment.

Values set natively (``cylc play -s KEY=VALUE`` or ``--set-file``)
override values from ``flow.yaml``.
"""
from pathlib import Path

import yaml
from cylc.flow import LOG
from cylc.flow.exceptions import WorkflowConfigError

CONFIG_FILE = "flow.yaml"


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
    if yml.is_symlink() and not yml.exists():
        raise WorkflowConfigError(
            f"{yml} is a broken symlink (points to {yml.readlink()})"
        )
    if not yml.is_file():
        LOG.debug(f"No {CONFIG_FILE} in {srcdir}; YAML plugin doing nothing")
        return {}

    with open(yml, "r", encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    if config is None:
        LOG.warning(f"{yml} is empty; no template variables loaded")
        return {}
    if not isinstance(config, dict):
        raise WorkflowConfigError(
            f"{yml}: expected a mapping at the top level, "
            f"got {type(config).__name__}"
        )

    source = f"{yml} -> {yml.readlink()}" if yml.is_symlink() else f"{yml}"
    LOG.info(f"Loaded {len(config)} template variables from {source}")
    return {
        "template_variables": config,
        "templating_detected": "jinja2",
    }
