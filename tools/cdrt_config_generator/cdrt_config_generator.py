import argparse
import re
import shutil
from collections import defaultdict


def customize_config(original_config_file, customize_vars_file, output_config_file):
    """
    Customize configuration file by replacing testvar values based on a customize file.

    Args:
        original_config_file (str): Path to the original config file
        customize_vars_file (str): Path to the file with customization variables
        output_config_file (str): Path where the customized config will be saved
    """
    # Step 1: Copy original config to output file
    shutil.copyfile(original_config_file, output_config_file)

    # Step 2: Read customization values
    custom_vars = defaultdict(list)
    with open(customize_vars_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            # Skip comment lines
            if not line or "#" in line:
                continue

            parts = re.split(r"\s+", line, maxsplit=2)
            if len(parts) == 3:
                _, var, value = parts
                clean_value = value.replace("\u00a0", " ")
                clean_value = re.sub(r"\s+", " ", clean_value).strip()
                custom_vars[var].append(clean_value)

    # Step 3: Replace each variable occurrence in order
    output_lines = []

    print("Replacing variables:\n")

    with open(output_config_file, "r", encoding="utf-8") as f:
        for line in f:
            stripped_line = line.lstrip()
            match = re.match(r"#?\s*testvar\s+(\w+)\s+(.+)", stripped_line)
            if match:
                var, old_value = match.groups()
                if var in custom_vars and custom_vars[var]:
                    indent = re.match(r"^(\s*)", line).group(1)
                    new_value = custom_vars[var].pop(0)  # Get first value
                    new_line = (
                        f"{indent}testvar {var}{' ' * (30 - len(var))}{new_value}\n"
                    )
                    output_lines.append(new_line)
                    print(f"{var}: {old_value.strip()} -> {new_value}")
                    continue
            output_lines.append(line)

    # Step 4: Write back to output file
    with open(output_config_file, "w", encoding="utf-8") as f:
        f.writelines(output_lines)

    print(f"\n✅ Finished updating file {output_config_file}.")


def main():
    parser = argparse.ArgumentParser(
        description="Customize configuration file by replacing testvar values."
    )
    # Add arguments for input and output files, if not provided, it will assign default values
    parser.add_argument(
        "--input",
        "-i",
        required=False,
        default="original_config.txt",
        help="Path to the original config file",
    )
    parser.add_argument(
        "--customize",
        "-c",
        required=False,
        default="customize.txt",
        help="Path to the file with customization variables",
    )
    parser.add_argument(
        "--output",
        "-o",
        required=False,
        default="output.txt",
        help="Path where the customized config will be saved",
    )
    # Parse the arguments
    args = parser.parse_args()

    customize_config(args.input, args.customize, args.output)


if __name__ == "__main__":
    main()
