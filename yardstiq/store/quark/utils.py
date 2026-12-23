import json
import itertools

def _format_step(step) -> str:
    if isinstance(step, str):
        return step
    if isinstance(step, dict):
        return step
    return str(step)

def create_algorithm_line(config : list) -> list[list]:

    all_pipelines = []
    for pipeline in config:
            layers = [
                [_format_step(step) for step in layer]
                if isinstance(layer, list)
                else [_format_step(layer)]
                for layer in pipeline
            ]

            for combination in itertools.product(*layers):
                all_pipelines.append(list(combination))

    return all_pipelines
