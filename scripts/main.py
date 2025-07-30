# -*- coding: utf-8 -*-
# import libraries
from .ai_analysis import *
from .config_utils import *
from .device_config_utils import *
from .firmware_utils import *
from .system_variables import *
from .utils import *
from .sending_email import send_email_via_gmail

# import internal libraries
from lib.cdrtConnector import cdrtConnector
from lib.config_loader import load_run_configs
from lib.OneWeb import OneWeb

import hashlib
import os
import sys
from datetime import datetime
from pathlib import Path

import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# Add parent directory to Python path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT_DIR)


def load_and_validate_config(config_file="auto"):
    """Load and validate the run configuration."""
    print_level(1, "Starting CDRouter Test Automation Script")

    # Get the master configuration with specific run configuration file
    if config_file == "auto":
        master_run_config = get_run_config()
    else:
        master_run_config = get_run_config(config_file)

    if not master_run_config:
        print_level(2,
            "Failed to load the run configuration. Stop the test immediately. " \
            "Please check the configuration file."
        )
        return None, None, None

    dev_relative_path = get_device_relative_path(master_run_config)
    dev_report_path = os.path.join(ROOT_DIR, "reports", dev_relative_path)

    return master_run_config, dev_relative_path, dev_report_path


def extract_run_options(master_run_config):
    """Extract run options from configuration."""
    run_options = master_run_config.get("run_options", {})

    retry_count = run_options.get("retry_count", 1)
    run_tags = run_options.get("run_tags", [])
    config_validation = run_options.get("config_validation", False)
    failed_test_analysis_byAI = run_options.get("failed_test_analysis_byAI", False)
    use_preset_cli = run_options.get("use_preset_cli", False)

    if not failed_test_analysis_byAI:
        print_level(
            2,
            "AI analysis for failed tests is disabled in the run configuration. Skipping AI analysis.",
        )
        ai_platform = None
    else:
        ai_platform = run_options.get("ai_platform", "gemini")
        print_level(
            2,
            f"AI analysis for failed tests is enabled in the run configuration. Using {ai_platform} for analysis.",
        )

    return (
        retry_count,
        run_tags,
        config_validation,
        failed_test_analysis_byAI,
        ai_platform
    )


def load_device_and_test_config(master_run_config):
    """Load device information and test configuration."""
    print_level(1, "Loading test run configuration and device information")

    print_level(2, "Loading Device Information from YAML...")
    master_device_info = get_device_info(master_run_config)
    print_json(master_device_info, "Device Info")
    cdrt_devicename = get_cdrt_device_name(master_device_info)
    print_level(3, f"CDRouter Device Name: {cdrt_devicename}\n")

    print_level(2, "Loading Device Configuration from YAML...")
    master_device_config = get_device_config(master_run_config)
    print_json(master_device_config, "Device Config")

    print_level(2, "Loading Target Test List from base on run_type...")
    master_test_list = get_test_list(master_run_config)
    print_json(master_test_list, "Target Test List")

    print_level(2, "Loading Custom Test Variables from YAML...")
    custom_testvars = get_customized_testvars(master_run_config)

    print_level(2, "Loading Modified Test Variables from YAML...")
    modifiedTestvars = convert_modified_testvars(
        get_modified_testvars(master_run_config)
    )

    return (
        master_device_info,
        master_device_config,
        master_test_list,
        custom_testvars,
        modifiedTestvars,
    )


def setup_cdrouter_connection():
    """Establish connection with CDRouter."""
    print_level(1, "Establishing connection with CDRouter...")
    try:
        cdrtconnector = cdrtConnector(CDROUTER_BASE_URL, CDROUTER_TOKEN)
        return cdrtconnector
    except Exception as e:
        print(f"Cannot connect to CDRouter: {e}")
        sys.exit(1)


def perform_firmware_upgrade(master_run_config, master_device_info, cdrtconnector):
    """Handle firmware upgrade process."""
    print_level(1, "Starting firmware upgrade...")
    fwauto_upgrade = get_firmware_auto_upgrade(master_run_config)
    if not fwauto_upgrade:
        print_level(
            2,
            "Firmware auto upgrade is disabled in the configuration. Skipping firmware upgrade.",
        )
        return True
    fwversion, fwname, fwurl, fwchecksum = get_firmware_information(master_run_config)
    print_level(2, f"Downloading firmware from URL: {fwurl}")

    downloaded_fwpath = download_firmware_and_validate(
        os.path.join(ROOT_DIR, "firmware"), master_run_config
    )
    print_level(3, f"Firmware downloaded to: {downloaded_fwpath}")

    print_level(2, "Starting firmware upgrade on the device...")
    fwupgrade = device_upgrade_firmware(
        master_run_config, cdrtconnector, fwname, downloaded_fwpath
    )

    if not fwupgrade:
        print("Firmware upgrade failed.")
        return False

    # Validate firmware version if specified
    if fwversion and fwversion != "":
        print_level(2, "Validating firmware version after upgrade.....")
        if not validate_firmware_version(master_run_config, cdrtconnector, fwversion):
            print_level(
                3,
                "Firmware version validation failed. Please check the firmware upgrade.",
            )
            return False
        else:
            cdrt_devicename = get_cdrt_device_name(master_device_info)
            print_level(
                3,
                f"Firmware {fwversion} is successfully upgraded on device {cdrt_devicename}.",
            )
    else:
        print_level(
            3,
            "Firmware version is not specified in the configuration. Skipping firmware version validation.",
        )
    print_level(2, "Firmware upgrade completed successfully.")
    # Clean up firmware file
    print_level(2, f"Removing firmware file: {downloaded_fwpath}")
    if os.path.exists(downloaded_fwpath):
        os.remove(downloaded_fwpath)
        print_level(3, f"Firmware file removed successfully: {downloaded_fwpath}")

    return True


