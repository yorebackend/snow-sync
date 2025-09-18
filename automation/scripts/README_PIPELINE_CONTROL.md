# Pipeline Control Guide

This document explains all the different ways you can control which data types are processed in your Tenable data ingestion pipeline.

## 🎛️ Control Methods Overview

There are **4 main ways** to control pipeline execution:

1. **Manual Job Control** - Use GitLab's manual job triggers
2. **Environment Variables** - Set variables to control behavior
3. **Command Line Arguments** - Pass arguments to scripts
4. **Pipeline Variables** - Use GitLab CI/CD variables

## 1. Manual Job Control (Recommended)

### How It Works
Add `when: manual` to specific jobs in your `.gitlab-ci.yml` file. This creates manual triggers in the GitLab UI.

### Current Setup
```yaml
# Extract and upload assets only
extract_assets_only:
  stage: extract
  when: manual  # This makes it a manual job
  allow_failure: true
  script:
    - bash automation/scripts/run_snowflake_copy.sh --assets-only

# Extract and upload vulnerabilities only  
extract_vulnerabilities_only:
  stage: extract
  when: manual  # This makes it a manual job
  allow_failure: true
  script:
    - bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
```

### How to Use
1. Go to your GitLab pipeline page
2. You'll see "Play" buttons next to manual jobs
3. Click the "Play" button for the job you want to run
4. Only that specific job will execute

### Benefits
- ✅ **Visual control** - Easy to see and click in GitLab UI
- ✅ **No code changes** - Don't need to modify pipeline
- ✅ **Clear separation** - Each job has a specific purpose
- ✅ **Safe** - Won't run accidentally

## 2. Environment Variables Control

### How It Works
Set environment variables to control which data types are extracted and uploaded.

### Available Variables
```bash
# Control data extraction
EXTRACT_ASSETS=true|false              # Default: true
EXTRACT_VULNERABILITIES=true|false     # Default: true

# Control data upload
UPLOAD_ASSETS=true|false               # Default: true  
UPLOAD_VULNERABILITIES=true|false      # Default: true

# Asset filtering
INCLUDE_TERMINATED=true|false          # Default: false (excludes terminated assets)
MANAGED_ONLY=true|false                # Default: false (includes all assets)

# Other configuration
DAYS_AGO=1                             # Default: 1
BATCH_SIZE=1000                        # Default: 1000
TENABLE_DATA_DIR=data                  # Default: data
```

### How to Use

#### In GitLab CI/CD Variables
1. Go to your GitLab project → Settings → CI/CD → Variables
2. Add variables like:
   ```
   EXTRACT_ASSETS: true
   EXTRACT_VULNERABILITIES: false
   UPLOAD_ASSETS: true
   UPLOAD_VULNERABILITIES: false
   ```

#### In Pipeline YAML
```yaml
extract_assets_only:
  variables:
    EXTRACT_ASSETS: "true"
    EXTRACT_VULNERABILITIES: "false"
    UPLOAD_ASSETS: "true"
    UPLOAD_VULNERABILITIES: "false"
  script:
    - bash automation/scripts/extract_and_validate.sh
    - bash automation/scripts/run_snowflake_copy.sh
```

#### Via Command Line
```bash
# Extract and upload assets only
EXTRACT_ASSETS=true EXTRACT_VULNERABILITIES=false bash automation/scripts/extract_and_validate.sh

# Extract and upload vulnerabilities only
EXTRACT_ASSETS=false EXTRACT_VULNERABILITIES=true bash automation/scripts/extract_and_validate.sh

# Extract assets including terminated ones
EXTRACT_ASSETS=true EXTRACT_VULNERABILITIES=false INCLUDE_TERMINATED=true bash automation/scripts/extract_and_validate.sh

# Extract only managed assets
EXTRACT_ASSETS=true EXTRACT_VULNERABILITIES=false MANAGED_ONLY=true bash automation/scripts/extract_and_validate.sh

# Extract managed assets (excluding terminated)
EXTRACT_ASSETS=true EXTRACT_VULNERABILITIES=false MANAGED_ONLY=true INCLUDE_TERMINATED=false bash automation/scripts/extract_and_validate.sh

### Benefits
- ✅ **Flexible** - Can control both extraction and upload separately
- ✅ **Reusable** - Same pipeline, different behavior
- ✅ **Environment-specific** - Different settings per environment
- ✅ **No job duplication** - One job handles all scenarios

## 3. Command Line Arguments

### How It Works
Pass arguments directly to the scripts to control behavior.

### Available Arguments
```bash
# Upload specific data types
bash automation/scripts/run_snowflake_copy.sh --assets-only
bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
bash automation/scripts/run_snowflake_copy.sh --vulns-only

# Upload specific file
bash automation/scripts/run_snowflake_copy.sh --file data/tenable_assets_20241218.ndjson

