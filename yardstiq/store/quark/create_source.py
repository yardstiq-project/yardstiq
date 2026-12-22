





def create_module(plugin: str, module_name : str, qall_config: dict) -> tuple[str, str]:
    """Create a module from a plugin and a class configuration

    Args:
        plugin (str): The plugin name
        module_name (str): The name of the module to import
        qall_config (dict): The qall configuration"""

    qall_str = ""
    for key, value in qall_config.items():
        qall_str += f"{key}={value}, "

    plugin_name_source = plugin.replace('-', '_')


    preprocess = f"""
from {plugin_name_source} import {module_name}
import qall

@qall.task(entrypoint=True, requirements= ["{plugin}"], {qall_str[:-2]})
def {module_name}_preprocess(data, mod = None, **kwargs):
    if mod is None:
        mod = {module_name}(kwargs)
    result = mod.preprocess(data)
    return {'{"result": result, "data": mod}'}
"""

    postprocess = f"""
from {plugin_name_source} import {module_name}
import qall

@qall.task(entrypoint=True, requirements=["{plugin}"] {qall_str[:-2]})
def {module_name}_postprocess(data, mod = None, **kwargs):
    if mod is None:
        mod = {module_name}(kwargs)
    result = mod.postprocess(data)
    return {'{"result": result, "data": mod}'}
"""

    return (preprocess, postprocess)
