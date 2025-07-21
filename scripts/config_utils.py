# -*- coding: utf-8 -*-
# import libraries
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

# Load environment variables
from .system_variables import *


def check_type_included(type_list: list, target_type: str) -> bool:
    """Check if the target type is included in the type list."""
    if not isinstance(type_list, list):
        raise TypeError("type_list must be a list")
    if not isinstance(target_type, str):
        raise TypeError("target_type must be a string")

    for item in type_list:
        if target_type.lower() in item.lower():
            return True
    return False


def get_the_latest_yaml_file(directory: str) -> str:
    """Get the latest YAML file in the specified directory based on the name pattern."""
    yaml_files = list(Path(directory).glob("*.yaml"))
    if not yaml_files:
        raise FileNotFoundError(f"No YAML files found in {directory}")
    # latest_file = max(yaml_files, key=lambda x: x.stat().st_mtime)
    latest_file = max(yaml_files, key=lambda x: x.name)
    return str(latest_file)


def load_latest_run_config() -> dict | None:
    """Load the most recent run configuration file from the 'run' directory."""
    run_dir = os.path.join(ROOT_DIR, "run")
    if not os.path.exists(run_dir):
        raise FileNotFoundError(f"Run directory {run_dir} does not exist.")

    try:
        latest_yaml_file = get_the_latest_yaml_file(run_dir)
        print(f"Loading run configuration from: {latest_yaml_file}")
        return load_run_configs(latest_yaml_file)
    except Exception as e:
        print(f"Error loading run configuration: {e}")
        return None


def get_run_config(runCfg=None) -> dict | None:
    run_dir = os.path.join(ROOT_DIR, "run")
    if runCfg is not None:
        # If a specific run configuration file is provided, load it directly
        run_config_path = os.path.join(run_dir, runCfg)
        if not os.path.exists(run_config_path):
            raise FileNotFoundError(
                f"Run configuration file {run_config_path} does not exist."
            )
        print(f"Using provided run configuration file: {run_config_path}")
        return load_run_configs(run_config_path)
    else:
        # If no specific run configuration file is provided, look for the latest one in the run directory
        return load_latest_run_config()


def get_test_list(config: dict = None) -> list | None:
    """Get the list of tests from the run configuration."""
    full_test_list = []
    target_test_list = []
    if config and "test_list" in config:
        full_test_list = config["test_list"]
        if "run_type" in config.get("run_options", {}):
            run_type = config["run_options"]["run_type"]
            if "full" in run_type:
                target_test_list = full_test_list
            else:
                for test in full_test_list:
                    for item in run_type:
                        if check_type_included(test.get("type", []), item):
                            if test not in target_test_list:
                                target_test_list.append(test)
                            else:
                                print(
                                    f"Test {test} already included in the target test list."
                                )
                if not target_test_list:
                    print(
                        "No tests found for the specified run type, using full test list."
                    )
                    target_test_list = full_test_list
        else:
            print("Run type not specified in the configuration, using full test list.")
            target_test_list = full_test_list
    else:
        print("Test list not found in the configuration.")
        return None

    return target_test_list


def get_test_data_path(config: dict = None) -> str | None:
    device_config_path = ""
    if config and "device_info" in config:
        device_config_path = "_".join(
            (
                config["device_info"].get("customer", ""),
                config["device_info"].get("model", ""),
            )
        )
        return os.path.join(ROOT_DIR, "test_data", device_config_path)
    else:
        print("Device information not found in the configuration.")
        return None


def get_device_relative_path(config: dict = None) -> str | None:
    device_config_path = ""
    if config and "device_info" in config:
        device_config_path = "_".join(
            (
                config["device_info"].get("customer", ""),
                config["device_info"].get("model", ""),
            )
        )
        return device_config_path
    else:
        print("Device information not found in the configuration.")
        return None


def get_device_info(config: dict = None) -> dict | None:
    config_dir = get_test_data_path(config)
    if not config_dir:
        print("No device configuration path found.")
        return None
    else:
        try:
            yaml_path = os.path.join(config_dir, "device_info.yaml")
            print(f"Loading device information from: {yaml_path}")
            config = load_run_configs(yaml_path)
            return config
        except Exception as e:
            print(f"Error loading device information: {e}")
            return None


def get_device_config(config: dict = None) -> dict | None:
    config_dir = get_test_data_path(config)
    if not config_dir:
        print("No device configuration path found.")
        return None
    else:
        try:
            yaml_path = os.path.join(config_dir, "device_config.yaml")
            print(f"Loading device configuration from: {yaml_path}")
            config = load_run_configs(yaml_path)
            return config
        except Exception as e:
            print(f"Error loading device configuration: {e}")
            return None