def handle_pre_configuration(test, master_run_config, cdrtconnector):
    """Handle pre-configuration for a test package."""
    pkgname = test.get("name")
    print_level(2, f"Checking pre-configuration for package: {pkgname}")

    preconfiglist = test.get("pre_config", [])
    # If no pre-configuration is found, skip the pre-configuration step
    if not preconfiglist or preconfiglist == []:
        print_level(2, f"No pre-configuration found for package: {pkgname}. Skipping pre-configuration.")
        return

    print_level(2, f"Running pre-configuration for the test package {pkgname}")

    # Handle special configurations that require reboot
    for precfg in preconfiglist[
        :
    ]:  # Use slice to avoid modifying list during iteration
        if precfg.get("name") in ["restore_factory_default", "reboot_device"]:
            print(f"Running {precfg.get('name')}...")
            set_dev_config(
                run_config=master_run_config,
                cdrtconnector=cdrtconnector,
                devcfg_section=precfg.get("name"),
            )
            preconfiglist.remove(precfg)
            print_level(3, "Waiting for the device to stabilize after reboot or factory reset....")
            countdown_with_eta(180)

    print_json(preconfiglist, "Remaining Pre-Configuration List")

    # Handle remaining configurations
    for precfg in preconfiglist:
        print_level(3, f"Running pre-configuration: {precfg.get('name')}")
        set_dev_config(
            run_config=master_run_config,
            cdrtconnector=cdrtconnector,
            devcfg_section=precfg.get("name"),
        )
        time.sleep(5)  # Wait for the device to stabilize after each configuration


def validate_package_config(cdrtconnector, pkgname, custom_testvars, config_validation):
    """Validate package configuration and test variables."""
    if config_validation:
        print_level(2, "Configuration validation is enabled. Validating configuration...")
        print_level(2, f"Validating and updating custom testvars for package: {pkgname}")

        if custom_testvars:
            cdrtconnector.validate_and_update_testvars(pkgname, custom_testvars)
        else:
            print(f"No custom test variables found for package: {pkgname}. Using default test variables.")
    else:
        print_level(2, "Configuration validation is disabled. Skipping configuration validation.")

    # Make sure the package configuration is valid
    print_level(2, f"Validating configuration and analyzing package: {pkgname}")
    if not cdrtconnector.package_check_config_and_analyze(pkgname):
        print(f"Configuration for package {pkgname} is not valid. Please check the errors")
        return False

    print(f"Configuration for package {pkgname} is valid. Proceeding with the test.")
    return True


def analyze_failed_tests(cdrtconnector, job, pkgname, dev_report_path, ai_platform):
    """Analyze failed tests using AI."""
    print_level(2, f"Start analyzing test logs for package: {pkgname}")

    failed_tests = cdrtconnector.get_failed_tests_with_resultid(job.result_id)

    for idx in failed_tests:
        print_level(3, f"Analyzing logs for failed test id: {idx}")
        test_desc = cdrtconnector.get_test_description(job.result_id, idx)
        test_logs = cdrtconnector.get_test_logs(job.result_id, idx)

        issue_analysis = analyze_failed_test(test_desc, test_logs, ai_platform)
        issue_analysis["test_package"] = pkgname
        issue_analysis["summary_result_url"] = (
            f"{CDROUTER_BASE_URL}results/{job.result_id}"
        )
        issue_analysis["result_id"] = job.result_id
        issue_analysis["test_id"] = idx
        issue_analysis["result_url"] = (
            f"{CDROUTER_BASE_URL}results/{job.result_id}/test/{idx}"
        )

        doc_filename = f"issue_report_{pkgname}_{job.result_id}.docx"
        print_level(3, f"Appending issue report to Word document: {doc_filename}")
        append_issue_report_to_word(
            os.path.join(dev_report_path, doc_filename),
            issue_analysis,
        )
        print_level(
            3,
            "Wait for a while to avoid rate limit of using Google Gemini API free tier",
        )
        time.sleep(15)  # Sleep for 15 seconds to avoid rate limit