# Upload both (default)
bash automation/scripts/run_snowflake_copy.sh
```

### How to Use in Pipeline
```yaml
extract_assets_only:
  script:
    - bash automation/scripts/extract_and_validate.sh
    - bash automation/scripts/run_snowflake_copy.sh --assets-only

extract_vulns_only:
  script:
    - bash automation/scripts/extract_and_validate.sh
    - bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
```

### Benefits
- ✅ **Explicit** - Clear what's happening
- ✅ **Script-level control** - Control at the script level
- ✅ **Easy to test** - Can test locally with same arguments
- ✅ **Immediate** - No environment variable setup needed

## 4. Pipeline Variables (GitLab CI/CD Variables)

### How It Works
Use GitLab's built-in variable system to control pipeline behavior.

### Setup in GitLab
1. Go to your project → Settings → CI/CD → Variables
2. Add variables:
   ```
   PIPELINE_DATA_TYPE: "both"          # Options: both, assets, vulnerabilities
   PIPELINE_DAYS_AGO: "1"
   PIPELINE_BATCH_SIZE: "1000"
   ```

### Use in Pipeline
```yaml
extract_tenable_data:
  script:
    - |
      case "$PIPELINE_DATA_TYPE" in
        "assets")
          echo "Running assets only..."
          EXTRACT_ASSETS=true EXTRACT_VULNERABILITIES=false bash automation/scripts/extract_and_validate.sh
          bash automation/scripts/run_snowflake_copy.sh --assets-only
          ;;
        "vulnerabilities")
          echo "Running vulnerabilities only..."
          EXTRACT_ASSETS=false EXTRACT_VULNERABILITIES=true bash automation/scripts/extract_and_validate.sh
          bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
          ;;
        "both"|*)
          echo "Running both assets and vulnerabilities..."
          bash automation/scripts/extract_and_validate.sh
          bash automation/scripts/run_snowflake_copy.sh
          ;;
      esac
```

### Benefits
- ✅ **Centralized control** - All control in GitLab UI
- ✅ **Environment-specific** - Different values per environment
- ✅ **Secure** - Variables can be protected
- ✅ **Auditable** - Track who changed what

## 🎯 Recommended Approach

### For Most Use Cases: **Manual Job Control**
```yaml
# Keep your main pipeline simple
extract_tenable_data:
  script:
    - bash automation/scripts/extract_and_validate.sh
    - bash automation/scripts/run_snowflake_copy.sh

# Add manual jobs for specific needs
extract_assets_only:
  when: manual
  script:
    - bash automation/scripts/run_snowflake_copy.sh --assets-only
```

### For Advanced Use Cases: **Environment Variables**
```yaml
extract_tenable_data:
  variables:
    EXTRACT_ASSETS: "true"
    EXTRACT_VULNERABILITIES: "false"
  script:
    - bash automation/scripts/extract_and_validate.sh
    - bash automation/scripts/run_snowflake_copy.sh
```

## 🔧 Examples

### Example 1: Extract Assets Only
```bash
# Method 1: Manual job
# Click "Play" button on extract_assets_only job

# Method 2: Environment variables
EXTRACT_ASSETS=true EXTRACT_VULNERABILITIES=false bash automation/scripts/extract_and_validate.sh

# Method 3: Command line
bash automation/scripts/run_snowflake_copy.sh --assets-only
```

### Example 2: Extract Vulnerabilities Only
```bash
# Method 1: Manual job
# Click "Play" button on extract_vulnerabilities_only job

# Method 2: Environment variables
EXTRACT_ASSETS=false EXTRACT_VULNERABILITIES=true bash automation/scripts/extract_and_validate.sh

# Method 3: Command line
bash automation/scripts/run_snowflake_copy.sh --vulnerabilities-only
```

### Example 3: Extract Both (Default)
```bash
# Method 1: Manual job
# Click "Play" button on extract_tenable_data job

# Method 2: Environment variables (defaults)
bash automation/scripts/extract_and_validate.sh

# Method 3: Command line
bash automation/scripts/run_snowflake_copy.sh
```

## 🚀 Best Practices

1. **Start Simple**: Use manual jobs for basic control
2. **Environment Variables**: Use for complex scenarios
3. **Documentation**: Document your control method in team docs
4. **Testing**: Test your control method locally first
5. **Consistency**: Stick to one method per pipeline
6. **Security**: Use protected variables for sensitive settings

## 🔍 Troubleshooting

### Manual Jobs Not Appearing
- Check that `when: manual` is set correctly
- Ensure job is in the correct stage
- Verify job syntax is valid

### Environment Variables Not Working
- Check variable names (case-sensitive)
- Verify variables are set in correct scope
- Test with `echo $VARIABLE_NAME` in script

### Command Line Arguments Not Working
- Check argument syntax
- Verify script supports the argument
- Test locally first

### Pipeline Variables Not Working
- Check variable is set in GitLab CI/CD settings
- Verify variable is not protected if needed
- Check variable scope (project vs group) 