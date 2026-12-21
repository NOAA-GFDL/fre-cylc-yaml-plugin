"""
This cylc pre-configure plugin allows the workflow to read an
experiment or workflow YAML file and parse it directly in the
workflow definition file.

If no YAML file is found or if it is empty, the current behavior
is to continue with warning. 
"""
from pathlib import Path
import yaml
from cylc.flow import LOG

def pre_configure(srcdir=None, opts=None, rundir=None):
    """
    The pre-configure plugin function finds the experiment YAML
    file, reads/loads the information, and returns the YAML
    information in a dictionary to be parse by the workflow
    definition file. It is called prior to running cylc install,
    cylc validate, cylc graph, and cylc config.

    :param srcdir: is the directory containing the workflow
                   definition file to install
    :type srcdir: path or string
    :param opts: are CLI options set for a cylc script
    :type opts: object containing CLI options
    :param rundir: is the location of the cylc-run directory
    :type rundir: path or string

    :return:
    :rtype: dict
    """
    LOG.info(" *** CALLING READ_YAML PLUGIN *** ")

    wf_name = getattr(opts, "workflow_name", None)
    yml_name = wf_name.split("__")[0]

    yml_info = {}
    if wf_name is not None:
        # Find yaml file
        yml = Path(srcdir)/f"{yml_name}.yaml"
        if not Path(yml).exists():
            LOG.warning(f"NO YAML ({yml}) DETECTED. WILL NOT PARSE ANYTHING.")
            return {}
    else:
        LOG.warning("NO workflow name passed yet. Can not find YAML without workflow name.")
        return {}

    LOG.info(f"YAML DETECTED: {yml}")
    # Load yaml file
    with open(yml, 'r') as f:
        yml_info = yaml.safe_load(f)

    if yml_info is None:
        LOG.warning("YAML IS EMPTY.")
        return {}
    if yml_info is not None and not isinstance(yml_info, dict):
        raise ValueError("Expected dictionary mapping in YAML file")

    return {'template_variables': yml_info,
            'templating_detected': 'jinja2'}

## want this script to accept resolved yaml and create everything needed to run workflow
# - in dictionary format
# - gets rid of rose-suite.conf
# - removes dependency on cylc-rose