def run_test_package(
    test,
    cdrtconnector,
    modifiedTestvars,
    run_tags,
    dev_report_path,
    failed_test_analysis_byAI,
    ai_platform,
):
    """Run a single test package."""
    pkgname = test.get("name")
    print_level(2, f"Start running CDRouter tests for package: {pkgname}")

    # Run the CDRouter tests
    print_level(2, "Running CDRouter with provided modified test variables")
    print_json(modifiedTestvars, "Modified Test Vars")

    run_opts = {"testvars": modifiedTestvars, "tags": run_tags}
    job, result = cdrtconnector.package_run_with_options(pkgname, opts=run_opts)

    # Print the result summary and export the result
    if result.status == "error":
        print(f"Test package {pkgname} is error with details: {result.result}")
        return False, None, None

    print_level(
        2, f"Test package {pkgname} status is {result.status}. Result: {result.result}"
    )
    print_level(3, "Printing result summary and exporting the result...")

    cdrtconnector.print_result_summary(job, result)
    cdrtconnector.export_result(
        job,
        result,
        reportpath=dev_report_path,
        filename=f"results_{pkgname}_{job.result_id}.csv",
    )

    if failed_test_analysis_byAI:
        analyze_failed_tests(cdrtconnector, job, pkgname, dev_report_path, ai_platform)
    else:
        print_level(
            2,
            "Skipping AI analysis for failed tests as it is not enabled in the run configuration.",
        )

    return True, job, result


def generate_final_report(dev_report_path, dev_relative_path):
    """Generate final Excel report with statistics."""
    print_level(1, "All test packages completed.")
    print_level(2, "Merging results into a single Excel file...")

    reportdate = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_filename = f"test_results_{dev_relative_path}_{reportdate}.xlsx"
    print_level(3, f"Report filename: {report_filename}")

    merge_csvs_to_excel(dev_report_path, os.path.join(dev_report_path, report_filename))
    make_report_statistics(os.path.join(dev_report_path, report_filename))


def send_email_notification(run_config, dev_report_path):
    """Send email notification with the final report."""
    
    run_options = run_config.get("run_options", {})
    if not run_options.get("email_notification", False):
        print_level(2, "Email notification is disabled in the configuration. Skipping email notification.")
        return
    print_level(1, "Sending email notification with the final report...")

    subject = f"CDRouter Test Automation Report - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    body = (
        "The CDRouter test automation run has completed successfully.\n\n"
        "Please find the attached report for details."
    )
    # Attach all files in the dev_report_path that end with .xlsx and .docx
    attachments = [
        os.path.join(dev_report_path, f)
        for f in os.listdir(dev_report_path)
        if f.endswith(".xlsx") or f.endswith(".docx")
    ]

    send_email_via_gmail(
        subject=subject,
        body=body,
        attachments=attachments
    )

def main():
    """Main function to execute the script."""
    # Check if arguments are provided
    if len(sys.argv) > 1:
        print_level(2, "Config filename is given. Using provided configuration.")
        config_file = sys.argv[1]
    else:
        print_level(2, "No arguments provided. Using the latest configuration file (sorted by name).")
        config_file = "auto"
    # Load and validate configuration
    master_run_config, dev_relative_path, dev_report_path = load_and_validate_config(config_file=config_file)
    if not master_run_config:
        return

    # Extract run options
    retry_count, run_tags, config_validation, failed_test_analysis_byAI, ai_platform = (
        extract_run_options(master_run_config)
    )

    # Load device and test configuration
    (
        master_device_info,
        master_device_config,
        master_test_list,
        custom_testvars,
        modifiedTestvars,
    ) = load_device_and_test_config(master_run_config)

    # Setup CDRouter connection
    cdrtconnector = setup_cdrouter_connection()

    # Perform firmware upgrade
    if not perform_firmware_upgrade(
        master_run_config, master_device_info, cdrtconnector
    ):
        return

    # Run tests
    for test in master_test_list:
        cur_runcount = 0
        while cur_runcount < retry_count:
            pkgname = test.get("name")
            print_level(1, "Starting test package: " + pkgname)

            # Validate package configuration
            if not validate_package_config(
                cdrtconnector, pkgname, custom_testvars, config_validation
            ):
                continue

            # Handle pre-configuration
            handle_pre_configuration(test, master_run_config, cdrtconnector)
            # Check if preset CLI commands are enabled
            set_preset_cli_commands(master_run_config)

            # Run test package
            success, job, result = run_test_package(
                test,
                cdrtconnector,
                modifiedTestvars,
                run_tags,
                dev_report_path,
                failed_test_analysis_byAI,
                ai_platform,
            )

            if not success:
                cur_runcount += 1
                print_level(
                    2,
                    f"Retrying test package {pkgname} ({cur_runcount}/{retry_count})...",
                )
            else:
                break  # Success, exit retry loop

    # Generate final report
    generate_final_report(dev_report_path, dev_relative_path)

    # Send email notification
    send_email_notification(master_run_config, dev_report_path)
    
if __name__ == "__main__":
    main()