def get_cdrt_device_name(device_info: dict) -> str | None:
    """
    Retrieve the CDRT device name from the provided device information dictionary.
    Returns None if the required keys are missing.
    """
    if not isinstance(device_info, dict):
        return None
    device = device_info.get("device")
    if not isinstance(device, dict):
        return None
    return device.get("cdrt_devicename")


def get_dev_login_credentials(run_config: dict = None) -> dict | None:
    devinfo = get_device_info(run_config)
    device = devinfo.get("device", {})
    devlogin = devinfo['device'].get("mgmt_interface", {}).get("credentials", {})
    if not devlogin:
        print("No device login credentials found.")
        return None

    if devlogin.get("password", "") == "CHT_TEMPLATE":
        print("Using default CHT_TEMPLATE password, combination of modelname and serial number will be used.")
        if "modified_testVars" in run_config:
            modified_test_vars = run_config["modified_testVars"]
            if isinstance(modified_test_vars, dict):
                serial_number = modified_test_vars.get("tr69DeviceSn", "")
                if serial_number:
                    return {
                        "username": devlogin.get("username", ""),
                        "password": f"{device['model'].replace('-', '')[-4:].lower()}{serial_number[-4:].lower()}",
                    }
                else:
                    print("Serial number not found in modified test variables, using default credentials.")
                    return devlogin
    elif devlogin.get("password", "") == "SERIAL_NUMBER":
        print("Using SERIAL_NUMBER as password, please ensure it is set correctly in modifiedTestVars.")
        if "modified_testVars" in run_config:
            modified_test_vars = run_config["modified_testVars"]
            if isinstance(modified_test_vars, dict):
                serial_number = modified_test_vars.get("tr69DeviceSn", "")
                if serial_number:
                    return {
                        "username": devlogin.get("username", ""),
                        "password": f"{serial_number[:4]}{serial_number[-8:].lower()}",
                    }
                else:
                    print("Serial number not found in modified test variables, using default credentials.")
                    return devlogin
            else:
                print("Modified test variables are not in the expected dictionary format.")
                return devlogin
    else:
        print("Using provided device credentials (fixed password).")
        return devlogin

def get_dev_mgmt_api(device_info: dict) -> str | None:
    """
    Retrieve the management API type from the provided device information dictionary.
    Returns None if the required keys are missing.
    """
    if not isinstance(device_info, dict):
        return None
    device = device_info.get("device")
    if not isinstance(device, dict):
        return None
    return device["mgmt_interface"].get("api", "")


def get_modified_testvars(config: dict = None) -> dict | None:
    """
    Get the modified test variables from the run configuration.
    Returns a dictionary of test variables or None if not found.
    """
    if config and "modified_testVars" in config:
        test_vars = config["modified_testVars"]
        if isinstance(test_vars, dict):
            return test_vars
        else:
            print("Test variables are not in the expected dictionary format.")
            return None
    else:
        print("Test variables not found in the configuration.")
        return None


def convert_modified_testvars(modified_testvars: dict | None) -> dict | None:
    """
    Convert the modified test variables to the format expected by the CDRouter API.
    """
    if not modified_testvars:
        return None
    converted = []
    for key, value in modified_testvars.items():
        converted.append({"group": "main", "name": key, "value": value, "action": ""})
    return converted


def convert_raw_testvars(raw_testvars: dict | None) -> dict | None:
    """
    Convert the raw test variables to the format expected by the CDRouter API.
    """
    if not raw_testvars:
        return None
    converted = []
    for grp in raw_testvars:
        cur_grp = str(grp)
        for item in raw_testvars[grp]:
            # Check if item is a dictionary with the expected structure
            if isinstance(item, dict) and "name" in item and "value" in item:
                converted.append(
                    {
                        "group": cur_grp,
                        "name": str(item["name"]),
                        "value": str(item["value"]),
                    }
                )
            else:
                print(f"Invalid item in group {cur_grp}: {item}")
                print(
                    f"Expected dictionary with 'name' and 'value' keys, but got: {type(item)}"
                )
    return converted


def get_customized_testvars(config: dict = None) -> dict | None:
    """
    Get the customized test variables from the run configuration.
    Returns a dictionary of test variables or None if not found.
    """
    config_dir = get_test_data_path(config)
    if not config_dir:
        print("No customized testvarspath found.")
        return None
    else:
        try:
            yaml_path = os.path.join(config_dir, "customize_testvars.yaml")
            print(f"Loading customize test variables from: {yaml_path}")
            raw_testvars = load_run_configs(yaml_path)
            # print(f"Raw test variables loaded: {raw_testvars}")
            # Convert raw test variables to the expected format
            if raw_testvars:
                return convert_raw_testvars(raw_testvars)
            else:
                print("No customize test variables found in the configuration.")
                return None
        except Exception as e:
            print(f"Error loading customize test variables: {e}")
            return None
