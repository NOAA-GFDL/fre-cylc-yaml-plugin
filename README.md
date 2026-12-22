# fre-cylc-yaml-plugin

A [Cylc 8](https://cylc.github.io/) pre-configure plugin that lets a workflow
keep its configuration in YAML instead of in Jinja2 `{% set %}` blocks at the
top of `flow.cylc`.

If a workflow's source directory (the one containing `flow.cylc`) contains a
file named `flow.yaml`, each top-level key in it becomes a Jinja2 variable in
`flow.cylc`. Other YAML files are ignored.

To give the configuration a meaningful name, make `flow.yaml` a symlink to it
(see [Usage](#usage)).

Workflows without a `flow.yaml` are not affected, so the plugin is safe to
install in a shared Cylc environment. This follows cylc-rose, which acts only
on workflows that have a `rose-suite.conf`.

## Installation

The plugin must be installed in the **same Python environment as Cylc**.
Cylc finds it through a Python entry point; there is nothing to configure.

Install it wherever Cylc reads `flow.cylc`: where you run `cylc install` and
`cylc validate`, and on the scheduler host (`cylc play`, `reload`, restarts).
Job hosts don't need it, because jobs never read `flow.cylc`.

Dependencies (installed automatically by pip): `cylc-flow`, `PyYAML`.

### Option A (recommended): a Cylc environment you own (conda or venv)

Activate the environment that provides `cylc`, then:

```bash
pip install git+https://github.com/NOAA-GFDL/fre-cylc-yaml-plugin.git
# or, from a clone of this repository:
pip install /path/to/fre-cylc-yaml-plugin
```

### Option B: alongside a site-wide Cylc install

A site install (for example `/usr/local/cylc/cylc-8.7`, selected by the
`cylc` wrapper script) is usually read-only. Either ask the administrators to
run `pip install` into it, or build your own environment and point the site
wrapper at it:

```bash
# 1. Create an environment named cylc-<something>, using the site Python.
#    Match the site's cylc-flow version (`cylc version`).
mkdir -p ~/cylc-envs
/usr/local/cylc/cylc-8.7/bin/python -m venv ~/cylc-envs/cylc-8.7.1-yaml
~/cylc-envs/cylc-8.7.1-yaml/bin/pip install "cylc-flow==8.7.1" \
    git+https://github.com/NOAA-GFDL/fre-cylc-yaml-plugin.git
# Add cylc-rose and/or cylc-uiserver here too if you use Rose or the GUI.

# 2. Tell the wrapper to use it (e.g. in ~/.bashrc):
export CYLC_HOME_ROOT_ALT=~/cylc-envs
export CYLC_VERSION=8.7.1-yaml       # selects ~/cylc-envs/cylc-8.7.1-yaml
```

The environment must be on a filesystem visible to the scheduler host. The
wrapper also passes the chosen environment to the scheduler's remote
commands, so it must be visible to job hosts as well.

### Check the installation

```bash
cylc version --long
```

The `cylc.pre_configure` section should list `preconfigure_plugin` with
`read_yaml:pre_configure`.

## Usage

Keep the configuration next to `flow.cylc`, under any name, and point a
relative `flow.yaml` symlink at it:

```bash
ln -s c96-amip.yaml flow.yaml      # flow.yaml -> c96-amip.yaml
```

(A plain file named `flow.yaml` works too.)

```yaml
# c96-amip.yaml
RUN_MODE: retroDEV
MODELS: [shield24, shield22]
```

```jinja
#!jinja2
{# flow.cylc: RUN_MODE and MODELS come from flow.yaml #}
[scheduling]
    [[graph]]
        R1 = {{ MODELS | join(' & ') }}
[runtime]
{% for m in MODELS %}
    [[{{ m }}]]
        script = echo "running {{ m }} in {{ RUN_MODE }} mode"
{% endfor %}
```

- `cylc install` copies `flow.yaml` into the run directory with `flow.cylc`.
  A symlink is copied as a symlink, so its target must sit next to
  `flow.cylc` too; then the run directory gets its own copy of both. The run
  directory's copy is the one used by `play`, `reload` and restarts.
- Avoid pointing `flow.yaml` at a file outside the workflow. The link is
  installed as-is, so the run directory has no copy of its own: edits to that
  file reach a running workflow at its next reload or restart, without a
  reinstall, and moving the file breaks the workflow.
- A broken `flow.yaml` symlink is an error.
- To change settings after installing, edit the source YAML file and run
  `cylc reinstall` (then `cylc reload` if the workflow is running).
- Values set on the command line override `flow.yaml`:
  `cylc play -s "RUN_MODE='realtimeDEV'" <workflow>`.
- Quote YAML strings that look like other types. Unquoted, `YES`/`NO` are
  booleans, `12:00:00` is an integer (base 60) and `202311` is an integer.

## Development

```bash
pip install -e ".[test]"
pytest -v test/
```

The pytest tests are unit tests of the plugin. `test/` also contains a small
workflow that CI (`.github/workflows/parse_yaml_and_pytest.yml`) installs and
checks end to end: the plugin is registered with Cylc, the workflow validates,
the YAML values appear in the rendered `flow.cylc`, and `-s` values override
them.
