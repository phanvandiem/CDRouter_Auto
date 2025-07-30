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
3. Run the main script: `python scripts/main.py` (or via Jenkins pipeline).
4. Review results in `reports/` (Excel, Word, CSV).

### Step-by-Step Execution at local machine 
1. **Prerequisites**: Ensure you have Python 3.10+ installed, git and vscode editor (optional).
   - Install Python from [python.org](https://www.python.org/downloads/).
   - Install git from [git-scm.com](https://git-scm.com/downloads).
   - Optionally, install Visual Studio Code from [code.visualstudio.com](https://code.visualstudio.com/).

2. **Clone the Repository**: Ensure you have the latest code.
   ```bash
   git clone https://bitbucket.dasanns.com/scm/ats/cdrouter-automation.git
   ```
   
3. **Create a Virtual Environment** (optional but recommended):
   ```bash
   cd cdrouter-automation
   python -m venv .venv
   ```
   Activate the virtual environment:
   ```bash
   source .venv/bin/activate  # On Linux/Mac
   ```
   or for Windows:
   ```bash
   `.venv\Scripts\activate`
   ```
   or in VSCode terminal (PowerShell), you can use:
   ```bash
   & D:\cdrouter-automation\.venv\Scripts\Activate.ps1 
   ```

4. **Install Dependencies**: Use `pip` to install required packages.
   ```bash
   pip install -r requirements.txt
   ```

5. **Set Environment Variables**: Create a `.env` file in the root directory with necessary configurations (e.g., CDRouter API credentials).
   ```plaintext
	CDROUTER_BASE_URL=http://10.72.203.99/
	CDROUTER_TOKEN=48914299
	CDROUTER_IP=10.72.203.99
	APPLE_IP=10.55.2.202
	GOOGLEAI_API_KEY=your_google_ai_api_key
	OPENAI_API_KEY=your_openai_api_key
	DEEPSEEK_API_KEY=your_deepseek_api_key
	CLAUDE_API_KEY=your_claude_api_key
	EMAIL_SENDER=your_gmail_address@gmail.com
	EMAIL_APP_PASSWORD=your_gmail_app_password # Generate this from your Google account security settings
	EMAIL_RECIPIENTS=list_of_recipients_emails_separated_by_commas # e.g., recipient1@example.com,recipient2@example.com
   ```

6. **Prepare Configuration**: Place your run configuration YAML in the `run/` directory and device-specific YAMLs in `test_data/<device>/`.

7. **Run the Automation**: Execute the main script
   ```bash
   python -m scripts.main  # Use the latest configuration
   ```
   or
   ```bash
   python -m scripts.main yaml_filename.yaml # Specify a particular YAML file
   ```
8. **Review Results**: Check the `reports/` directory for generated reports after the run completes.

### Step-by-Step Execution at Jenkins
1. **Clone the Repository**: Clone the source code branch that is dedicated for Jenkins automation. (currently `develop` branch)
   ```bash
   git clone -b develop https://bitbucket.dasanns.com/scm/ats/cdrouter-automation.git
   ```

2. **Prepare Configuration**: Place your run configuration YAML in the `run/` directory.
   - Ensure the YAML file is named appropriately (e.g., `run_20250722_01_KeralaVision_H660GM-A.yaml`).
   - Place device-specific YAMLs in `test_data/<device>/` (if not exits)

3. **Commit Changes**: Commit any changes to the current branch.
   ```bash
   git add .
   git commit -m "JIRA-KEY (ACTM-XXX) Update run configuration and device YAMLs"
   ```

4. **Push Changes**: Push the changes to the remote repository.
   ```bash
   git push origin develop
   ```

5. **Trigger Jenkins Job**:
   - After pushing the changes, Jenkins will automatically trigger the job (with polling SCM every 3 minutes).
   - Alternatively, you can manually trigger the job from the Jenkins dashboard.
   - Please note that the Jenkins job is configured to run the latest YAML file in the `run/` directory.
   - If there is no change under run/ directory, it will trigger the job but not execute the tests. You can check the Jenkins console output for details.

6. **Monitor the Job**:
   - You can monitor the job progress in Jenkins. The console output will show the execution steps and any errors encountered.
   - After the job completes, it will generate reports and attach them to the Jenkins job's artifacts and send an email notification to the configured recipients.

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
For more details, see the code in `scripts/main.py` and supporting modules in `lib/` and `scripts/`.
