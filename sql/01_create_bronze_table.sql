-- ============================================================================
-- ServiceNow CMDB Computer Table - Bronze Layer (Raw Data)
-- ============================================================================
-- This script creates the staging table for raw ServiceNow CMDB computer data
-- Database: SECDATA_DEV
-- Schema: RAW
-- Table: SERVICENOW_CMDB_CI_COMPUTER_RAW
-- ============================================================================

USE DATABASE SECDATA_DEV;
USE SCHEMA RAW;
USE WAREHOUSE SECURITYENG_MAIN_COR_XS_WH;

-- ============================================================================
-- 1. Create Bronze Layer Table (Raw JSON Storage)
-- ============================================================================
CREATE TABLE IF NOT EXISTS SERVICENOW_CMDB_CI_COMPUTER_RAW (
    -- Primary Key
    RECORD_ID VARCHAR(100) PRIMARY KEY COMMENT 'ServiceNow sys_id - unique identifier',

    -- Raw Data (stored as JSON)
    RAW_DATA VARIANT COMMENT 'Complete raw JSON record from ServiceNow API',

    -- Extraction Metadata
    EXTRACTED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP() COMMENT 'Timestamp when record was extracted from ServiceNow',
    EXTRACTION_RUN_ID VARCHAR(100) COMMENT 'Unique ID for this extraction run',
    SOURCE_SYSTEM VARCHAR(50) DEFAULT 'SERVICENOW' COMMENT 'Source system name',
    SOURCE_TABLE VARCHAR(100) DEFAULT 'cmdb_ci_computer' COMMENT 'Source table name in ServiceNow',

    -- Data Quality & Tracking
    RECORD_HASH VARCHAR(64) COMMENT 'MD5 hash of raw_data for change detection',
    IS_DELETED BOOLEAN DEFAULT FALSE COMMENT 'Flag for soft-deleted records',
    LAST_MODIFIED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP() COMMENT 'Last time this record was updated in Snowflake',

    -- Audit Fields
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP() COMMENT 'First time record was inserted',
    CREATED_BY VARCHAR(100) DEFAULT CURRENT_USER() COMMENT 'User who created the record'
) COMMENT = 'Bronze layer: Raw ServiceNow CMDB Computer data stored as JSON. No transformations applied.'
;

-- ============================================================================
-- 2. Create Indexes for Performance
-- ============================================================================
-- Clustering key for better query performance
ALTER TABLE SERVICENOW_CMDB_CI_COMPUTER_RAW
CLUSTER BY (EXTRACTED_AT, RECORD_ID);

-- ============================================================================
-- 3. Create Metadata Table for Tracking Extraction Runs
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS METADATA COMMENT = 'Schema for ETL metadata and audit logs';

USE SCHEMA METADATA;

CREATE TABLE IF NOT EXISTS ETL_RUN_LOG (
    RUN_ID VARCHAR(100) PRIMARY KEY COMMENT 'Unique identifier for extraction run',
    RUN_TYPE VARCHAR(50) COMMENT 'Type: FULL or INCREMENTAL',
    SOURCE_SYSTEM VARCHAR(50) COMMENT 'Source system (SERVICENOW)',
    SOURCE_TABLE VARCHAR(100) COMMENT 'Source table name',
    TARGET_DATABASE VARCHAR(100) COMMENT 'Target Snowflake database',
    TARGET_SCHEMA VARCHAR(100) COMMENT 'Target Snowflake schema',
    TARGET_TABLE VARCHAR(100) COMMENT 'Target Snowflake table',

    -- Run Statistics
    START_TIME TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP() COMMENT 'Extraction start time',
    END_TIME TIMESTAMP_NTZ COMMENT 'Extraction end time',
    DURATION_SECONDS NUMBER COMMENT 'Duration in seconds',
    STATUS VARCHAR(20) COMMENT 'Status: RUNNING, SUCCESS, FAILED',

    -- Data Statistics
    RECORDS_EXTRACTED NUMBER DEFAULT 0 COMMENT 'Total records extracted',
    RECORDS_INSERTED NUMBER DEFAULT 0 COMMENT 'New records inserted',
    RECORDS_UPDATED NUMBER DEFAULT 0 COMMENT 'Existing records updated',
    RECORDS_FAILED NUMBER DEFAULT 0 COMMENT 'Records that failed to load',

    -- Error Tracking
    ERROR_MESSAGE VARCHAR(5000) COMMENT 'Error message if failed',
    ERROR_STACK VARCHAR(10000) COMMENT 'Error stack trace',

    -- Additional Info
    EXTRACTION_CONFIG VARIANT COMMENT 'Configuration used for extraction (JSON)',
    CREATED_BY VARCHAR(100) DEFAULT CURRENT_USER() COMMENT 'User who ran extraction'
) COMMENT = 'Tracks all ETL extraction runs with statistics and error logs'
;

