#!/usr/bin/env python

import csv
import os
import sys
import time

import requests
from cdrouter import CDRouter
from cdrouter.configs import Testvar
from cdrouter.devices import Device
from cdrouter.jobs import Job
from dotenv import load_dotenv

from lib.OneWeb import OneWeb

from .utils import *

# Load environment variables
load_dotenv()
CDROUTER_IP = os.getenv('CDROUTER_IP')
base = os.getenv('CDROUTER_BASE_URL')
token = os.getenv('CDROUTER_TOKEN')
google_ai_api_key = os.getenv('GOOGLE_AI_API_KEY')

class cdrtConnector:
    def __init__(self, base, token):
        self.cdrt = CDRouter(base, token=token)
        self.base = base  # Store base URL for use in other methods
        self.token = token

    def connect_device(self, device_name):
        dev = self.cdrt.devices.get_by_name(device_name)
        if not dev:
            sys.exit("Device {} not found.".format(device_name))

        print('Connected to device ID {} - name {}'.format(dev.id, device_name))
        print('Checking connection is already configured or not...')

        if (dev.mgmt_url is not None and 
            dev.mgmt_interface is not None and 
            dev.mgmt_addr is not None and 
            dev.add_mgmt_addr and 
            dev.insecure_mgmt_url):
            
            print("Device management is ready to connect")
            self.cdrt.devices.connect(dev.id)
            devconn = self.cdrt.devices.get_connection(dev.id)
            print("Connecting to the device via proxy port, waiting for openning socket...")
            time.sleep(10)
            print("CDRouter is connecting device through port {}".format(devconn.proxy_port))
            return devconn
        else:
            print("Device management is not ready to connect. You need to update the device configuration")
            print("Current device configuration")
            print('{0:>20} : {1}'.format('Mgmt URL', dev.mgmt_url))
            print('{0:>20} : {1}'.format('Mgmt Interface', dev.mgmt_interface))
            print('{0:>20} : {1}'.format('Mgmt Addr', dev.mgmt_addr))
            print('{0:>20} : {1}'.format('Add Mgmt Addr', dev.add_mgmt_addr))
            print('{0:>20} : {1}'.format('Insecure Mgmt URL', dev.insecure_mgmt_url))
            return None

    def package_validate_by_id(self, package_id):
        """
        Validate a CDRouter test package by its ID.
        Args:
            package_id (str): ID of the package to validate
        Returns:
            Analysis object containing validation results
        """
        pkg = self.cdrt.packages.get(package_id)
        cfg = self.cdrt.configs.get(pkg.config_id)
        check = self.cdrt.configs.check_config(cfg.contents)
        print('Config contains {} error(s):'.format(len(check.errors)))
        for e in check.errors:
            print('    {}: {}'.format(e.lines, e.error))
        print('')

        if len(check.errors) == 0:
            analysis = self.cdrt.packages.analyze(pkg.id)
            print('{} of {} tests will be skipped:'.format(analysis.skipped_count, analysis.total_count))
            print('')
            for t in analysis.skipped_tests:
                print('    {} - {} >> {}'.format(t.name, t.skip_reason, t.skip_name))

    # Function to check configuration file and analyze for a package
    def package_check_config_and_analyze(self, package_name: str) -> bool:
        """
        Check the configuration file for a CDRouter test package.
        Args:
            package_name (str): Name of the package to check
        Returns:
            bool: True if configuration is valid, False otherwise
        """
        pkg = self.cdrt.packages.get_by_name(package_name)
        if not pkg:
            raise ValueError(f"Package {package_name} not found.")
        print('Checking configuration for package: {}'.format(pkg.name))
        cfg = self.cdrt.configs.get(pkg.config_id)
        check = self.cdrt.configs.check_config(cfg.contents)

        if len(check.errors) == 0:
            analysis = self.cdrt.packages.analyze(pkg.id)
            print('{} of {} tests will be skipped:'.format(analysis.skipped_count, analysis.total_count))
            print('')
            for t in analysis.skipped_tests:
                print('    {} - {} >> {}'.format(t.name, t.skip_reason, t.skip_name))
            return True
        else:
            print('Config contains {} error(s):'.format(len(check.errors)))
            for e in check.errors:
                print('    {}: {}'.format(e.lines, e.error))
            print('Configuration file is not valid. Please check the errors above.')
            return False

    # Function to validate a testVar is correct or not
    def validate_and_update_testvars(self, package_name: str, testvar: dict):
        """
        Validate a test variable for a CDRouter test package.
        Args:
            package_name (str): Name of the package
            testvar (dict): Test variable to validate
        Returns:
            bool: True if valid, False otherwise
        """
        pkg = self.cdrt.packages.get_by_name(package_name)
        if not pkg:
            raise ValueError(f"Package {package_name} not found.")

        cfg = self.cdrt.configs.get(pkg.config_id)
        for item in testvar:
            try:
                testvar_value = self.cdrt.configs.get_testvar(cfg.id, item['name'], item['group']).value
                if testvar_value == "":
                    print(f"Test variable {item['name']} is not used in the test package {package_name}.")
                    # go to the next item
                    continue
                if testvar_value == item['value']:
                    print('{0} {1:>25} --> OK'.format("testvar", item['name']))
                else:
                    print(f"Test variable {item['name']} is not valid for package {package_name}. Expected: {item['value']}, Found: {testvar_value}")
                    testvar_obj = Testvar(
                        group=item['group'],
                        name=item['name'],
                        value=item['value']
                    )
                    # update the testvar
                    self.cdrt.configs.edit_testvar(cfg.id, testvar_obj)
                    print(f"Updated test variable {item['name']} to {item['value']} for configuration {cfg.name}.")
            except Exception as e:
                print(f"Error validating test variable {item['name']} for package {package_name}: {e}")
        print("All test variables have been validated and updated if necessary.")

    # Function to run a package without options
    def package_run(self, package_name: str) -> tuple:
        """
        Run a CDRouter test package and wait for completion.
        Args:
            package_name (str): Name of the package to run   
        Returns:
            tuple: Job object and Result object
        """
        pkg = self.cdrt.packages.get_by_name(package_name)
        if not pkg:
            raise ValueError(f"Package {package_name} not found.")

        job = self.cdrt.jobs.launch(Job(package_id=pkg.id))

        # wait for job to be assigned a result ID
        while job.result_id is None:
            time.sleep(1)
            job = self.cdrt.jobs.get(job.id)

        # wait for job completion
        update = self.cdrt.results.updates(job.result_id, None)
        previous_progress = 0
        print('Waiting for job to complete...')
        print('This may take a while depending on the package size and number of tests.')
        while update:
            result = self.cdrt.results.get(job.result_id)
            if result.status in ['completed', 'stopped', 'error']:
                break
            if update.progress.progress != previous_progress:
                previous_progress = update.progress.progress
                print(f'Progress: {update.progress.progress}%')
            update = self.cdrt.results.updates(job.result_id, update.id)

        return job, result

    # Function to run a package with options
    def  package_run_with_options(self, package_name: str, opts: dict):
        """
        Run a CDRouter test package and wait for completion.
        Args:
            package_name (str): Name of the package to run
            opts (dict): Dictionary of options to pass to the package run
            opts can include:
                - testvars: List of Testvar objects
                - extra_cli_args: List of extra CLI arguments
                - tags: List of tags to apply to the job
                - begin_at: Starting test name
                - end_at: Ending test name
            below is an example of opts dictionary:
            opts = {
                "tags": ["abc", "xyz"],
                "begin_at": "cdrouter_http_100",
                "end_at": "cdrouter_https_301",
                "testvars": [
                    {
                    "group": "main",
                    "name": "tr69DeviceSn",
                    "value": "DSNW297A6E30",
                    "action": ""
                    }
                ],
                "extra_cli_args": "-testvar lanInterface=eth1 -testvar wanInterface=eth7"
            }
        """
        if not isinstance(opts, dict):
            raise ValueError("Options must be a dictionary. Can be an empty dictionary if no options are needed.")
        else:
            if 'testvars' in opts and not isinstance(opts['testvars'], list):
                raise ValueError("Testvars must be a list of Testvar objects.")
            if 'extra_cli_args' in opts and not isinstance(opts['extra_cli_args'], str):
                raise ValueError("Extra CLI arguments must be a string.")
            if 'tags' in opts and not isinstance(opts['tags'], list):
                raise ValueError("Tags must be a list of strings.")
            if 'begin_at' in opts and not isinstance(opts['begin_at'], str):
                raise ValueError("Begin at must be a string.")
            if 'end_at' in opts and not isinstance(opts['end_at'], str):
                raise ValueError("End at must be a string.")
            
        pkg = self.cdrt.packages.get_by_name(package_name)
        if not pkg:
            raise ValueError(f"Package {package_name} not found.")

        job = Job(package_id=pkg.id, options=opts)
        job = self.cdrt.jobs.launch(job)

        # wait for job to be assigned a result ID
        while job.result_id is None:
            time.sleep(1)
            job = self.cdrt.jobs.get(job.id)

        # wait for job completion
        update = self.cdrt.results.updates(job.result_id, None)
        previous_progress = 0
        print('Waiting for job to complete...')
        print('This may take a while depending on the package size and number of tests.')
        while update:
            result = self.cdrt.results.get(job.result_id)
            if result.status in ['completed', 'stopped', 'error']:
                break
            if update.progress.progress != previous_progress:
                previous_progress = update.progress.progress
                print(f'Progress: {update.progress.progress}%')
            update = self.cdrt.results.updates(job.result_id, update.id)

        return job, result
    
    def print_result_summary(self, job, result):
        """
        Print a summary of the test results.
        Args:
            result: Result object containing test status
        """
        result_url = f'{self.base}results/{job.result_id}'
        print('Test results:')
        print('')
        print('{0:>15} : {1}'.format('Summary',      result.result))
        print('{0:>15} : {1}'.format('Start',        result.created))
        print('{0:>15} : {1}'.format('Duration',     result.duration))
        print('{0:>15} : {1}'.format('Package',      result.package_name))
        print('{0:>15} : {1}'.format('Config',       result.config_name))
        print('{0:>15} : {1}'.format('Tags',         result.tags))
        print('{0:>15} : {1}'.format('Pass',         result.passed))
        print('{0:>15} : {1}'.format('Fail',         result.fail))
        print('')
        print('{0:>15} : {1}'.format('Test Report',  result_url))
        print('{0:>15} : {1}'.format('Test Summary', result_url + '/print'))
        print('')

    # Function to return the failed test id of a job
    def get_failed_tests(self, job):
        """
        Get the list of failed tests for a job.
        Args:
            job: Job object containing test results
        Returns:
            List of failed test IDs
        """
        failed_tests = []
        for t in self.cdrt.tests.iter_list(job.result_id):
            if t.result in ['fail']:
                failed_tests.append(t.seq)
        return failed_tests

    # Function to return the failed test id with resultid
    def get_failed_tests_with_resultid(self, resultid):
        """
        Get the list of failed tests for a job.
        Args:
            resultid: Result ID of the job
        Returns:
            List of failed test IDs
        """
        failed_tests = []
        for t in self.cdrt.tests.iter_list(resultid):
            if t.result == 'fail':
                failed_tests.append(t.seq)
        return failed_tests

    # Function to get detailed logs of failed test
    def get_failed_test_logs(self, resultid, test_seq):
        """
        Get the detailed logs for a failed test.
        Args:
            resultid: Result ID of the job
            test_seq: Sequence number of the test
        Returns:
            Log information for the failed test
        """
        log_info = {}
        base_log_url = f'{self.base}api/v1/results/{resultid}/tests/{test_seq}/log/'
        params = {
            'limit': 700000,
            'offset': 0,
            'packets': False,
            'type': 'inter',
            'warnings': True
        }
        headers = {'Authorization': f'Bearer {self.token}'}
        log_response = requests.get(base_log_url, headers=headers, params=params)
        if log_response.status_code == 200:
            log_data = log_response.json()
            print(f"Log data for test {test_seq} retrieved successfully.")
            return log_data
        else:
            print(f"Failed to retrieve log data for test {test_seq}. Status code: {log_response.status_code}")
            return None

    # Function to get raw logs of failed test
    def get_raw_failed_test_logs(self, resultid, test_seq):
        """
        Get the raw logs for a failed test.
        Args:
            resultid: Result ID of the job
            test_seq: Sequence number of the test
        Returns:
            Raw log information for the failed test (list of strings)
        """
        log_data = self.get_failed_test_logs(resultid, test_seq)
        raw_logs = []
        if log_data and 'data' in log_data:
            for item in log_data['data'].get('lines', []):
                raw_logs.append(item['raw'])
        return "\n".join(raw_logs).strip()

    # Function to get the test description from test logs
    def get_test_description(self, resultid, test_seq):
        """
        Get the test description from raw logs.
        Args:
            resultid: Result ID of the job
            test_seq: Sequence number of the test
        Returns:
            Test description as a string
        """
        separator = '-' * 78
        print(f"{separator}\nFetching test description from logs for test {test_seq} in result {resultid}...\n{separator}")
        # Get the log data for the test
        raw_logs = self.get_raw_failed_test_logs(resultid, test_seq)
        if not raw_logs:
            print(f"No logs found for test {test_seq} in result {resultid}.")
            return None
        # Extract the content between the separators
        content = extract_between_separators(raw_logs, separator)
        return content

    # Function to get the test logs from raw logs
    def get_test_logs(self, resultid, test_seq):
        """
        Get the test logs from raw logs.
        Args:
            resultid: Result ID of the job
            test_seq: Sequence number of the test
        Returns:
            Test logs as a string
        """
        separator = '-' * 78
        print(f"{separator}\nFetching test logs for test {test_seq} in result {resultid}...\n{separator}")
        # Get the log data for the test
        raw_logs = self.get_raw_failed_test_logs(resultid, test_seq)
        if not raw_logs:
            print(f"No logs found for test {test_seq} in result {resultid}.")
            return None
        # Content should be after the 2nd separator
        content = extract_after_second_separator(raw_logs, separator)
        return remove_duplicated_logs(content)

    # Function to export the test results to a CSV file
    def export_result(self, job, result, reportpath=None, filename=None):
        """
        Export test results to CSV file.        
        Args:
            job: Job object containing test results
            result: Result object containing test status
            filename (str, optional): Output filename. Defaults to results_{result_id}.csv
        """
        if filename is None:
            filename = f'results_{job.package_name}_{job.result_id}.csv'
        
        if reportpath is None:
            reportpath = os.path.join(os.getcwd(), 'reports')

        if not os.path.exists(reportpath):
            os.makedirs(reportpath)
        print(f"Exporting results to {os.path.join(reportpath, filename)}")
        # Write the results to a CSV file
        with open(os.path.join(reportpath, filename), 'w', newline='') as csvfile:
            fieldnames = ['seq','test_name', 'description', 'result', 'skip_reason','log_url']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for t in self.cdrt.tests.iter_list(job.result_id):
                log_url = ""
                status = ''
                if t.result in ['pass', 'fail', 'fatal']:
                    log_url = f'{self.base}/results/{job.result_id}/tests/{t.seq}'
                else:
                    pass

                writer.writerow({
                    'seq': t.seq,
                    'test_name': t.name,
                    'description': t.description,
                    'result': t.result,
                    'skip_reason': t.skip_reason if t.skip_reason else '',
                    'log_url': log_url,
                })

