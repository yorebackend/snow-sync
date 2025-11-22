# ServiceNow to Snowflake - Quick Start Guide

## 🎯 What This Does

Extracts data from **ServiceNow CMDB** (`cmdb_ci_computer` table) and loads it into **Snowflake** for analysis.

---

## ✅ Prerequisites Checklist

Before running, make sure you have:

- [x] ServiceNow API credentials (username/password)
- [x] Snowflake account access
- [x] Snowflake warehouse name
- [x] Go 1.21+ installed
- [x] Filled out `.env` file with your credentials

---

## 📋 Step-by-Step Setup

### **Step 1: Install Dependencies**

```bash
go mod tidy
```

This downloads all required Go packages (Snowflake driver, config loader, etc.)

---

### **Step 2: Fill Out Your `.env` File**

Open `.env` and fill in these **REQUIRED** fields:

```bash
# ServiceNow API Credentials (GET FROM YOUR ADMIN)
SERVICENOW_USERNAME=your_username_here
SERVICENOW_PASSWORD=your_password_here

# Snowflake Warehouse (ALREADY SET, but verify it exists)
SNOWFLAKE_WAREHOUSE=SECURITYENG_MAIN_COR_XS_WH

# Snowflake Authentication (if using SSO/browser login)
SNOWFLAKE_AUTHENTICATOR=externalbrowser

# OR if you have a Snowflake password:
# SNOWFLAKE_PASSWORD=your_snowflake_password
```

**Everything else is already configured!**

---

### **Step 3: Create Snowflake Tables**

Run this SQL script in Snowflake to create the required tables:

```bash
# In Snowflake UI, run this file:
sql/01_create_bronze_table.sql
```

**OR** copy-paste the SQL from that file into Snowflake worksheet and execute.

This creates:
- `SECDATA_DEV.RAW.SERVICENOW_CMDB_CI_COMPUTER_RAW` (main data table)
- `SECDATA_DEV.METADATA.ETL_RUN_LOG` (tracks extraction runs)
- Several helpful views

---

### **Step 4: Test Connections**

Before extracting data, test if everything works:

```bash
go run cmd/extract/main.go -test
```

**Expected output:**
```
[SUCCESS] ServiceNow API connection successful!
[SUCCESS] Snowflake connection successful!
✅ Connection tests passed! Ready to extract data.
```

**If you see errors:**
- ServiceNow error → Check username/password in `.env`
- Snowflake error → Check warehouse name, permissions, or try browser login

---

### **Step 5: Run Your First Extraction! 🚀**

```bash
go run cmd/extract/main.go
```

This will:
1. ✅ Connect to ServiceNow
2. ✅ Extract all records from `cmdb_ci_computer`
3. ✅ Load data into Snowflake
4. ✅ Log the extraction run

**Example output:**
```
[1/6] Loading configuration...
[SUCCESS] Configuration loaded
  → ServiceNow Instance: avalara.service-now.com
  → Snowflake Database: SECDATA_DEV.RAW.SERVICENOW_CMDB_CI_COMPUTER_RAW

[2/6] Connecting to ServiceNow...
[SUCCESS] ServiceNow API connection successful!

[3/6] Connecting to Snowflake...
[SUCCESS] Connected to Snowflake!

[4/6] Extracting data from ServiceNow...
  → Table: cmdb_ci_computer
[INFO] Fetched 10000 records (total so far: 10000)
[INFO] Fetched 5234 records (total so far: 15234)
[SUCCESS] Extraction complete!
  → Records extracted: 15234
  → Duration: 45s

[5/6] Loading data to Snowflake...
[INFO] Loaded 100/15234 records
[INFO] Loaded 1000/15234 records
...
[SUCCESS] Data loaded successfully!
  → Records inserted/updated: 15234
  → Load duration: 12s

[6/6] Verifying data in Snowflake...
  → Total records in table: 15234

✅ EXTRACTION COMPLETE!
Total Time: 57s
Success Rate: 100.00%
```

---

## 🔍 Verify Data in Snowflake

After extraction, run these queries in Snowflake:

### **1. View raw data:**
```sql
USE DATABASE SECDATA_DEV;
USE SCHEMA RAW;

-- Check total records
SELECT COUNT(*) FROM SERVICENOW_CMDB_CI_COMPUTER_RAW;

-- View sample records
SELECT * FROM SERVICENOW_CMDB_CI_COMPUTER_RAW LIMIT 10;
```

### **2. View structured data (easier to read):**
```sql
-- This view flattens the JSON into columns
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

### **3. Check extraction logs:**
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

---

## 🛠️ Advanced Usage

### **Extract a Different Table**

```bash
go run cmd/extract/main.go -table cmdb_ci_server
```

Available tables:
- `cmdb_ci_computer` - Computers/Laptops
- `cmdb_ci_server` - Servers
- `cmdb_ci_vm_instance` - Virtual Machines
- `cmdb_ci_ec2_instance` - AWS EC2
- `cmdb_ci_cloud_service_account` - Cloud Accounts

### **Schedule Automated Runs**

Add to crontab for daily extraction at 2 AM:

```bash
0 2 * * * cd /path/to/snow-sync && go run cmd/extract/main.go >> logs/daily_extraction.log 2>&1
```

---

## 🚨 Troubleshooting

### **Error: "SERVICENOW_USERNAME is required"**
→ Fill in ServiceNow credentials in `.env` file

### **Error: "connection test failed"**
→ Check if:
1. ServiceNow username/password are correct
2. You have API access enabled in ServiceNow
3. ServiceNow instance URL is correct (`avalara.service-now.com`)

### **Error: "failed to ping database"**
→ Snowflake connection issue:
1. Check warehouse name: `SECURITYENG_MAIN_COR_XS_WH`
2. Try browser authentication (should open a browser window)
3. Verify you have permissions on `SECDATA_DEV` database

### **Error: "table does not exist"**
→ Run the SQL setup script:
```bash
# Copy sql/01_create_bronze_table.sql and run it in Snowflake
```

### **Extraction is slow**
→ Increase page size in `.env`:
```bash
SERVICENOW_PAGE_SIZE=20000
```

---

## 📊 Data Flow Diagram

```
ServiceNow CMDB
     ↓
[ServiceNow REST API]
     ↓
[Golang Extraction Script]
     ↓
[Snowflake SECDATA_DEV.RAW]
     ↓
[SQL Views for Analysis]
```

---

## 🎯 Next Steps

1. ✅ Run first extraction
2. ✅ Verify data in Snowflake
3. ✅ Set up scheduled daily runs
4. ✅ Create dashboards using the views
5. ✅ Expand to other CMDB tables

---

## 📞 Need Help?

- Check ServiceNow API credentials with your admin
- Verify Snowflake permissions with security team
- Review `.env` file for missing values
- Check logs in `logs/extraction.log`

---

**Good luck!** 🚀
