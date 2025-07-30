# -*- coding: utf-8 -*-
# import libraries
from lib.cdrtConnector import cdrtConnector

# import internal libraries
from lib.config_loader import load_run_configs
from lib.OneWeb import OneWeb
from .config_utils import *
from .system_variables import *
from .utils import *
from pathlib import Path
from dotenv import load_dotenv
import hashlib
import os
import sys
import time
import urllib3
import yaml

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Add parent directory to Python path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT_DIR)


def get_firmware_auto_upgrade(config: dict = None) -> bool:
    """Check if firmware auto upgrade is enabled in the configuration."""
    if not config or "auto_upgrade_fw" not in config:
        return False
    return config.get("auto_upgrade_fw", False)


def get_firmware_information(config: dict = None) -> str | None:
    """Get the firmware information from the configuration."""
    if not config or "firmware_info" not in config:
        print("Firmware information not specified in the configuration.")
        return None

    firmware_info = config["firmware_info"]
    version = firmware_info.get("version", "")
    location = firmware_info.get("location", "")
    filename = firmware_info.get("filename", "")
    checksum = firmware_info.get("md5checksum", "").strip().lower()

    if not location or not filename:
        print("Firmware location or filename missing in the configuration.")
        return None

    url = f"{location}{filename}"
    # url = url.replace("artifact.dasanns.com", APPLE_IP or "")
    # url = url.replace("http://", "https://")
    return version, filename, url, checksum


def download_firmware(firmware_url: str, save_dir: str) -> str | None:
    """Download firmware from the specified URL and save it to the given directory."""
    from urllib.parse import urlparse

    import requests

    # Create firmware directory if it doesn't exist
    os.makedirs(save_dir, exist_ok=True)
    # Extract filename from URL
    filename = os.path.basename(urlparse(firmware_url).path)
    save_path = os.path.join(save_dir, filename)
    try:
        response = requests.get(firmware_url, verify=False)
        if response.status_code == 200:
            with open(save_path, "wb") as f:
                f.write(response.content)
            print(f"Firmware downloaded successfully to {save_path}")
            return os.path.abspath(save_path)
        else:
            print(f"Failed to download firmware from {firmware_url}")
            return None
    except Exception as e:
        print(f"Error downloading firmware: {e}")
        return None


def download_firmware_and_validate(save_dir: str, config: dict = None) -> str | None:
    """Download firmware from the configuration and validate it."""
    fwversion, fwname, firmware_url, checksum = get_firmware_information(config)
    if not firmware_url:
        print("Firmware URL is not valid.")
        return None
    if not save_dir:
        save_dir = os.path.join(ROOT_DIR, "firmware")

    downloaded_file = download_firmware(firmware_url, save_dir)

    if downloaded_file:
        if checksum:
            print("checksum is: ", checksum)
            # Validate checksum
            with open(downloaded_file, "rb") as f:
                file_data = f.read()
                file_checksum = hashlib.md5(file_data).hexdigest()
                print("Downloaded firmware checksum is: ", file_checksum)
                if file_checksum == checksum:
                    print("Firmware downloaded and validated successfully.")
                    return downloaded_file
                else:
                    print("Checksum validation failed.")
                    return None
        else:
            print("No checksum provided, skipping validation.")
            return downloaded_file
    else:
        print("Failed to download firmware.")
        return None


def device_upgrade_firmware(
    run_config: dict, cdrtconnector: object, fwname: str, firmware_path: str
) -> bool:
    """Upgrade the firmware on the CDRouter device."""
    devinfo = get_device_info(run_config)
    cdrtdevname = get_cdrt_device_name(devinfo)
    devlogin = get_dev_login_credentials(run_config)
    devapi = get_dev_mgmt_api(devinfo)
    try:
        devconn = cdrtconnector.connect_device(cdrtdevname)
        if not devconn:
            sys.exit("Device connection failed. Please check the device configuration.")
        else:
            print("Device connection established successfully.")
            if devapi.lower() == "oneweb":
                print("Using OneWeb API for firmware upgrade.")
                devWeb = OneWeb(
                    ip=CDROUTER_IP,
                    user=devlogin.get("username"),
                    passwd=devlogin.get("password"),
                    http_port=devconn.proxy_port,
                    base64_encoded=devlogin.get("base64_encoded", True)
                )

            # Uncomment the following lines if you want to use CxWeb or ZNIDWeb
            # elif devapi.lower() == "cxweb":
            #     print("Using CxWeb API for firmware upgrade.")
            # elif devapi.lower() == "znidweb":
            #     print("Using ZNIDWeb API for firmware upgrade.")
            else:
                print(
                    f"Unsupported management API: {devapi}. Please check the device configuration."
                )
                return False
            # Perform firmware upgrade
            print(
                f"Upgrading firmware for device: {cdrtdevname} with firmware: {firmware_path}"
            )
            devWeb.ont_pre_upgrade_firmware(filename=fwname)
            time.sleep(1)
            devWeb.ont_upgrade_firmware(filename=fwname, filepath=firmware_path)
            print("Waiting for the device to reboot and come online...")
            countdown_with_eta(120)  # Wait for 2 minutes
            loginurl = f"http://{CDROUTER_IP}:{devconn.proxy_port}/login"
            retry_max = 5
            retry_count = 1
            while not check_http_reachable(loginurl):
                print("Waiting for the device to come online..., attempt:", retry_count)
                time.sleep(5)
                retry_count += 1
                if retry_count > retry_max:
                    print("Max retries reached. Device did not come online.")
                    return False
            if check_http_reachable(loginurl):
                print("Device is back online after firmware upgrade.")
                return True

    except Exception as e:
        print(f"Cannot connect to CDRouter: {e}")
        return False


def validate_firmware_version(
    run_config: dict, cdrtconnector: object, fwversion: str
) -> bool:
    """Validate the firmware version on the device."""
    devinfo = get_device_info(run_config)
    cdrtdevname = get_cdrt_device_name(devinfo)
    devlogin = get_dev_login_credentials(run_config)
    devapi = get_dev_mgmt_api(devinfo)
    try:
        devconn = cdrtconnector.connect_device(cdrtdevname)
        if not devconn:
            sys.exit("Device connection failed. Please check the device configuration.")
        else:
            print("Device connection established successfully.")
            if devapi.lower() == "oneweb":
                print("Using OneWeb API for firmware version validation.")
                devWeb = OneWeb(
                    ip=CDROUTER_IP,
                    user=devlogin.get("username"),
                    passwd=devlogin.get("password"),
                    http_port=devconn.proxy_port,
                )
            # Uncomment the following lines if you want to use CxWeb or ZNIDWeb
            # elif devapi.lower() == "cxweb":
            #     print("Using CxWeb API for firmware version validation.")
            # elif devapi.lower() == "znidweb":
            #     print("Using ZNIDWeb API for firmware version validation.")
            else:
                print(
                    f"Unsupported management API: {devapi}. Please check the device configuration."
                )
                return False
            # Validate firmware version
            current_version = devWeb.get_firmware_version()
            if current_version == fwversion:
                print(
                    f"Firmware {current_version} is successfully upgraded on device {cdrtdevname}."
                )
                return True
            else:
                print(
                    f"Firmware version mismatch. Expected: {fwversion}, Found: {current_version}"
                )
                return False

    except Exception as e:
        print(f"Error validating firmware version: {e}")
        return False
