# -*- coding: utf-8 -*-
# import libraries
import os
import socket
import sys
import time
from contextlib import closing
from pathlib import Path

import pandas as pd
import requests
from docx import Document

# Add parent directory to Python path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT_DIR)

# Function to perform a countdown with estimated time of arrival (ETA)
def countdown_with_eta(t, delta=10):
    start = time.time()
    for remaining in range(t, 0, -delta):
        elapsed = time.time() - start
        eta = remaining
        print(f"Remaining: {eta}s | Elapsed: {int(elapsed)}s", flush=True)
        time.sleep(delta)


# define the countdown func.
def countdown(t):
    while t:
        mins, secs = divmod(t, 60)
        timer = "{:02d}:{:02d}".format(mins, secs)
        print(timer, end="\r")
        time.sleep(1)
        t -= 1


# Function to check port is open or not
def check_socket(host, port):
    result = False
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        if sock.connect_ex((host, port)) == 0:
            result = True
        else:
            pass
    return result


# Function to check if HTTP URL is reachable
def check_http_reachable(url, timeout=5):
    try:
        response = requests.get(url, timeout=timeout)
        if "<!DOCTYPE html><html><head>" in response.text:
            return True
        else:
            return False
    except requests.RequestException:
        return False


# Function to print json data in pretty format
def print_json(data, title="JSON Data"):
    import json

    print(
        "--------------------------------------------------------------------------------------------"
    )
    print(f"{title}:")
    print(json.dumps(data, indent=4, sort_keys=True))
    print(
        "--------------------------------------------------------------------------------------------"
    )


# Function to print text with indentation based on level
def print_level(level, text):
    """
    Print with indent based on level:
    level 1: Section
    level 2: Item
    level 3: Sub-Item
    """
    if level == 1:
        prefix = "\n"
        postfix = "**************************************************************************************"
        print(f"{prefix} *** {text}\n{postfix}")
    elif level == 2:
        prefix = "\n==>>"
        print(f"{prefix} {text}")
    elif level == 3:
        prefix = "\n  -->"
        print(f"{prefix} {text}")


# Convert dict of CLI args to string
def dict_to_extra_cli_args(cli_args_dict: dict) -> str:
    """
    Convert dict of CLI args to list[str] for extra_cli_args in CDRouter.
    Args:
        cli_args_dict (dict): keys are CLI flags, values are arguments or None.
    Returns:
        str: extra CLI arguments as a single string.
    Example:
        dict_to_extra_cli_args({'key1': 'value1', 'key2': 'value2'})
    """
    args = ""
    for key, value in cli_args_dict.items():
        args += f"-testvar {key}="
        if value is not None:
            args += f"{str(value)} "
    return args.strip()


def merge_csvs_to_excel(input_folder, output_excel_file):
    """
    Merge all CSV files in `input_folder` into a single Excel file `output_excel_file`,
    with each CSV as a separate sheet named after the CSV file (without extension).

    Args:
        input_folder (str or Path): Path to the folder containing CSV files.
        output_excel_file (str or Path): Path to the output Excel file to create.
    """
    input_folder = Path(input_folder)
    csv_files = list(input_folder.glob("*.csv"))

    if not csv_files:
        print("No CSV files found in the input folder.")
        return

    with pd.ExcelWriter(output_excel_file, engine="openpyxl") as writer:
        for csv_file in csv_files:
            sheet_name = csv_file.stem[:31]  # Excel sheet names max 31 chars
            # Extract 3rd element onwards from the filename by splitting on '-'
            parts = csv_file.stem.split("_")[1].split("-")
            if len(parts) >= 3:
                sheet_name = "-".join(parts[2:])[:31]  # Excel sheet names max 31 chars
            else:
                sheet_name = csv_file.stem[:31]  # Fallback if format doesn't match
            try:
                df = pd.read_csv(csv_file)
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                print(f"Added {csv_file.name} as sheet '{sheet_name}'")
            except Exception as e:
                print(f"Error processing {csv_file.name}: {e}")

    # Remove all CSV files after merging
    for csv_file in csv_files:
        try:
            csv_file.unlink()
            print(f"Removed {csv_file.name}")
        except Exception as e:
            print(f"Error removing {csv_file.name}: {e}")

    print(f"All CSV files merged into {output_excel_file}")


