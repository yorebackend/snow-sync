# Tenable Data Ingestion Automation

This document explains how to set up and use the automated Tenable data ingestion pipeline using GitLab CI/CD.

## 🏗️ Architecture Overview

The automated pipeline consists of 4 main stages:

1. **Export** - Run Go scripts to fetch data from Tenable API
2. **Ingest** - Upload data to Snowflake using snowcli
3. **Transform** - Clean and structure data using Python scripts
4. **Cleanup** - Remove old data to manage storage costs

```mermaid
flowchart TD
    A[Scheduled Trigger<br/>2 AM UTC Daily] --> B[Export Stage]
    B --> C[Go Scripts Export]
    C --> D[tenable_assets_YYYYMMDD.ndjson]
    C --> E[tenable_vulns_YYYYMMDD.ndjson]
    
    D --> F[Ingest Stage]
    E --> F
    F --> G[snowcli Upload to Stage]
    G --> H[Copy to Raw Tables]
    
    H --> I[Transform Stage]
    I --> J[Python Transform Script]
    J --> K[Cleaned Tables]
    
    K --> L[Cleanup Stage]
    L --> M[Remove Old Data]
    M --> N[Pipeline Complete]
```

## 🔧 Setup Instructions

### 1. Environment Variables

Set up the following environment variables in your GitLab project:

#### Tenable API Credentials
```bash
# Production
PROD_TENABLE_ACCESS_KEY=your_prod_access_key
PROD_TENABLE_SECRET_KEY=your_prod_secret_key

# Development  
DEV_TENABLE_ACCESS_KEY=your_dev_access_key
DEV_TENABLE_SECRET_KEY=your_dev_secret_key
```

#### Snowflake Connection Details
```bash
# Production
PROD_SNOWFLAKE_ACCOUNT=your_account.region
PROD_SNOWFLAKE_USER=your_username
PROD_SNOWFLAKE_PASSWORD=your_password
PROD_SNOWFLAKE_WAREHOUSE=COMPUTE_WH
PROD_SNOWFLAKE_DATABASE=TENABLE_DB
PROD_SNOWFLAKE_SCHEMA=RAW
PROD_SNOWFLAKE_ROLE=TENABLE_ROLE

# Development
DEV_SNOWFLAKE_ACCOUNT=your_dev_account.region
DEV_SNOWFLAKE_USER=your_dev_username
DEV_SNOWFLAKE_PASSWORD=your_dev_password
DEV_SNOWFLAKE_WAREHOUSE=DEV_COMPUTE_WH
DEV_SNOWFLAKE_DATABASE=TENABLE_DEV_DB
DEV_SNOWFLAKE_SCHEMA=RAW
DEV_SNOWFLAKE_ROLE=DEV_TENABLE_ROLE

# Optional: Data retention (default: 90 days)
DATA_RETENTION_DAYS=90
```

### 2. Snowflake Setup

Create the necessary tables and stage in Snowflake:

```sql
-- Create database and schema
CREATE DATABASE IF NOT EXISTS TENABLE_DB;
CREATE SCHEMA IF NOT EXISTS TENABLE_DB.RAW;
USE SCHEMA TENABLE_DB.RAW;

-- Create file format for JSON
CREATE OR REPLACE FILE FORMAT json_format
TYPE = 'JSON'
STRIP_OUTER_ARRAY = FALSE;

-- Create stage for file uploads
CREATE OR REPLACE STAGE TENABLE_STAGE
FILE_FORMAT = json_format;

-- Create raw data tables
CREATE OR REPLACE TABLE TENABLE_ASSET_DATA (
    DATA VARIANT,
    LOAD_TIMESTAMP TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
);

CREATE OR REPLACE TABLE TENABLE_VULN_DATA (
    DATA VARIANT,
    LOAD_TIMESTAMP TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
);

-- Create cleaned data table
CREATE OR REPLACE TABLE TENABLE_ASSET_DATA_CLEANED (
    asset_id STRING,
    ipv4 STRING,
    hostname STRING,
    network_id STRING,
    network_name STRING,
    os STRING,
    source_tool STRING,
    source_type STRING,
    first_scan_time STRING,
    last_scan_time STRING,
    last_licensed_scan_date STRING,
    has_agent BOOLEAN,
    has_plugin_results BOOLEAN,
    system_type STRING,
    created_at STRING,
    updated_at STRING,
    data_ingestion_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
);
```

### 3. GitLab CI/CD Setup

#### Scheduled Pipeline
1. Go to your GitLab project → **CI/CD** → **Schedules**
2. Click **New schedule**
3. Configure:
   - **Description**: Daily Tenable Data Ingestion
   - **Interval Pattern**: `0 2 * * *` (2 AM UTC daily)
   - **Cron Timezone**: UTC
   - **Target Branch**: `main` or `prod`
   - **Variables**: 
     - `CI_PIPELINE_SOURCE` = `schedule`