-- ============================================================================
-- 4. Create Views for Easy Data Access
-- ============================================================================
USE SCHEMA RAW;

-- View 1: Latest records only (most recent extraction)
CREATE OR REPLACE VIEW V_SERVICENOW_CMDB_COMPUTER_LATEST AS
SELECT
    RECORD_ID,
    RAW_DATA,
    EXTRACTED_AT,
    EXTRACTION_RUN_ID,
    RECORD_HASH
FROM SERVICENOW_CMDB_CI_COMPUTER_RAW
WHERE EXTRACTED_AT = (SELECT MAX(EXTRACTED_AT) FROM SERVICENOW_CMDB_CI_COMPUTER_RAW)
  AND IS_DELETED = FALSE
ORDER BY RECORD_ID
;

-- View 2: Flattened view with key fields extracted from JSON
CREATE OR REPLACE VIEW V_SERVICENOW_CMDB_COMPUTER_STRUCTURED AS
SELECT
    RECORD_ID,

    -- Identity Fields
    RAW_DATA:sys_id::VARCHAR AS SYS_ID,
    RAW_DATA:name::VARCHAR AS NAME,
    RAW_DATA:asset_tag::VARCHAR AS ASSET_TAG,
    RAW_DATA:serial_number::VARCHAR AS SERIAL_NUMBER,
    RAW_DATA:host_name::VARCHAR AS HOST_NAME,

    -- Network Fields
    RAW_DATA:ip_address::VARCHAR AS IP_ADDRESS,
    RAW_DATA:mac_address::VARCHAR AS MAC_ADDRESS,

    -- Classification
    RAW_DATA:sys_class_name::VARCHAR AS CLASS_NAME,
    RAW_DATA:category::VARCHAR AS CATEGORY,
    RAW_DATA:subcategory::VARCHAR AS SUBCATEGORY,
    RAW_DATA:environment::VARCHAR AS ENVIRONMENT,

    -- Status
    RAW_DATA:operational_status::VARCHAR AS OPERATIONAL_STATUS,
    RAW_DATA:install_status::VARCHAR AS INSTALL_STATUS,
    RAW_DATA:state::VARCHAR AS STATE,

    -- Ownership
    RAW_DATA:owned_by::VARCHAR AS OWNED_BY,
    RAW_DATA:managed_by::VARCHAR AS MANAGED_BY,
    RAW_DATA:assigned_to::VARCHAR AS ASSIGNED_TO,
    RAW_DATA:support_group::VARCHAR AS SUPPORT_GROUP,

    -- Location
    RAW_DATA:location::VARCHAR AS LOCATION,
    RAW_DATA:install_date::TIMESTAMP_NTZ AS INSTALL_DATE,

    -- Technical Details
    RAW_DATA:os::VARCHAR AS OPERATING_SYSTEM,
    RAW_DATA:os_version::VARCHAR AS OS_VERSION,
    RAW_DATA:model::VARCHAR AS MODEL,
    RAW_DATA:manufacturer::VARCHAR AS MANUFACTURER,
    RAW_DATA:cpu_count::NUMBER AS CPU_COUNT,
    RAW_DATA:ram::NUMBER AS RAM_GB,
    RAW_DATA:disk_space::NUMBER AS DISK_SPACE_GB,

    -- Audit Fields from ServiceNow
    RAW_DATA:sys_created_on::TIMESTAMP_NTZ AS SERVICENOW_CREATED_ON,
    RAW_DATA:sys_created_by::VARCHAR AS SERVICENOW_CREATED_BY,
    RAW_DATA:sys_updated_on::TIMESTAMP_NTZ AS SERVICENOW_UPDATED_ON,
    RAW_DATA:sys_updated_by::VARCHAR AS SERVICENOW_UPDATED_BY,

    -- Snowflake Metadata
    EXTRACTED_AT,
    EXTRACTION_RUN_ID,
    CREATED_AT AS SNOWFLAKE_CREATED_AT

