# Snapcraft YAML Pre-Build Linter

A standalone tool to validate `snapcraft.yaml` files for syntax, required fields, and structural correctness without requiring a build environment.

## Overview

This linter performs static analysis on `snapcraft.yaml` files to catch common issues early in the development process, before attempting to build the snap. It validates YAML syntax, required fields, naming conventions, architecture constraints, and metadata completeness.

## Features

### ✅ What it validates:

- **YAML Syntax**: Proper YAML structure, duplicate key detection
- **Required Fields**: `name`, `version`, `summary`, `description` (unless `adopt-info` is used)
- **Name Validation**: Snap and component name format rules
- **Architecture Constraints**: Valid architecture names, build-for/build-on consistency
- **Command Chains**: Valid characters in app command-chain entries
- **Base/Type Relationship**: Proper base field usage based on snap type
- **Metadata Completeness**: Suggestions for optional but recommended fields

### ❌ What it cannot validate (requires build):

- Binary/file existence checks
- Library dependency analysis
- Plugin-specific validations
- Dynamic metadata from `adopt-info`
- Classic confinement specifics

## Installation

### Prerequisites

- Python 3.7+
- PyYAML library

### Setup

1. **Create a virtual environment** (recommended):
   ```bash
   uv venv
   # or: python3 -m venv .venv
   ```

2. **Install dependencies**:
   ```bash
   uv pip install pyyaml
   # or: pip install pyyaml
   ```

3. **Make the script executable**:
   ```bash
   chmod +x snapcraft_yaml_linter.py
   ```

## Usage

### Basic Usage

```bash
./snapcraft_yaml_linter.py snapcraft.yaml
```

Or with Python:
```bash
python3 snapcraft_yaml_linter.py snapcraft.yaml
```

### Options

- **Quiet mode** (errors only):
  ```bash
  ./snapcraft_yaml_linter.py --quiet snapcraft.yaml
  ```

- **Help**:
  ```bash
  ./snapcraft_yaml_linter.py --help
  ```

### Example Output

#### Valid YAML:
```
🔍 Linting snapcraft.yaml...

Found 2 issues:
  • 0 errors
  • 1 warnings
  • 1 info

⚠️ [WARNING] Consider adding 'contact' field for better discoverability (field: contact)
ℹ️ [INFO] Summary should not end with a period (field: summary)

✅ No blocking errors found! YAML is valid for building.
```

#### Invalid YAML:
```
🔍 Linting snapcraft.yaml...

Found 5 issues:
  • 3 errors
  • 1 warnings
  • 1 info

❌ [ERROR] Required field 'version' is missing and 'adopt-info' is not specified (field: version)
❌ [ERROR] Invalid command-chain entry 'bad@chars!' in app 'my-app'
❌ [ERROR] Only one architecture can be specified in 'build-for' (field: architectures)
⚠️ [WARNING] Consider adding 'license' field for better discoverability (field: license)
ℹ️ [INFO] Consider adding 'title' field for better discoverability (field: title)

❌ Found 3 error(s) that must be fixed before building.
```

## Issue Severity Levels

- **🔴 ERROR**: Must be fixed before the snap can be built
- **🟡 WARNING**: Recommended fields for better snap store discoverability
- **🔵 INFO**: Optional suggestions for completeness

## Validation Details

### Name Validation
- Must contain at least one letter
- Only lowercase alphanumeric characters and hyphens
- Cannot start or end with hyphens
- Cannot contain consecutive hyphens (`--`)
- Maximum 40 characters for snap names
- Component names cannot start with `snap-`

### Required Fields
- **`name`**: Always required
- **`version`**: Required unless `adopt-info` is specified
- **`summary`**: Required unless `adopt-info` is specified
- **`description`**: Required unless `adopt-info` is specified

### Architecture Rules
- Architecture names must be from supported list
- Cannot mix string and object notation in architectures list
- Only one architecture allowed in `build-for` field
- No duplicate architectures across `build-for` fields
- Special handling for `all` architecture

### Metadata Fields (Optional but Recommended)
- **WARNING level**: `title`, `contact`, `license`
- **INFO level**: `donation`, `issues`, `source-code`, `website`

### Command Chain Validation
App `command-chain` entries must only contain:
- ASCII alphanumeric characters
- Special characters: `/`, `.`, `_`, `#`, `:`, `$`, `-`

## Integration

### CI/CD Pipeline
Add to your CI pipeline to catch issues early:

```yaml
# GitHub Actions example
- name: Lint snapcraft.yaml
  run: |
    python3 snapcraft_yaml_linter.py snapcraft.yaml
```

### Pre-commit Hook
Add as a pre-commit hook:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: snapcraft-yaml-lint
        name: Snapcraft YAML Linter
        entry: python3 snapcraft_yaml_linter.py
        language: system
        files: snapcraft\.yaml$
```

## Exit Codes

- **0**: No errors (warnings/info may be present)
- **1**: Errors found that must be fixed

## Limitations

This is a **pre-build** linter focused on static YAML analysis. It cannot validate:

- Whether specified commands/files actually exist after build
- Plugin-specific requirements or configurations
- Build-time dependency resolution
- Runtime snap behavior
- Store-specific requirements beyond basic metadata

For comprehensive validation, use this tool in combination with `snapcraft lint` after building the snap.

## Contributing

This is a standalone tool extracted from analysis of the official Snapcraft codebase. It implements the same validation logic as Snapcraft's built-in validators where applicable to pre-build scenarios.

## License

This tool follows the same license as the Snapcraft project it was derived from.