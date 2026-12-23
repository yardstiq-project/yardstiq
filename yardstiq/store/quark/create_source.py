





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





def create_algorithm(modules: list, name: str, qall_config: dict) -> tuple[str, str]:
    algorithm_name = name
    imports = "import qall\nimport quark\n\n"

    config_str = ", ".join(f"{k}={repr(v)}" for k, v in qall_config.items())

    core = [
        f"@qall.workflow({config_str})",
        f"def {name}(config):",
        "    res = config",
    ]

    for module in modules:
        if isinstance(module, dict):
            key, params = next(iter(module.items()))
            kwargs = ", ".join(f"{k}={repr(v)}" for k, v in params.items())
            core.append(f"    res = {key}(res, {kwargs})")
            algorithm_name += ":" + key
        elif isinstance(module, str):
            core.append(f"    res = {module}(res)")
            algorithm_name += ":" + module
        else:
            raise TypeError(f"Received unexpected module: {type(module)}")

    core.append("    return res")

    source = imports + "\n".join(core)

    return source, algorithm_name