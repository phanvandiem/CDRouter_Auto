# CDRT Config Generator

## Overview
The `cdrt_config_generator.py` script generates configuration files for CDRouter test environments. This tool simplifies the process of creating and managing test configurations across different test scenarios.

## Prerequisites
- Python 3.6 or higher
- CDRouter testing environment
- Required Python packages (install via `pip install -r requirements.txt`)

## Installation
Clone the repository and navigate to the script directory:

```bash
git clone <repository-url>
cd cdrt-config-generator
```
## Usage
Run the script with the following command:
```bash
python cdrt_config_generator.py --input <input_file> --customize <customize_file> --output <output_file>
```
### Parameters
- `--input (-i)`: Path to the input configuration file (YAML format).
- `--customize (-c)`: Path to the file with customization variables.
- `--output (-o)`: Path where the customized config will be saved.
### Example
```bash
python cdrt_config_generator.py --input input.yaml --customize customize.yaml --output output.yaml
```
or
```bash
python cdrt_config_generator.py -i input.yaml -c customize.yaml -o output.yaml
```
## Features
- **Customization**: Allows users to define custom variables and apply them to the configuration.
- **Validation**: Ensures that the generated configuration adheres to CDRouter standards.
- **Output**: Generates a YAML file that can be directly used in CDRouter.
## Contributing
Contributions are welcome! Please fork the repository and submit a pull request with your changes. Ensure to follow the coding standards and include tests for new features.
## Author
Le Hai Phan