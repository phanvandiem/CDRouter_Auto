## CDRouter Jenkins Automation

This project automates the process of running CDRouter test packages, managing device firmware, and generating reports for broadband device validation. It is designed for use in a CI/CD environment (such as Jenkins) and supports advanced features like AI-based test log analysis.


### Logical Flow Diagram
![Logical Flow Diagram](./logical_diagram.png)
```plantuml
@startuml
start
:Load Run Config;
:Load Device & Test Config;
if (Firmware Upgrade?) then (yes)
	:Download firmware;
	:Upgrade Firmware;
	if (Upgrade FW Success?) then (yes)
	    if (Version validation?) then (yes)
	        :Validate;
	    else (no)
	        :Skip Version validation;
	    endif
	else (no)
	    stop
	endif
else (no)
	:Skip Upgrade;
endif
:Load Pre-Configuration;
:Connect to CDRouter;
if (Connect success) then (yes)
    repeat
    	:Validate/Update Test Vars (Optional);
    	repeat
    	    :Run Test Package;
    	    if (Run sucess?) then (yes)
    	        break
    	    else (no)
    	        :Retrycount increment;
    	    endif
    	repeat while (retrycount < \nRetry max) is (yes) not (no)
    	:Export Results (CSV, Excel);
    	if (issue analysis by AI?) then (yes)
    	    :Analyze failed items with AI;
    	else (no)
    	    break
    	endif
    repeat while (More Test Packages?) is (yes) not (no)
    stop
else (no)
    stop
@enduml
```

### High-Level Flow

1. **Configuration Loading**
	- Loads a YAML run configuration from the `run/` directory.
	- Loads device-specific configuration and test variables from `test_data/`.

2. **Device & Test Preparation**
	- Loads device info and test list for the run.
	- Optionally upgrades device firmware if enabled in the config.
	- Handles pre-configuration steps (e.g., factory reset, reboot, custom device config).

3. **CDRouter Integration**
	- Connects to a CDRouter server using the `cdrouter` Python API.
	- Validates and updates test variables for each test package.
	- Runs test packages, optionally with custom/modified test variables.

4. **Result Handling & Reporting**
	- Exports test results as CSV and merges them into Excel reports in `reports/`.
	- Optionally analyzes failed tests using AI (Google Gemini, etc.) and appends issue reports to Word documents.

### Key Components

- `scripts/main.py`: Main entry point, orchestrates the full test flow.
- `lib/cdrtConnector.py`: Handles CDRouter API integration and device management.
- `lib/OneWeb.py`: API for interacting with OneWeb devices.
- `lib/config_loader.py`: Loads YAML configs, supports !include, and preserves YAML string/boolean intent.
- `scripts/config_utils.py`: Utilities for config parsing, test list selection, and variable management.
- `test_data/`: Device-specific YAMLs for test variables and device info.
- `run/`: Run configuration YAMLs for each test session.
- `reports/`: Output directory for generated reports.

### Developer Workflow

1. Place or update run configuration YAML in `run/`.
2. Place or update device/test YAMLs in `test_data/<device>/`.
3. Run the main script: `python scripts/main2.py` (or via Jenkins pipeline).
4. Review results in `reports/` (Excel, Word, CSV).

### Notable Conventions & Patterns

- All YAML loading uses a custom loader to ensure 'yes'/'no' are strings, 'true'/'false' are booleans.
- Test variables are validated and updated per-package before each run.
- Pre-configuration steps are handled before each test package, with special handling for reboot/factory reset.
- AI log analysis is optional and controlled via run config.
- All output artifacts are organized by device in `reports/`.

### Dependencies

- Python 3.10+
- `cdrouter` Python API
- `python-docx`, `openpyxl`, `pandas`, `PyYAML`, `requests`, `dotenv`, and others (see `requirements.txt`)

---
For more details, see the code in `scripts/main2.py` and supporting modules in `lib/` and `scripts/`.
