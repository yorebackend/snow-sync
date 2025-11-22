# ServiceNow to Snowflake Data Extraction Pipeline

Extract CMDB data from **ServiceNow** and load it into **Snowflake** for centralized asset management and analytics.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Usage](#usage)
- [Snowflake Setup](#snowflake-setup)
- [Troubleshooting](#troubleshooting)
- [Architecture](#architecture)

---

## 🎯 Overview

This pipeline extracts Configuration Management Database (CMDB) data from ServiceNow using REST API and loads it into Snowflake for:
- Centralized asset inventory
- Cross-system data correlation
- Analytics and reporting
- Compliance auditing

**Current Implementation:** Extracts `cmdb_ci_computer` table (expandable to other CMDB tables)

---

## ✨ Features

- ✅ **ServiceNow REST API Integration** - Paginated data extraction with retry logic
- ✅ **Snowflake Bronze Layer** - Raw JSON storage with metadata tracking
- ✅ **Change Detection** - MD5 hash-based incremental updates
- ✅ **Audit Logging** - Complete ETL run tracking and statistics
- ✅ **Error Handling** - Comprehensive error handling and recovery
- ✅ **Flexible Authentication** - Supports username/password and OAuth
- ✅ **Data Quality Views** - Pre-built SQL views for structured data access
- ✅ **Production Ready** - Connection pooling, timeouts, and retry mechanisms

---

## 📦 Prerequisites

### Required Software
- **Go 1.21+** - [Download Go](https://go.dev/dl/)
- **Git** - For cloning the repository
- **Snowflake Account** - With database/schema creation permissions

### Required Access
- **ServiceNow API Credentials**
  - Username and password OR OAuth token
  - Read access to CMDB tables (cmdb_ci_*)

- **Snowflake Credentials**
  - Account: `AVALARA-AVALARA_AWS_US_WEST_2`
  - Warehouse: `SECURITYENG_MAIN_COR_XS_WH`
  - Database: `SECDATA_DEV`
  - Schema: `RAW`

---

## 🚀 Quick Start

### **Step 1: Clone and Setup**

```bash
# Clone the repository
git clone <your-repo-url>
cd snow-sync

# Install dependencies
go mod tidy
```

### **Step 2: Configure Credentials**

Edit the `.env` file and add your credentials:

```bash
# ServiceNow API Credentials (GET FROM YOUR ADMIN)
SERVICENOW_USERNAME=your_username_here
SERVICENOW_PASSWORD=your_password_here

# Snowflake is already configured, verify warehouse exists:
SNOWFLAKE_WAREHOUSE=SECURITYENG_MAIN_COR_XS_WH
```

### **Step 3: Create Snowflake Tables**

Run the SQL script in Snowflake:

```sql
-- Copy and paste contents of sql/01_create_bronze_table.sql into Snowflake
-- This creates:
-- - SERVICENOW_CMDB_CI_COMPUTER_RAW (main table)
-- - ETL_RUN_LOG (metadata table)
-- - Several useful views
```

### **Step 4: Test Connections**

```bash
# Test ServiceNow and Snowflake connectivity
go run cmd/extract/main.go -test
```

**Expected Output:**
```
✅ ServiceNow API connection successful!
✅ Snowflake connection successful!
```

### **Step 5: Run Extraction**

```bash
# Extract data from cmdb_ci_computer table
go run cmd/extract/main.go
```

**Example Output:**
```
[1/6] Loading configuration...
[2/6] Connecting to ServiceNow...
[SUCCESS] ServiceNow API connection successful!
[3/6] Connecting to Snowflake...
[SUCCESS] Connected to Snowflake!
[4/6] Extracting data from ServiceNow...
[INFO] Fetched 10000 records
[SUCCESS] Extraction complete! Total records: 15234
[5/6] Loading data to Snowflake...
[SUCCESS] Data loaded successfully!
[6/6] Verifying data in Snowflake...
✅ EXTRACTION COMPLETE!
```

---

## 📁 Project Structure

```
snow-sync/
├── .env                              # Configuration (credentials)
├── README.md                         # This file
├── QUICK_START.md                    # Detailed step-by-step guide
│
├── cmd/
│   └── extract/
│       └── main.go                   # Main extraction script
│
├── pkg/
│   ├── config/
│   │   └── config.go                 # Configuration loader (.env)
│   ├── servicenow/
│   │   └── client.go                 # ServiceNow REST API client
│   └── snowclient/
│       └── client.go                 # Snowflake database client
│
├── sql/
│   └── 01_create_bronze_table.sql    # Snowflake table creation
│
├── go.mod                            # Go dependencies
└── go.sum                            # Dependency checksums
```

---

## ⚙️ Configuration

All configuration is managed through the `.env` file:

### ServiceNow Configuration

```bash
# Instance
SERVICENOW_INSTANCE=avalara.service-now.com
SERVICENOW_BASE_URL=https://avalara.service-now.com

# Authentication (Option 1: Username/Password)
SERVICENOW_USERNAME=your_username
SERVICENOW_PASSWORD=your_password

# Authentication (Option 2: OAuth Token)
# SERVICENOW_OAUTH_TOKEN=your_token

# API Settings
SERVICENOW_TIMEOUT=30s
SERVICENOW_PAGE_SIZE=10000
SERVICENOW_MAX_RETRIES=3
SERVICENOW_TABLE_NAME=cmdb_ci_computer
```

### Snowflake Configuration

```bash
# Account Details
SNOWFLAKE_ACCOUNT=AVALARA-AVALARA_AWS_US_WEST_2
SNOWFLAKE_USER=YOUR.EMAIL@AVALARA.COM
SNOWFLAKE_ROLE=PUBLIC
SNOWFLAKE_WAREHOUSE=SECURITYENG_MAIN_COR_XS_WH
SNOWFLAKE_DATABASE=SECDATA_DEV
SNOWFLAKE_SCHEMA=RAW

# Authentication (externalbrowser = SSO)
SNOWFLAKE_AUTHENTICATOR=externalbrowser

# Target Table
SNOWFLAKE_TABLE_NAME=SERVICENOW_CMDB_CI_COMPUTER_RAW
```

### Extraction Settings

```bash
# Mode: full or incremental
EXTRACTION_MODE=full

# Performance
WORKER_POOL_SIZE=5
SNOWFLAKE_BATCH_SIZE=1000

# Error Handling
FAIL_ON_ERROR=false
MAX_ERRORS=100
RETRY_DELAY_SECONDS=5
```

---

## 💻 Usage

### Basic Extraction

```bash
# Extract cmdb_ci_computer (default table)
go run cmd/extract/main.go
```

### Extract Different Table

```bash
# Extract servers
go run cmd/extract/main.go -table cmdb_ci_server

# Extract VMs
go run cmd/extract/main.go -table cmdb_ci_vm_instance

# Extract EC2 instances
go run cmd/extract/main.go -table cmdb_ci_ec2_instance
```

### Test Mode

```bash
# Test connections without extracting data
go run cmd/extract/main.go -test
```

### Available ServiceNow Tables

| Table Name | Description |
|-----------|-------------|
| `cmdb_ci_computer` | Desktop/Laptop computers |
| `cmdb_ci_server` | Physical servers |
| `cmdb_ci_vm_instance` | Virtual machines |
| `cmdb_ci_ec2_instance` | AWS EC2 instances |
| `cmdb_ci_cloud_service_account` | Cloud accounts (AWS/Azure/GCP) |
| `cmdb_ci_vpc` | Virtual Private Clouds |
| `cmdb_ci_subnet` | Network subnets |
| `cmdb_ci_ip_address` | IP addresses |
| `cmdb_ci_netgear` | Network devices/routers |
| `alm_hardware` | Hardware assets |

---

## 🗄️ Snowflake Setup

### Database Schema

**Bronze Layer (Raw Data):**
```
SECDATA_DEV.RAW.SERVICENOW_CMDB_CI_COMPUTER_RAW
```

**Metadata:**
```
SECDATA_DEV.METADATA.ETL_RUN_LOG
```

### Querying Data

#### View Raw Data
```sql
USE DATABASE SECDATA_DEV;
USE SCHEMA RAW;

-- Count total records
SELECT COUNT(*) FROM SERVICENOW_CMDB_CI_COMPUTER_RAW;

-- View sample records
SELECT * FROM SERVICENOW_CMDB_CI_COMPUTER_RAW LIMIT 10;
```

#### View Structured Data
```sql
-- Use the pre-built view for structured columns
SELECT
    NAME,
    HOST_NAME,
    IP_ADDRESS,
    OPERATING_SYSTEM,
    OPERATIONAL_STATUS,
    OWNED_BY,
    EXTRACTED_AT
FROM V_SERVICENOW_CMDB_COMPUTER_STRUCTURED
LIMIT 100;
```

#### Check Extraction Logs
```sql
USE SCHEMA METADATA;

SELECT
    RUN_ID,
    SOURCE_TABLE,
    START_TIME,
    DURATION_SECONDS,
    RECORDS_EXTRACTED,
    RECORDS_INSERTED,
    STATUS
FROM ETL_RUN_LOG
ORDER BY START_TIME DESC
LIMIT 10;
```

#### Monitor Data Freshness
```sql
SELECT
    SOURCE_TABLE,
    LAST_EXTRACTION_TIME,
    HOURS_SINCE_LAST_EXTRACTION,
    FRESHNESS_STATUS
FROM METADATA.V_EXTRACTION_FRESHNESS;
```

---

## 🔧 Troubleshooting

### ServiceNow Connection Issues

**Error:** `connection test failed`

**Solutions:**
1. Verify username/password in `.env`
2. Check if you have API access enabled in ServiceNow
3. Try generating an OAuth token instead
4. Contact ServiceNow admin for API credentials

**How to get ServiceNow credentials:**
```bash
# Option 1: Search in ServiceNow
# - Login to ServiceNow
# - Search for "System OAuth" or "REST API Explorer"
# - Generate a personal access token

# Option 2: Request from admin
# - Email your ServiceNow administrator
# - Request API credentials for CMDB table access
```

### Snowflake Connection Issues

**Error:** `failed to ping database`

**Solutions:**
1. Verify warehouse exists: `SHOW WAREHOUSES;`
2. Check if using correct authenticator (externalbrowser for SSO)
3. Verify permissions on SECDATA_DEV database
4. Try browser authentication (should open browser window)

**Test Snowflake manually:**
```bash
# In Snowflake UI, run:
USE WAREHOUSE SECURITYENG_MAIN_COR_XS_WH;
USE DATABASE SECDATA_DEV;
USE SCHEMA RAW;
SELECT CURRENT_VERSION();
```

### Table Does Not Exist

**Error:** `table does not exist`

**Solution:**
Run the SQL setup script:
```sql
-- In Snowflake, execute:
-- sql/01_create_bronze_table.sql
```

### Slow Extraction

**Issue:** Extraction taking too long

**Solutions:**
1. Increase page size in `.env`:
   ```bash
   SERVICENOW_PAGE_SIZE=20000
   ```

2. Check ServiceNow API rate limits
3. Verify network connectivity

---

## 🏗️ Architecture

### Data Flow

```
┌─────────────────┐
│  ServiceNow     │
│  CMDB Tables    │
└────────┬────────┘
         │
         │ REST API
         │ (Paginated)
         ▼
┌─────────────────┐
│  Golang         │
│  Extraction     │
│  Script         │
└────────┬────────┘
         │
         │ JDBC
         │ (Batch Insert)
         ▼
┌─────────────────┐
│  Snowflake      │
│  Bronze Layer   │
│  (Raw JSON)     │
└────────┬────────┘
         │
         │ SQL Views
         ▼
┌─────────────────┐
│  Structured     │
│  Data Views     │
│  (Analytics)    │
└─────────────────┘
```

### Components

**1. ServiceNow Client (`pkg/servicenow/client.go`)**
- Connects to ServiceNow REST API
- Handles pagination and retries
- Extracts records in batches

**2. Snowflake Client (`pkg/snowclient/client.go`)**
- Connects to Snowflake via JDBC
- Performs batch inserts/updates (MERGE)
- Logs extraction runs to metadata table

**3. Config Loader (`pkg/config/config.go`)**
- Reads `.env` file
- Validates required configuration
- Provides typed config structs

**4. Main Script (`cmd/extract/main.go`)**
- Orchestrates the full extraction pipeline
- Error handling and logging
- Progress reporting

---

## 📅 Scheduling (Optional)

### Cron Job for Daily Extraction

```bash
# Add to crontab: crontab -e
# Run every day at 2 AM (replace /path/to/snow-sync with your actual path)
0 2 * * * cd /path/to/snow-sync && go run cmd/extract/main.go >> logs/daily.log 2>&1
```

### GitLab CI/CD Pipeline

A `.gitlab-ci.yml` file is already configured with:

- **build_and_test** - Tests connections before extraction
- **extract_servicenow_data** - Automated scheduled extraction
- **extract_specific_table** - Manual extraction for specific tables
- **daily_sync** - Daily scheduled sync

Configure GitLab CI/CD variables in your project settings:
- `SERVICENOW_USERNAME`
- `SERVICENOW_PASSWORD`
- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_USER`
- `SNOWFLAKE_WAREHOUSE`
- `SNOWFLAKE_DATABASE`
- `SNOWFLAKE_SCHEMA`

---

## 📊 Data Quality

### Built-in Features

- ✅ **Duplicate Detection** - Primary key constraint on `RECORD_ID`
- ✅ **Change Tracking** - MD5 hash comparison for incremental updates
- ✅ **Audit Trail** - Complete extraction history in `ETL_RUN_LOG`
- ✅ **Freshness Monitoring** - Alerts for stale data (>24 hours)
- ✅ **Error Logging** - Failed records logged with error messages

### Monitoring Queries

```sql
-- Data completeness check
SELECT
    COUNT(*) as total_records,
    COUNT(DISTINCT RECORD_ID) as unique_records,
    COUNT(*) - COUNT(DISTINCT RECORD_ID) as duplicates
FROM SERVICENOW_CMDB_CI_COMPUTER_RAW;

-- Extraction success rate
SELECT
    RUN_ID,
    RECORDS_EXTRACTED,
    RECORDS_INSERTED,
    RECORDS_FAILED,
    (RECORDS_INSERTED * 100.0 / RECORDS_EXTRACTED) as success_rate_pct
FROM METADATA.ETL_RUN_LOG
ORDER BY START_TIME DESC
LIMIT 10;
```

---

## 🔐 Security

### Credentials Management
- ✅ All secrets stored in `.env` (never committed to git)
- ✅ `.env` added to `.gitignore`
- ✅ Support for OAuth tokens (no password storage)
- ✅ Snowflake SSO authentication (externalbrowser)

### Best Practices
- Use service accounts for API access
- Rotate credentials regularly
- Use read-only permissions for ServiceNow API
- Restrict Snowflake role to minimum required permissions

---

## 📚 Additional Resources

- [ServiceNow REST API Documentation](https://developer.servicenow.com/dev.do#!/reference/api/vancouver/rest)
- [Snowflake Go Driver](https://docs.snowflake.com/en/user-guide/go-driver)
- [QUICK_START.md](./QUICK_START.md) - Detailed step-by-step guide

---

## 📞 Support

**For Issues:**
1. Check [Troubleshooting](#troubleshooting) section
2. Verify `.env` configuration
3. Test connections with `-test` flag
4. Review Snowflake permissions

**For ServiceNow API Access:**
- Contact ServiceNow administrator
- Request API credentials for CMDB tables

**For Snowflake Access:**
- Verify warehouse: `SECURITYENG_MAIN_COR_XS_WH`
- Check database permissions: `SECDATA_DEV`

---

## ✅ Next Steps

1. ✅ Get ServiceNow API credentials
2. ✅ Update `.env` with credentials
3. ✅ Run Snowflake setup SQL
4. ✅ Test connections: `go run cmd/extract/main.go -test`
5. ✅ Run first extraction: `go run cmd/extract/main.go`
6. ✅ Verify data in Snowflake
7. ✅ Schedule automated runs (optional)

---

**Project maintained by Avalara Security Engineering Team**
