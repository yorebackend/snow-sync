# Tenable Data Ingestion Pipeline

🚀 **Fully Automated** daily data ingestion from Tenable.io to Snowflake using GitLab CI/CD

## 🌟 Overview

This project provides a complete automation solution for ingesting Tenable vulnerability and asset data into Snowflake. It replaces manual processes with a robust, scheduled pipeline that runs daily.

### What This Automates

✅ **Daily data export** from Tenable.io API  
✅ **Automatic Snowflake ingestion** using snowcli  
✅ **Data transformation** to clean, structured tables  
✅ **Cleanup** of old data to manage storage costs  
✅ **Error handling** and retry logic  
✅ **Monitoring** and logging throughout  

## 🏗️ Architecture

```
Tenable.io API → Go Scripts → NDJSON Files → Snowflake Stage → Raw Tables → Transform → Clean Tables
```

**Pipeline Stages:**
1. **Export**: Go scripts fetch yesterday's data from Tenable API
2. **Ingest**: Upload NDJSON files to Snowflake via snowcli
3. **Transform**: Python scripts clean and structure the data
4. **Cleanup**: Remove data older than retention period (90 days default)

## 🚀 Quick Start

### For New Users

1. **Run the setup script**:
   ```bash
   chmod +x automation/scripts/setup_automation.sh
   ./automation/scripts/setup_automation.sh
   ```

2. **Follow the full setup guide**: [automation/docs/AUTOMATION_SETUP.md](automation/docs/AUTOMATION_SETUP.md)

### For Existing Users

The pipeline runs **automatically every day at 2 AM UTC**. To run manually:

1. Go to **CI/CD** → **Pipelines** in GitLab
2. Click **Run pipeline**
3. Set `MANUAL_RUN=true`
4. Click **Run pipeline**

## 📁 Project Structure

```
tenable-data-ingestion/
├── .gitlab-ci.yml           # Main CI/CD pipeline
├── tenable-go/              # Go export applications
│   ├── cmd/
│   │   ├── export-assets/   # Asset export tool
│   │   └── export-vulns/    # Vulnerability export tool
│   ├── data/                # Output directory (NDJSON files)
│   └── README.md           # Go tools documentation
├── automation/              # Automation and pipeline files
│   ├── scripts/             # Python automation scripts
│   │   ├── transform_tenable_data.py    # Data transformation
│   │   ├── cleanup_old_data.py          # Data cleanup
│   │   ├── check_pipeline_status.py     # Pipeline monitoring
│   │   ├── setup_automation.sh          # Setup script
│   │   └── requirements.txt             # Python dependencies
│   └── docs/                # Automation documentation
│       └── AUTOMATION_SETUP.md         # Complete setup guide
└── README.md               # This file
```

## 🔧 Key Features

### High-Performance Data Export
- **Go-based tools** for 10-15x faster data extraction
- **Concurrent processing** with automatic rate limiting
- **Automatic file splitting** for large datasets (>100MB)
- **Smart date handling** for daily automation

### Robust Snowflake Integration
- **Automated stage management** with snowcli
- **Transactional loading** with error recovery
- **Data lineage tracking** with timestamps
- **Environment separation** (dev/prod)

### Intelligent Data Management
- **Automatic data transformation** replicating Snowflake worksheets
- **Configurable retention policies** (default: 90 days)
- **Storage optimization** with cleanup and analysis
- **Data quality monitoring** with detailed logging

### Production-Ready Pipeline
- **Scheduled daily execution** at 2 AM UTC
- **Comprehensive error handling** with retries
- **Security-first design** with encrypted credentials
- **Full audit trail** and monitoring

## 📊 Data Flow

1. **Tenable API** → Asset and vulnerability data from yesterday
2. **Go Scripts** → High-performance concurrent export to NDJSON
3. **GitLab CI/CD** → Automated pipeline orchestration
4. **Snowflake Stage** → Secure file upload via snowcli
5. **Raw Tables** → JSON variant storage with metadata
6. **Transform** → Python scripts extract to structured columns
7. **Clean Tables** → Production-ready analytics tables

## 🔒 Security & Compliance

### Traditional Security (Environment Variables)
- **Encrypted credentials** stored in GitLab environment variables
- **Separate dev/prod environments** with different API keys
- **No credentials in code** or logs

