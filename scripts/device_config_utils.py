# -*- coding: utf-8 -*-
# import libraries
from asyncio import subprocess
import hashlib
import os
import sys
from pathlib import Path

import urllib3
import yaml
from dotenv import load_dotenv

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Add parent directory to Python path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT_DIR)

from lib.cdrtConnector import cdrtConnector

# import internal libraries
from lib.config_loader import load_run_configs
from lib.OneWeb import OneWeb

from .config_utils import *

# Load environment variables
from .system_variables import *
from .utils import *


def set_dev_config(run_config: dict, cdrtconnector: object, devcfg_section: str) -> bool:
    """Set common device configuration."""
    devinfo = get_device_info(run_config)
    devcfg = get_device_config(run_config)
    devlogin = get_dev_login_credentials(run_config)
    print(f"DEBUG: Device login credentials: {devlogin}")
    if not devcfg or devcfg_section not in devcfg:
        print("Device config is missing...or config session is not defined in the config list.")
        return False
    devcfg_data = devcfg[devcfg_section]
    devcfg_func = devcfg_data.get("functionName")
    del devcfg_data["functionName"]
    if devcfg_data != {}:
        print_json(devcfg_data, f"Device configuration data for section: {devcfg_section}")
    print(f"Setting device configuration for section: {devcfg_section}\n")
    try:
        cdrtdevname = get_cdrt_device_name(devinfo)
        devapi = get_dev_mgmt_api(devinfo)
        devconn = cdrtconnector.connect_device(cdrtdevname)
        if not devconn:
            print("Device connection failed. Please check the device configuration.")
            return False

        if devapi.lower() == "oneweb":
            print("Using OneWeb API for device configuration.")
            devWeb = OneWeb(
                ip=CDROUTER_IP,
                user=devlogin.get("username"),
                passwd=devlogin.get("password"),
                http_port=devconn.proxy_port,
                base64_encoded=devlogin.get("base64_encoded", True)
            )
        # Uncomment the following lines if you want to use ZNIDWeb or CxWeb APIs
        # elif devapi.lower() == "znidweb":
        #     print("Using ZNIDWeb API for device configuration.")
        #     # Initialize ZNIDWeb here if needed
        # elif devapi.lower() == "cxweb":
        #     print("Using CxWeb API for device configuration.")
        #     # Initialize CxWeb here if needed
        else:
            print(
                f"Unsupported API type: {devapi}. Please check the device configuration."
            )
            return False
        # Process the device configuration data
        if "list_items" in devcfg_data:
            for item in devcfg_data["list_items"]:
                if isinstance(item, dict):
                    print(f"Processing item in {devcfg_section}: {item}")
                    if hasattr(devWeb, devcfg_func):
                        print(f"Calling function {devcfg_func}....")
                        getattr(devWeb, devcfg_func)(**item)
                    else:
                        print(f"Function {devcfg_func} not found in OneWeb class.")
                else:
                    print(f"Invalid item format in {devcfg_section}: {item}")
            devWeb.__logout__()
        else:
            if hasattr(devWeb, devcfg_func):
                getattr(devWeb, devcfg_func)(**devcfg_data)
                devWeb.__logout__()
            else:
                print(f"Function {devcfg_func} not found in OneWeb class.")
        return True
    except Exception as e:
        print(f"Error setting device configuration: {e}")
        return False


# Function to set preset CLI commands
def set_preset_cli_commands(run_config: dict) -> bool:
    """Set preset CLI commands for device configuration."""
    run_options = run_config.get("run_options", {})
    use_preset_cli = run_options.get("use_preset_cli", False)
    if not use_preset_cli:
        print("Preset CLI commands are not enabled in the run configuration.")
        return True
    preset_clis = run_options.get("preset_clis", [])
    if not preset_clis:
        print("No preset CLI commands found in the configuration. Skipping execution.")
        return True
    print_json(preset_clis, "Preset CLI Commands")

    # Using a subprocess call to execute the preset CLI commands
    for command in preset_clis:
        print(f"Executing command: {command['command']}")
        subprocess.run(command['command'], shell=True)

    return True