FROM SERVICENOW_CMDB_CI_COMPUTER_RAW
WHERE IS_DELETED = FALSE
ORDER BY EXTRACTED_AT DESC, RECORD_ID
;

-- ============================================================================
-- 5. Create Monitoring Views
-- ============================================================================

-- Data Freshness Monitor
CREATE OR REPLACE VIEW METADATA.V_EXTRACTION_FRESHNESS AS
SELECT
    SOURCE_TABLE,
    MAX(EXTRACTED_AT) AS LAST_EXTRACTION_TIME,
    DATEDIFF('hour', MAX(EXTRACTED_AT), CURRENT_TIMESTAMP()) AS HOURS_SINCE_LAST_EXTRACTION,
    COUNT(DISTINCT RECORD_ID) AS TOTAL_RECORDS,
    CASE
        WHEN DATEDIFF('hour', MAX(EXTRACTED_AT), CURRENT_TIMESTAMP()) < 24 THEN 'FRESH'
        WHEN DATEDIFF('hour', MAX(EXTRACTED_AT), CURRENT_TIMESTAMP()) < 48 THEN 'WARNING'
        ELSE 'STALE'
    END AS FRESHNESS_STATUS
FROM RAW.SERVICENOW_CMDB_CI_COMPUTER_RAW
GROUP BY SOURCE_TABLE
;

-- Extraction Run Summary
CREATE OR REPLACE VIEW METADATA.V_ETL_RUN_SUMMARY AS
SELECT
    RUN_ID,
    SOURCE_TABLE,
    RUN_TYPE,
    STATUS,
    START_TIME,
    END_TIME,
    DURATION_SECONDS,
    RECORDS_EXTRACTED,
    RECORDS_INSERTED,
    RECORDS_UPDATED,
    RECORDS_FAILED,
    ERROR_MESSAGE
FROM METADATA.ETL_RUN_LOG
ORDER BY START_TIME DESC
LIMIT 100
;

-- ============================================================================
-- 6. Grant Permissions
-- ============================================================================
-- Grant read access to analysts
GRANT SELECT ON ALL VIEWS IN SCHEMA RAW TO ROLE PUBLIC;
GRANT SELECT ON ALL VIEWS IN SCHEMA METADATA TO ROLE PUBLIC;

-- ============================================================================
-- 7. Validation Queries
-- ============================================================================

-- Check if table was created
SELECT 'Table created successfully' AS STATUS,
       COUNT(*) AS RECORD_COUNT
FROM SERVICENOW_CMDB_CI_COMPUTER_RAW;

-- Show table structure
DESC TABLE SERVICENOW_CMDB_CI_COMPUTER_RAW;

-- Check views
SHOW VIEWS IN SCHEMA RAW LIKE '%SERVICENOW%';
SHOW VIEWS IN SCHEMA METADATA;

-- ============================================================================
-- DONE! Ready to receive data from Golang extraction script
-- ============================================================================

SELECT 'Setup complete! Ready to extract data from ServiceNow.' AS MESSAGE;