### Enhanced Security (HashiCorp Vault Integration) 🆕
- **🗝️ Centralized secret management** with HashiCorp Vault
- **🔄 Automatic secret rotation** and access control
- **📋 Comprehensive audit trails** for all secret access
- **🛡️ Advanced encryption** at rest and in transit
- **🎯 Fine-grained permissions** with Vault policies

### Common Security Features
- **Data encryption** in transit and at rest
- **Access control** via Snowflake RBAC
- **Audit logging** throughout the pipeline

## 📈 Monitoring & Observability

- **Pipeline status** visible in GitLab CI/CD interface
- **Detailed logging** for each stage with timestamps
- **Data quality metrics** and transformation summaries
- **Error alerts** with automatic retry logic
- **Performance tracking** with execution times

### Health Check

Use the status checker to monitor pipeline health:
```bash
python3 automation/scripts/check_pipeline_status.py
```

This provides:
- ✅ Overall pipeline health
- 📊 Table status and record counts  
- 📈 Daily ingestion patterns
- 🕐 Data freshness metrics
- 💡 Actionable recommendations

## 🛠️ Customization

### Schedule Changes
Modify the GitLab schedule cron expression:
- **Daily**: `0 2 * * *` (2 AM UTC)
- **Weekly**: `0 2 * * 0` (Sundays at 2 AM UTC)
- **Twice daily**: `0 2,14 * * *` (2 AM and 2 PM UTC)

### Data Retention
Set `DATA_RETENTION_DAYS` environment variable:
```bash
DATA_RETENTION_DAYS=30   # 30 days
DATA_RETENTION_DAYS=180  # 6 months
```

### Historical Data
For manual runs with custom date ranges:
```bash
# Last week's data
go run ./cmd/export-assets --days_ago 7
go run ./cmd/export-vulns --days_ago 7

# Specific date
go run ./cmd/export-assets --date 2024-01-01
go run ./cmd/export-vulns --date 2024-01-01
```

## 📚 Documentation

- **[Complete Setup Guide](automation/docs/AUTOMATION_SETUP.md)** - Detailed configuration and setup
- **[HashiCorp Vault Integration](automation/docs/VAULT_SETUP.md)** - 🆕 Secure credential management
- **[Go Tools Documentation](tenable-go/README.md)** - Export tools usage and features
- **Pipeline Configuration** - See `.gitlab-ci.yml` for stage definitions
- **Python Scripts** - Inline documentation in `automation/scripts/` directory

### 🗝️ Using HashiCorp Vault (Optional)

For enhanced security, you can use HashiCorp Vault instead of GitLab environment variables:

```bash
# Fix Vault PATH issue (Windows)
PowerShell -ExecutionPolicy Bypass -File automation/scripts/fix_vault_path.ps1

# Test Vault integration
python automation/scripts/vault_config.py --action test --environment prod

# Run scripts with Vault
python automation/scripts/vault_wrapper.py transform --environment prod
python automation/scripts/vault_wrapper.py cleanup --environment prod
python automation/scripts/vault_wrapper.py status --environment prod
```

**Vault Benefits:**
- 🔐 Centralized secret management
- 🔄 Automatic credential rotation  
- 📋 Full audit trails
- 🎯 Fine-grained access control

## 🆘 Troubleshooting

### Common Issues

1. **API Rate Limiting**: Built-in retry logic handles this automatically
2. **Large File Handling**: Files >100MB are automatically split
3. **Snowflake Connection**: Verify environment variables and permissions
4. **Transform Failures**: Ensure Snowflake tables exist (see setup guide)

### Getting Help

1. **Check pipeline logs** in GitLab CI/CD interface
2. **Review error messages** in each stage
3. **Validate environment variables** and credentials
4. **Contact the vulnerability management team** for support

## 🚦 Status

✅ **Production Ready** - Fully automated daily pipeline  
✅ **Battle Tested** - Handles large datasets and API limits  
✅ **Well Documented** - Complete setup and troubleshooting guides  
✅ **Actively Maintained** - Regular updates and improvements  

---

*This project replaces manual data ingestion processes with a robust, automated pipeline that ensures reliable daily data delivery to Snowflake for vulnerability management and asset tracking.*