def main():
    # Create instance and connect
    # DEVNAME="H660GM-A KeralaVision"
    # PACKNAME="KVBL-H660GMA-Top-100v4"
    connector = cdrtConnector(base, token)
    #job, result = connector.package_run(PACKNAME)
    #connector.export_result(job, result)
    failed_list = connector.get_failed_tests_with_resultid("20250716234603")
    print(f"Failed tests: {failed_list}")
    test_desc = connector.get_test_description("20250716234603", 49)
    print(f"Test description from logs: {test_desc}")
    test_logs = connector.get_test_logs("20250716234603", 49)
    print(f"Test logs from raw logs: {test_logs}")

    """
    issue_analysis = analyze_test_logs_with_gemini(
        test_description=test_desc,
        full_test_logs=test_logs,
        api_key=google_ai_api_key
    )
    print(f"Issue analysis result: {issue_analysis}")
    print("=========================================================================================")
    print("Summary of issue: \n", issue_analysis.get("summary_of_issue", "N/A"))
    print("Test description:\n ", issue_analysis.get("test_description", "N/A"))
    print("Failed reason:\n ", issue_analysis.get("failed_reason", "N/A"))
    print("Detailed failed logs:\n ", issue_analysis.get("detailed_failed_logs", "N/A"))
    print("Failed at steps:\n ", issue_analysis.get("failed_at_steps", "N/A"))
    print("Suggested fixes:\n ", issue_analysis.get("suggested_fixes", "N/A"))
    """

# if __name__ == "__main__":
#    main()