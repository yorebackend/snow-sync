-- ============================================================================
-- Snowflake TASK: Automated Vulnerability Data MERGE Operation
-- ============================================================================
-- This script creates a Snowflake TASK to automatically run the stored procedure
-- SP_MERGE_TENABLE_VULN_DATA on a schedule.
--
-- Purpose: Regularly merge data from TENABLE_VULN_DATA (variant table) 
--          to TENABLE_VULN_DATA_CLEANED (structured table)
-- ============================================================================

-- Set context (modify these as needed)
USE ROLE ACCOUNTADMIN; -- Or appropriate role with TASK creation privileges
USE DATABASE SECDATA_DEV;
USE SCHEMA RAW;
USE WAREHOUSE COMPUTE_WH; -- Or your warehouse name

-- ============================================================================
-- Create the TASK
-- ============================================================================

CREATE OR REPLACE TASK TASK_MERGE_TENABLE_VULN_DATA
  WAREHOUSE = COMPUTE_WH  -- Specify warehouse to use for task execution
  SCHEDULE = 'USING CRON 0 3 * * * America/Los_Angeles'  -- Run daily at 3 AM PST (after asset merge)
  -- Alternative schedules:
  -- Every hour: 'USING CRON 0 * * * * America/Los_Angeles'
  -- Every 4 hours: 'USING CRON 0 */4 * * * America/Los_Angeles'
  -- Every day at midnight: 'USING CRON 0 0 * * * America/Los_Angeles'
  COMMENT = 'Automated task to merge Tenable vulnerability data from variant table to cleaned table using composite key'
AS
  CALL SP_MERGE_TENABLE_VULN_DATA('SECDATA_DEV', 'RAW');

-- ============================================================================
-- Enable the TASK (tasks are created in suspended state by default)
-- ============================================================================

-- IMPORTANT: Review the task configuration before enabling
-- ALTER TASK TASK_MERGE_TENABLE_VULN_DATA RESUME;

-- ============================================================================
-- Task Management Commands
-- ============================================================================

-- View task status and properties
-- SHOW TASKS LIKE 'TASK_MERGE_TENABLE_VULN_DATA';
-- DESCRIBE TASK TASK_MERGE_TENABLE_VULN_DATA;

-- View task execution history
-- SELECT *
-- FROM TABLE(INFORMATION_SCHEMA.TASK_HISTORY(
--   TASK_NAME => 'TASK_MERGE_TENABLE_VULN_DATA',
--   SCHEDULED_TIME_RANGE_START => DATEADD(DAY, -7, CURRENT_TIMESTAMP())
-- ))
-- ORDER BY SCHEDULED_TIME DESC;

-- Suspend the task (pause execution)
-- ALTER TASK TASK_MERGE_TENABLE_VULN_DATA SUSPEND;

-- Resume the task (restart execution)
-- ALTER TASK TASK_MERGE_TENABLE_VULN_DATA RESUME;

-- Manually execute the task immediately (for testing)
-- EXECUTE TASK TASK_MERGE_TENABLE_VULN_DATA;

-- Modify the schedule
-- ALTER TASK TASK_MERGE_TENABLE_VULN_DATA SET SCHEDULE = 'USING CRON 0 4 * * * America/Los_Angeles';

-- Drop the task (if needed)
-- DROP TASK IF EXISTS TASK_MERGE_TENABLE_VULN_DATA;

-- ============================================================================
-- Monitoring Queries
-- ============================================================================

-- Check last 10 task runs
-- SELECT
--   NAME,
--   STATE,
--   SCHEDULED_TIME,
--   COMPLETED_TIME,
--   RETURN_VALUE,
--   ERROR_CODE,
--   ERROR_MESSAGE
-- FROM TABLE(INFORMATION_SCHEMA.TASK_HISTORY())
-- WHERE NAME = 'TASK_MERGE_TENABLE_VULN_DATA'
-- ORDER BY SCHEDULED_TIME DESC
-- LIMIT 10;

-- Check if task is currently running
-- SELECT
--   NAME,
--   STATE,
--   SCHEDULED_TIME
-- FROM TABLE(INFORMATION_SCHEMA.TASK_HISTORY())
-- WHERE NAME = 'TASK_MERGE_TENABLE_VULN_DATA'
--   AND STATE = 'EXECUTING'
-- ORDER BY SCHEDULED_TIME DESC;

