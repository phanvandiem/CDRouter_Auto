# CDRouter Automation Run Configuration Guide

## Creating a New Run Configuration

To create a new run configuration for the CDRouter Automation framework, follow these steps:

1. **Create a YAML File**: Create a new YAML file in the run directory. The filename should be descriptive of the run you are configuring.

### File Naming Convention

The filename should follow the pattern above where:

- **YYYYMMDD**: Date in year-month-day format
- **INDEX**: Sequential number (usually 01, 02, etc.)
- **customer**: Customer name
- **model**: Device model

## Core Configuration Fields

### Device Information

| Field | Type | Description |
|-------|------|-------------|
| device_info | Object | Container for device identification information |
| customer | String | Name of the customer/service provider |
| model | String | Model name/number of the device under test |

### Firmware Management

| Field | Type | Description |
|-------|------|-------------|
| auto_upgrade_fw | Boolean | Whether to automatically upgrade firmware before testing |
| firmware_info | Object | Container for firmware details |
| fwversion_validation | Boolean | Whether to validate firmware version matches expected |
| version | String | Expected firmware version string |
| location | String | URL/path to firmware file location |
| filename | String | Name of the firmware file |
| md5checksum | String | MD5 hash for firmware file integrity verification |

### Test Configuration

| Field | Type | Description |
|-------|------|-------------|
| test_list | String/Path | Path to the test list YAML file using YAML include directive |

### Run Options

| Field | Type | Description |
|-------|------|-------------|
| run_options | Object | Container for test execution options |
| topomgmt | String | Topology management mode: "manual" or "automatic" |
| retry_count | Integer | Number of retry attempts for failed test packages |
| run_type | List | Test execution scope/profile (e.g., "demo", "full", "custom") |
| run_tags | List | Tags to categorize or filter test runs (e.g., "tqa", "regression") |
| failed_test_analysis_byAI | Boolean | Whether to analyze failed tests with AI |
| ai_platform | String | AI platform for test analysis (gemini, openai, deepseek, claude) |
| config_validation | Boolean | Whether to validate device configuration before testing |
| use_preset_cli | Boolean | Whether to use predefined CLI commands for device control |
| preset_clis | List | Predefined CLI commands for device operations |
| preset_cli.name | String | Name of the preset CLI command |
| preset_cli.command | String | The actual command to execute |

### Test Variables

| Field | Type | Description |
|-------|------|-------------|
| modified_testVars | Object | Custom test variables to override default values |
| wanInterface | String | WAN interface identifier |
| lanInterface | String | LAN interface identifier |
| tr69DeviceSn | String | TR-069 device serial number |
| tr69DeviceOui | String | TR-069 device OUI (Organizationally Unique Identifier) |

## Alternative Run Types

As shown in the comments below, there are different ways to configure test runs:

| Run Type | Description |
|----------|-------------|
| basic | Runs a predefined minimal set of tests |
| full | Runs the complete test suite |
| custom | Runs a custom set of tests defined in the specified test list file |

## Best Practices

- Use clear, descriptive filenames following the naming convention
- Include accurate firmware information to ensure proper validation
- Set appropriate retry counts based on test stability
- Use tags to categorize test runs for reporting and analysis
- Override only the necessary test variables in modified_testVars
- Include comments to explain non-standard configurations
- Store test lists in separate files for better organization and reuse