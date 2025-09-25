#!/usr/bin/env python3
"""
Standalone snapcraft.yaml pre-build linter.

This tool validates snapcraft.yaml files for syntax, required fields,
and structural correctness without requiring a build environment.
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

try:
    import yaml
except ImportError:
    print("❌ Error: PyYAML is required. Install it with: pip install pyyaml", file=sys.stderr)
    sys.exit(1)


class LinterIssue:
    """Represents a linting issue."""

    def __init__(self, severity: str, message: str, field: Optional[str] = None, help_url: Optional[str] = None):
        self.severity = severity  # ERROR, WARNING, INFO
        self.message = message
        self.field = field
        self.help_url = help_url

    def __str__(self) -> str:
        result = f"[{self.severity}] {self.message}"
        if self.field:
            result += f" (field: {self.field})"
        if self.help_url:
            result += f" - See: {self.help_url}"
        return result


class SnapcraftYamlLinter:
    """Linter for snapcraft.yaml files."""

    HELP_URL_BASE = "https://documentation.ubuntu.com/snapcraft/stable/reference/project-file/snapcraft-yaml/"
    SUPPORTED_ARCHITECTURES = [
        "amd64", "arm64", "armhf", "i386", "ppc64el", "s390x", "riscv64", "all"
    ]
    MANDATORY_FIELDS = ["name", "version", "summary", "description"]
    OPTIONAL_METADATA_FIELDS = {
        "title": "WARNING",
        "license": "WARNING",
        "contact": "WARNING",
        "donation": "INFO",
        "issues": "INFO",
        "source_code": "INFO",
        "website": "INFO"
    }

    def __init__(self):
        self.issues: List[LinterIssue] = []

    def add_issue(self, severity: str, message: str, field: Optional[str] = None, help_url: Optional[str] = None):
        """Add a linting issue."""
        self.issues.append(LinterIssue(severity, message, field, help_url))

    def validate_yaml_syntax(self, content: str) -> Optional[Dict[str, Any]]:
        """Validate YAML syntax and return parsed data."""
        try:
            # Custom loader to detect duplicate keys
            class DuplicateKeyLoader(yaml.SafeLoader):
                def construct_mapping(self, node, deep=False):
                    mapping = {}
                    for key_node, value_node in node.value:
                        key = self.construct_object(key_node, deep=deep)
                        if key in mapping:
                            raise yaml.constructor.ConstructorError(
                                f"found duplicate key '{key}'",
                                node.start_mark
                            )
                        mapping[key] = self.construct_object(value_node, deep=deep)
                    return mapping

            data = yaml.load(content, Loader=DuplicateKeyLoader)
            if data is None:
                self.add_issue("ERROR", "YAML file is empty or invalid")
                return None
            return data

        except yaml.YAMLError as e:
            self.add_issue("ERROR", f"YAML syntax error: {str(e)}")
            return None

    def validate_name(self, name: str) -> bool:
        """Validate snap name format."""
        if not name:
            self.add_issue("ERROR", "Snap name cannot be empty", "name", f"{self.HELP_URL_BASE}#name")
            return False

        if len(name) > 40:
            self.add_issue("ERROR", "Snap name cannot be longer than 40 characters", "name", f"{self.HELP_URL_BASE}#name")
            return False

        if not re.match(r"^[a-z0-9-]*[a-z][a-z0-9-]*$", name):
            self.add_issue("ERROR", "Snap name can only use lowercase alphanumeric characters and hyphens, and must contain at least one letter", "name", f"{self.HELP_URL_BASE}#name")
            return False

        if name.startswith("-"):
            self.add_issue("ERROR", "Snap name cannot start with a hyphen", "name", f"{self.HELP_URL_BASE}#name")
            return False

        if name.endswith("-"):
            self.add_issue("ERROR", "Snap name cannot end with a hyphen", "name", f"{self.HELP_URL_BASE}#name")
            return False

        if "--" in name:
            self.add_issue("ERROR", "Snap name cannot contain consecutive hyphens", "name", f"{self.HELP_URL_BASE}#name")
            return False

        return True

    def validate_version(self, version: str) -> bool:
        """Validate version string format."""
        if not version:
            return False

        if len(version) > 32:
            self.add_issue("WARNING", "Version string should be 32 characters or less", "version", f"{self.HELP_URL_BASE}#version")

        # Basic version format check
        if not re.match(r"^[a-zA-Z0-9.+~-]+$", version):
            self.add_issue("WARNING", "Version contains unusual characters", "version", f"{self.HELP_URL_BASE}#version")

        return True

    def validate_summary(self, summary: str) -> bool:
        """Validate summary field."""
        if not summary:
            return False

        if len(summary) > 78:
            self.add_issue("WARNING", "Summary should be 78 characters or less for optimal display", "summary", f"{self.HELP_URL_BASE}#summary")

        if summary.endswith('.'):
            self.add_issue("INFO", "Summary should not end with a period", "summary", f"{self.HELP_URL_BASE}#summary")

        return True

    def validate_description(self, description: str) -> bool:
        """Validate description field."""
        if not description:
            return False

        if len(description.strip()) < 10:
            self.add_issue("WARNING", "Description should be more descriptive", "description", f"{self.HELP_URL_BASE}#description")

        return True

    def validate_base_and_type(self, data: Dict[str, Any]):
        """Validate base and type relationship."""
        base = data.get("base")
        snap_type = data.get("type")

        special_types = {"base", "kernel", "snapd"}

        if base is None and snap_type not in special_types:
            self.add_issue("ERROR", "Base is required unless type is 'base', 'kernel', or 'snapd'", "base", f"{self.HELP_URL_BASE}#base")

        if base is not None and snap_type in special_types:
            self.add_issue("WARNING", f"Base should not be specified for snap type '{snap_type}'", "base", f"{self.HELP_URL_BASE}#base")

    def validate_architectures(self, architectures: List[Union[str, Dict[str, Any]]]):
        """Validate architectures field."""
        if not architectures:
            return

        # Check for mixed string/dict usage
        has_strings = any(isinstance(arch, str) for arch in architectures)
        has_dicts = any(isinstance(arch, dict) for arch in architectures)

        if has_strings and has_dicts:
            self.add_issue("ERROR", "Cannot mix string and object notation in architectures", "architectures", f"{self.HELP_URL_BASE}#architectures")
            return

        build_for_archs = set()

        for i, arch in enumerate(architectures):
            if isinstance(arch, str):
                if arch not in self.SUPPORTED_ARCHITECTURES:
                    self.add_issue("ERROR", f"Unsupported architecture: {arch}", "architectures", f"{self.HELP_URL_BASE}#architectures")
                build_for_archs.add(arch)

            elif isinstance(arch, dict):
                build_on = arch.get("build-on", [])
                build_for = arch.get("build-for", build_on)

                # Ensure build_for is a list
                if isinstance(build_for, str):
                    build_for = [build_for]

                if len(build_for) > 1:
                    self.add_issue("ERROR", "Only one architecture can be specified in 'build-for'", "architectures", f"{self.HELP_URL_BASE}#architectures")

                for bf_arch in build_for:
                    if bf_arch != "all" and bf_arch not in self.SUPPORTED_ARCHITECTURES:
                        self.add_issue("ERROR", f"Unsupported architecture: {bf_arch}", "architectures", f"{self.HELP_URL_BASE}#architectures")

                    if bf_arch in build_for_archs:
                        self.add_issue("ERROR", f"Architecture {bf_arch} specified multiple times", "architectures", f"{self.HELP_URL_BASE}#architectures")

                    build_for_archs.add(bf_arch)

    def validate_command_chains(self, apps: Dict[str, Any]):
        """Validate command-chain entries in apps."""
        for app_name, app_data in apps.items():
            if not isinstance(app_data, dict):
                continue

            command_chain = app_data.get("command-chain", [])
            if not command_chain:
                continue

            for chain_entry in command_chain:
                if not re.match(r"^[A-Za-z0-9/._#:$-]*$", chain_entry):
                    self.add_issue("ERROR",
                                 f"Invalid command-chain entry '{chain_entry}' in app '{app_name}'. "
                                 "Command chains can only contain ASCII alphanumeric characters and: / . _ # : $ -",
                                 f"apps.{app_name}.command-chain")

    def validate_components(self, components: Dict[str, Any]):
        """Validate component names and structure."""
        for comp_name, comp_data in components.items():
            # Validate component name
            if comp_name.startswith("snap-"):
                self.add_issue("ERROR", f"Component name '{comp_name}' cannot start with 'snap-'", f"components.{comp_name}")

            if not self.validate_name_format(comp_name, "component"):
                continue

            # Validate required component fields
            if not isinstance(comp_data, dict):
                self.add_issue("ERROR", f"Component '{comp_name}' must be an object", f"components.{comp_name}")
                continue

            required_comp_fields = ["summary", "description", "type"]
            for field in required_comp_fields:
                if field not in comp_data:
                    self.add_issue("ERROR", f"Component '{comp_name}' missing required field '{field}'", f"components.{comp_name}.{field}")

    def validate_name_format(self, name: str, field_type: str) -> bool:
        """Generic name format validation for snaps and components."""
        if not re.match(r"^[a-z0-9-]*[a-z][a-z0-9-]*$", name):
            self.add_issue("ERROR", f"{field_type.title()} name '{name}' can only use lowercase alphanumeric characters and hyphens, and must contain at least one letter", name)
            return False

        if name.startswith("-") or name.endswith("-"):
            self.add_issue("ERROR", f"{field_type.title()} name '{name}' cannot start or end with a hyphen", name)
            return False

        if "--" in name:
            self.add_issue("ERROR", f"{field_type.title()} name '{name}' cannot contain consecutive hyphens", name)
            return False

        return True

    def validate_metadata_completeness(self, data: Dict[str, Any]):
        """Check for optional but recommended metadata fields."""
        for field, severity in self.OPTIONAL_METADATA_FIELDS.items():
            field_name = field.replace("_", "-")

            # Check if field exists (handle both underscore and hyphen versions)
            if field not in data and field_name not in data:
                self.add_issue(severity, f"Consider adding '{field_name}' field for better discoverability",
                             field_name, f"{self.HELP_URL_BASE}#{field_name}")

    def lint_file(self, file_path: Path) -> bool:
        """Lint a snapcraft.yaml file."""
        self.issues = []  # Reset issues

        try:
            content = file_path.read_text(encoding='utf-8')
        except Exception as e:
            self.add_issue("ERROR", f"Cannot read file: {str(e)}")
            return False

        # Parse YAML
        data = self.validate_yaml_syntax(content)
        if data is None:
            return False

        # Validate required fields
        adopt_info = data.get("adopt-info")
        for field in self.MANDATORY_FIELDS:
            value = data.get(field)

            if not value and not adopt_info:
                self.add_issue("ERROR", f"Required field '{field}' is missing and 'adopt-info' is not specified",
                             field, f"{self.HELP_URL_BASE}#{field}")
            elif value:
                # Validate field formats
                if field == "name":
                    self.validate_name(value)
                elif field == "version":
                    self.validate_version(value)
                elif field == "summary":
                    self.validate_summary(value)
                elif field == "description":
                    self.validate_description(value)

        # Validate base and type
        self.validate_base_and_type(data)

        # Validate architectures
        if "architectures" in data:
            self.validate_architectures(data["architectures"])

        # Validate apps
        if "apps" in data:
            self.validate_command_chains(data["apps"])

        # Validate components
        if "components" in data:
            self.validate_components(data["components"])

        # Check metadata completeness (only if grade is not 'devel')
        grade = data.get("grade", "stable")
        if grade != "devel":
            self.validate_metadata_completeness(data)

        return len([issue for issue in self.issues if issue.severity == "ERROR"]) == 0

    def print_results(self):
        """Print linting results."""
        if not self.issues:
            print("✅ No issues found!")
            return

        # Sort issues by severity
        severity_order = {"ERROR": 0, "WARNING": 1, "INFO": 2}
        sorted_issues = sorted(self.issues, key=lambda x: (severity_order.get(x.severity, 3), x.message))

        error_count = sum(1 for issue in self.issues if issue.severity == "ERROR")
        warning_count = sum(1 for issue in self.issues if issue.severity == "WARNING")
        info_count = sum(1 for issue in self.issues if issue.severity == "INFO")

        print(f"\nFound {len(self.issues)} issues:")
        print(f"  • {error_count} errors")
        print(f"  • {warning_count} warnings")
        print(f"  • {info_count} info")
        print()

        for issue in sorted_issues:
            icon = {"ERROR": "❌", "WARNING": "⚠️", "INFO": "ℹ️"}.get(issue.severity, "•")
            print(f"{icon} {issue}")

        if error_count == 0:
            print("\n✅ No blocking errors found! YAML is valid for building.")
        else:
            print(f"\n❌ Found {error_count} error(s) that must be fixed before building.")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Lint snapcraft.yaml files for syntax and structural issues",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s snapcraft.yaml
  %(prog)s snap/snapcraft.yaml
  %(prog)s --quiet snapcraft.yaml  # Only show errors
        """
    )

    parser.add_argument("file", type=Path, help="Path to snapcraft.yaml file")
    parser.add_argument("--quiet", "-q", action="store_true",
                       help="Only show errors, suppress warnings and info")
    parser.add_argument("--version", action="version", version="snapcraft-yaml-linter 1.0.0")

    args = parser.parse_args()

    if not args.file.exists():
        print(f"❌ Error: File '{args.file}' does not exist", file=sys.stderr)
        return 1

    linter = SnapcraftYamlLinter()

    print(f"🔍 Linting {args.file}...")
    is_valid = linter.lint_file(args.file)

    if args.quiet:
        # Filter to only show errors
        linter.issues = [issue for issue in linter.issues if issue.severity == "ERROR"]

    linter.print_results()

    return 0 if is_valid else 1


if __name__ == "__main__":
    sys.exit(main())