# Function to make the statistics of report test results (input is an excel file).
# The summary statistics will be updated in the report file with new sheet named "Summary"
def make_report_statistics(excel_file):
    # Load the Excel file
    xls = pd.ExcelFile(excel_file)
    report_stats = {}

    # Iterate through each sheet
    for sheet_name in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet_name)
        # Perform your statistics calculations here
        # For example, count the number of tests, passed/failed, etc.
        report_stats[sheet_name] = {
            "total_tests": df.shape[0],
            "passed": df[df["result"] == "pass"].shape[0],
            "failed": df[df["result"] == "fail"].shape[0],
            "skipped": df[df["result"] == "skipped"].shape[0],
        }

    # Create a new DataFrame for the summary statistics
    summary_df = pd.DataFrame.from_dict(report_stats, orient="index")
    summary_df.index.name = "Test Suite"
    summary_df.reset_index(inplace=True)

    # Save the summary statistics to a new sheet in the original Excel file
    with pd.ExcelWriter(excel_file, engine="openpyxl", mode="a") as writer:
        summary_df.to_excel(writer, sheet_name="Summary", index=False)

    print(f"Summary statistics updated in {excel_file}")


def is_word_document_empty(doc):
    """
    Check if a Word document has no meaningful content (no headings or paragraphs with text).

    Args:
        doc: A python-docx Document object

    Returns:
        bool: True if document is empty (no headings or paragraphs with text), False otherwise
    """
    # Check if there are no paragraphs at all
    if len(doc.paragraphs) == 0:
        return True

    # Check if all paragraphs are empty (no text content)
    for paragraph in doc.paragraphs:
        # Check if paragraph has any text content (strip whitespace)
        if paragraph.text.strip():
            return False

    # Additional check: see if there are any headings with content
    for paragraph in doc.paragraphs:
        # Check if paragraph style indicates it's a heading and has content
        if paragraph.style.name.startswith("Heading") and paragraph.text.strip():
            return False

    return True


# Function to append the issue report to a word document
def append_issue_report_to_word(doc_path, issue_report):
    """
    Append the issue report to a Word document.

    Args:
        doc_path (str): Path to the Word document.
        issue_report (dict): Issue report containing summary, description, reason, and logs.
    """
    # Load or create the document
    if os.path.exists(doc_path):
        doc = Document(doc_path)
    else:
        doc = Document()

    # If the document is empty, add a title and report information
    # This is to ensure the document has a proper structure from the start
    if is_word_document_empty(doc):
        doc.add_heading("Issue Report", level=1)
        doc.add_heading("Report Information", level=2)
        doc.add_paragraph(f"Report Date: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        doc.add_paragraph(f"Test package: {issue_report.get('test_package', 'N/A')}")
        doc.add_paragraph(
            f"Summary Result URL: {issue_report.get('summary_result_url', 'N/A')}"
        )
        doc.add_heading("Issue Details", level=2)

    # Add issue report details
    doc.add_heading(issue_report.get("summary_of_issue", "N/A"), level=3)
    doc.add_paragraph(f"Test ID: {issue_report.get('test_id', 'N/A')}")
    doc.add_paragraph(f"Result URL: {issue_report.get('result_url', 'N/A')}")
    doc.add_paragraph(
        f"Test Description: \n {issue_report.get('test_description', 'N/A')}"
    )
    doc.add_paragraph(f"Failed Reason: \n {issue_report.get('failed_reason', 'N/A')}")
    doc.add_paragraph(
        f"Detailed Failed Logs: \n {issue_report.get('detailed_failed_logs', 'N/A')}"
    )
    doc.add_paragraph(
        f"Failed at Steps: \n {issue_report.get('failed_at_steps', 'N/A')}"
    )
    doc.add_paragraph(
        f"Suggested Fixes: \n {issue_report.get('suggested_fixes', 'N/A')}"
    )

    # Save the document
    doc.save(doc_path)
    

# test the function
# make_report_statistics(os.path.join(ROOT_DIR, "reports", "KeralaVision_H660GM-A","test_results_KeralaVision_H660GM-A_20250712.xlsx"))
