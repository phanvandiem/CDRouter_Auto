import os
from pathlib import Path
from typing import Any, Dict

import yaml


class IncludeLoader(yaml.SafeLoader):
    """Custom YAML loader that handles !include directive"""
    def __init__(self, stream):
        self._root = os.path.dirname(os.path.abspath(stream.name))
        super().__init__(stream)

    def include(self, node):
        """Process the !include directive"""
        filename = os.path.join(self._root, self.construct_scalar(node))
        with open(filename, 'r') as f:
            return yaml.load(f, Loader=IncludeLoader)


# Custom resolver: only treat 'true'/'false' (case-insensitive) as booleans, but keep 'yes'/'no' as strings
import re
bool_pattern = re.compile(r'^(?:true|false)$', re.IGNORECASE)

def bool_only_true_false_constructor(loader, node):
    value = loader.construct_scalar(node)
    if value.lower() == 'true':
        return True
    elif value.lower() == 'false':
        return False
    return value  # fallback, but should not happen

# Remove all bool resolvers
for first_letter in list(IncludeLoader.yaml_implicit_resolvers.keys()):
    IncludeLoader.yaml_implicit_resolvers[first_letter] = [
        r for r in IncludeLoader.yaml_implicit_resolvers[first_letter]
        if r[0] != 'tag:yaml.org,2002:bool'
    ]

# Add our custom bool resolver for only 'true'/'false'
IncludeLoader.add_implicit_resolver(
    'tag:yaml.org,2002:bool', bool_pattern, list('tTfF')
)
IncludeLoader.add_constructor('tag:yaml.org,2002:bool', bool_only_true_false_constructor)

# Add the include constructor to the loader
IncludeLoader.add_constructor('!include', IncludeLoader.include)

def load_run_configs(yaml_file: str) -> Dict[str, Any]:
    """
    Load configuration from a YAML file with support for !include directive    
    Args:
        yaml_file (str): Path to the YAML configuration file  
    Returns:
        Dict[str, Any]: Configuration dictionary loaded from YAML file
    Raises:
        FileNotFoundError: If YAML file doesn't exist
        yaml.YAMLError: If YAML parsing fails
    """
    yaml_path = Path(yaml_file).resolve()
    
    if not yaml_path.exists():
        raise FileNotFoundError(f"Configuration file {yaml_file} not found")
    
    try:
        with open(yaml_path, 'r') as f:
            config = yaml.load(f, Loader=IncludeLoader)
            # Do not include the source file in the config dictionary
            #if config:
            #    config['_source_file'] = str(yaml_path)
            return config
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Error parsing {yaml_file}: {e}")