# Pipeline Structure Documentation

This document explains the refactored GitLab CI pipeline structure that separates concerns and makes the pipeline more maintainable.

## Overview

The pipeline has been refactored to move complex logic out of the YAML file and into separate, reusable script files. This makes the pipeline:
- **Cleaner and more readable**
- **Easier to maintain**
- **More testable**
- **Reusable across different environments**

## Pipeline Structure

### GitLab CI Pipeline (`.gitlab-ci.yml`)

The pipeline is now extremely clean and focuses only on:
- **Stage definitions**
- **Job configurations**
- **Script calls**

```yaml
stages:
  - validate
  - extract
  - verify

# Each job simply calls the appropriate script
validate_config:
  script:
    - bash automation/scripts/validate_environment.sh

extract_tenable_data:
  script:
    - bash automation/scripts/extract_and_validate.sh
    - bash automation/scripts/setup_snowflake_upload.sh
    - bash automation/scripts/run_snowflake_copy.sh
```

## Script Organization

### 1. Environment Validation (`validate_environment.sh`)

**Purpose**: Validates all required environment variables and API connectivity

**Responsibilities**:
- Check for required environment variables
- Validate Snowflake credentials (base64 or file path)
- Test Tenable API connectivity
- Provide clear error messages for missing/invalid configurations

**Usage**:
```bash
bash automation/scripts/validate_environment.sh
```

### 2. Data Extraction (`extract_and_validate.sh`)

**Purpose**: Extracts data from Tenable API and validates the results

**Responsibilities**:
- Build the Go application
- Extract assets and vulnerabilities
- Validate extracted files exist
- Generate data summary with record counts
- Check minimum data requirements

**Environment Variables**:
- `TENABLE_DATA_DIR` (default: "data")
- `DAYS_AGO` (default: 1)
- `BATCH_SIZE` (default: 1000)

**Usage**:
```bash
bash automation/scripts/extract_and_validate.sh
```

### 3. Snowflake Setup (`setup_snowflake_upload.sh`)

**Purpose**: Sets up Python environment for Snowflake upload

**Responsibilities**:
- Create Python virtual environment
- Install required Python packages
- List files to be uploaded
- Activate virtual environment

**Usage**:
```bash
bash automation/scripts/setup_snowflake_upload.sh
```

### 4. Snowflake Upload (`run_snowflake_copy.sh`)

**Purpose**: Uploads data to Snowflake with selective options

**Responsibilities**:
- Parse command-line arguments
- Call Python upload script with appropriate options
- Support selective uploading (assets only, vulnerabilities only, or both)

**Usage**:
```bash
# Upload both assets and vulnerabilities
bash automation/scripts/run_snowflake_copy.sh

# Upload assets only
bash automation/scripts/run_snowflake_copy.sh --assets-only

# Upload vulnerabilities only
bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
```

### 5. Verification Setup (`setup_verification.sh`)

**Purpose**: Sets up environment for Snowflake verification

**Responsibilities**:
- Install system dependencies
- Install Python packages for verification
- Prepare environment for verification scripts

**Usage**:
```bash
bash automation/scripts/setup_verification.sh
```

## Benefits of This Structure

### 1. **Separation of Concerns**
- Each script has a single, well-defined responsibility
- Easy to understand what each script does
- Easy to modify individual components

### 2. **Reusability**
- Scripts can be used independently
- Can be called from different pipeline configurations
- Easy to test individual components

### 3. **Maintainability**
- Changes to logic don't require pipeline changes
- Scripts can be version controlled independently
- Easier to debug issues

### 4. **Testability**
- Each script can be tested locally
- Can run individual components for debugging
- Clear input/output expectations

### 5. **Readability**
- Pipeline YAML is clean and minimal
- Script names clearly indicate their purpose
- Easy to understand the overall flow

## Local Development

### Testing Individual Scripts

You can test each script locally:

```bash
# Test environment validation
bash automation/scripts/validate_environment.sh

# Test data extraction
bash automation/scripts/extract_and_validate.sh

# Test Snowflake upload
bash automation/scripts/run_snowflake_copy.sh --assets-only
```

### Environment Setup

For local testing, ensure you have:
- Required environment variables set
- Go 1.21+ installed
- Python 3.11+ installed
- Access to Tenable API and Snowflake

## Pipeline Flow

1. **Validate** → `validate_environment.sh`
   - Check all required variables
   - Test API connectivity

2. **Extract** → `extract_and_validate.sh` → `setup_snowflake_upload.sh` → `run_snowflake_copy.sh`
   - Extract data from Tenable
   - Validate extracted files
   - Setup Python environment
   - Upload to Snowflake

3. **Verify** → `setup_verification.sh` → `verify_snowflake_upload.py`
   - Setup verification environment
   - Verify data in Snowflake

## Customization

### Adding New Scripts

To add new functionality:
1. Create a new script in `automation/scripts/`
2. Make it executable: `chmod +x automation/scripts/new_script.sh`
3. Add it to the pipeline: `- bash automation/scripts/new_script.sh`

### Modifying Existing Scripts

Each script is self-contained and can be modified independently:
- Changes don't affect other scripts
- Easy to test changes locally
- Clear error handling and logging

### Environment Variables

Scripts use environment variables for configuration:
- Sensitive data (API keys, credentials)
- Configuration options (data directory, batch sizes)
- Feature flags (enable/disable features)

## Best Practices

1. **Keep scripts focused**: Each script should do one thing well
2. **Use environment variables**: Don't hardcode values
3. **Provide clear error messages**: Help with debugging
4. **Add logging**: Use emojis and clear status messages
5. **Handle errors gracefully**: Use `set -e` and proper error handling
6. **Document usage**: Include usage examples in comments 