#### GitLab Runner Tags
Ensure your GitLab runners have the `local` tag configured in the pipeline.

## 🚀 Usage

### Automatic Daily Execution
The pipeline runs automatically every day at 2 AM UTC via the scheduled trigger.

### Manual Execution
To run manually:
1. Go to **CI/CD** → **Pipelines**
2. Click **Run pipeline**
3. Set variable `MANUAL_RUN=true`
4. Select your target branch
5. Click **Run pipeline**

### Development Testing
To test in development:
1. Push changes to the `dev` branch
2. The pipeline will run automatically with dev credentials
3. Check the pipeline logs for any issues

## 📊 Monitoring & Troubleshooting

### Pipeline Status
Monitor pipeline execution in GitLab:
- **CI/CD** → **Pipelines** for status overview
- Click on specific pipeline to see detailed logs
- Each stage shows progress and any errors

### Common Issues & Solutions

#### 1. Tenable API Rate Limiting
```
Error: 429 Too Many Requests
```
**Solution**: The Go scripts have built-in retry logic. If persistent, check your API quota.

#### 2. Snowflake Connection Issues
```
Error: Failed to connect to Snowflake
```
**Solutions**:
- Verify environment variables are set correctly
- Check Snowflake account status
- Ensure user has proper permissions

#### 3. Large File Upload Issues
```
Error: File too large for upload
```
**Solution**: The Go scripts automatically split files >100MB. Check the `data/` artifacts.

#### 4. Transform Script Failures
```
Error: Table doesn't exist
```
**Solution**: Ensure Snowflake tables are created using the setup SQL.

### Logs Location
- **Export Stage**: Shows Go script output and file counts
- **Ingest Stage**: Shows snowcli upload progress
- **Transform Stage**: Shows Python script transformation results
- **Cleanup Stage**: Shows records deleted and cleanup summary

## 📈 Data Flow Details

### Export Stage
- Runs `export-assets.exe` and `export-vulns.exe`
- Exports yesterday's data by default
- Creates NDJSON files in `tenable-go/data/`
- Files automatically split if >100MB

### Ingest Stage  
- Uses `snowcli` to upload files to Snowflake stage
- Copies data from stage to raw tables
- Handles both asset and vulnerability data
- Maintains data lineage with timestamps

### Transform Stage
- Runs Python script to clean raw data
- Extracts nested JSON fields into columns
- Creates cleaned tables with proper schema
- Adds ingestion timestamps for tracking

### Cleanup Stage
- Removes data older than retention period (default: 90 days)
- Runs on all raw and cleaned tables
- Provides cleanup summary and statistics
- Optimizes tables after cleanup

## 🔒 Security Considerations

### Credentials Management
- All credentials stored as GitLab environment variables
- Separate dev/prod environments
- No credentials in code or logs
- Minimal access principle for service accounts

### Data Handling
- Data encrypted in transit and at rest
- Temporary files cleaned up after processing
- Audit trails maintained in Snowflake
- Access controlled via Snowflake roles

## 🔧 Customization Options

### Changing Export Schedule
Modify the cron expression in GitLab schedules:
- Daily: `0 2 * * *`
- Weekly: `0 2 * * 0` (Sundays)
- Twice daily: `0 2,14 * * *`

### Adjusting Data Retention
Set `DATA_RETENTION_DAYS` environment variable:
```bash
DATA_RETENTION_DAYS=30  # 30 days
DATA_RETENTION_DAYS=180 # 6 months
```

### Custom Date Ranges
For manual runs, you can modify the Go scripts to use different date ranges:
```bash
# In the pipeline, you could add:
- go run ./cmd/export-assets --days_ago 7  # Last week
- go run ./cmd/export-vulns --date 2024-01-01  # Specific date
```

## 📋 Maintenance Tasks

### Weekly Tasks
- Review pipeline success rates
- Check data quality and completeness
- Monitor Snowflake storage usage

### Monthly Tasks
- Review and update credentials if needed
- Analyze data retention requirements
- Update documentation as needed

### Quarterly Tasks
- Review and optimize pipeline performance
- Update dependencies and tools
- Conduct security review

## 🆘 Support & Escalation

### Pipeline Issues
1. Check GitLab pipeline logs
2. Verify environment variables
3. Test individual components manually
4. Contact platform team if infrastructure issues

### Data Issues
1. Check Snowflake table contents
2. Verify transformation logic
3. Compare with source data
4. Contact data team for analysis

### Emergency Procedures
If daily pipeline fails:
1. Check pipeline logs for errors
2. Run manual pipeline if needed
3. Notify stakeholders of any data delays
4. Implement temporary workaround if required

---

*For questions or support, contact the Vulnerability Management team.* 