#!/usr/bin/env python3
"""
Snowflake MERGE Execution Script for Vulnerabilities

This script executes the MERGE operation to load data from the variant table
(TENABLE_VULN_DATA) to the structured table (TENABLE_VULN_DATA_CLEANED).
"""

import os
import sys
import logging
import snowflake.connector
from snowflake.connector import Error as SnowflakeError
from typing import Dict, Any
import base64
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def get_snowflake_connection() -> snowflake.connector.SnowflakeConnection:
    """Create Snowflake connection using environment variables (DER base64 key)"""
    account = os.environ.get('SNOWFLAKE_ACCOUNT')
    user = os.environ.get('SNOWFLAKE_USER')
    role = os.environ.get('SNOWFLAKE_ROLE')
    warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE')
    database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
    schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

    private_key_b64 = os.environ.get('SNOWFLAKE_PRIVATE_KEY_BASE64')
    passphrase = ''
    if 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64' in os.environ:
        passphrase = base64.b64decode(os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64']).decode('utf-8')
    elif 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE' in os.environ:
        passphrase = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']

    if not all([account, user, role, warehouse, private_key_b64]):
        raise ValueError("Missing required Snowflake environment variables")

    try:
        # Decode PEM from base64
        private_key_pem = base64.b64decode(private_key_b64).decode('utf-8')
        key = load_pem_private_key(
            private_key_pem.encode('utf-8'),
            password=passphrase.encode('utf-8') if passphrase else None
        )
        der_key = key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        private_key_b64_der = base64.b64encode(der_key).decode('utf-8')

        conn = snowflake.connector.connect(
            account=account,
            user=user,
            role=role,
            warehouse=warehouse,
            database=database,
            schema=schema,
            private_key=private_key_b64_der
        )
        logger.info(f"Connected to Snowflake: {account}/{database}/{schema}")
        return conn
    except Exception as e:
        logger.error(f"Failed to connect to Snowflake: {e}")
        raise

def execute_merge_operation(conn: snowflake.connector.SnowflakeConnection) -> Dict[str, Any]:
    """Execute the MERGE operation from variant table to structured table for vulnerabilities"""
    
    # Get database and schema from environment
    database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
    schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

    # The MERGE SQL statement (fill in all columns as in your table definition)
    merge_sql = f"""
MERGE INTO {database}.{schema}.TENABLE_VULN_DATA_CLEANED AS T
USING (
  SELECT * FROM (
    SELECT *,
      ROW_NUMBER() OVER (PARTITION BY id ORDER BY last_found DESC) AS rn
    FROM {database}.{schema}.TENABLE_VULN_DATA
  )
  WHERE rn = 1
) AS V
  ON T."id" = V.id
WHEN MATCHED THEN
  UPDATE SET
    "age_in_days" = V.age_in_days,
    "asset_display_fqdn" = V.asset_display_fqdn,
    "asset_display_ipv4_address" = V.asset_display_ipv4_address,
    "asset_display_ipv6_address" = V.asset_display_ipv6_address,
    "asset_display_mac_address" = V.asset_display_mac_address,
    "asset_hostname" = V.asset_hostname,
    "asset_uuid" = V.asset_uuid,
    "asset_ipv4_addresses" = V.asset_ipv4_addresses,
    "asset_name" = V.asset_name,
    "asset_netbios_name" = V.asset_netbios_name,
    "asset_network_id" = V.asset_network_id,
    "asset_network_name" = V.asset_network_name,
    "asset_operating_system" = V.asset_operating_system,
    "asset_system_type" = V.asset_system_type,
    "asset_tags" = V.asset_tags,
    "asset_tracked" = V.asset_tracked,
    "default_account" = V.default_account,
    "definition_bugtraq" = V.definition_bugtraq,
    "definition_cpe" = V.definition_cpe,
    "definition_cve" = V.definition_cve,
    "definition_cvss2_base_score" = V.definition_cvss2_base_score,
    "definition_cvss2_base_vector" = V.definition_cvss2_base_vector,
    "definition_cvss2_temporal_score" = V.definition_cvss2_temporal_score,
    "definition_cvss2_temporal_vector" = V.definition_cvss2_temporal_vector,
    "definition_cvss3_base_score" = V.definition_cvss3_base_score,
    "definition_cvss3_base_vector" = V.definition_cvss3_base_vector,
    "definition_cvss3_temporal_score" = V.definition_cvss3_temporal_score,
    "definition_cvss3_temporal_vector" = V.definition_cvss3_temporal_vector,
    "definition_cvss4_base_score" = V.definition_cvss4_base_score,
    "definition_cvss4_base_vector" = V.definition_cvss4_base_vector,
    "definition_cwe" = V.definition_cwe,
    "definition_description" = V.definition_description,
    "definition_epss_score" = V.definition_epss_score,
    "definition_exploitability_ease" = V.definition_exploitability_ease,
    "definition_exploited_by_malware" = V.definition_exploited_by_malware,
    "definition_exploited_by_nessus" = V.definition_exploited_by_nessus,
    "definition_family" = V.definition_family,
    "definition_iava" = V.definition_iava,
    "definition_iavb" = V.definition_iavb,
    "definition_iavm" = V.definition_iavm,
    "definition_iavt" = V.definition_iavt,
    "definition_id" = V.definition_id,
    "definition_in_the_news" = V.definition_in_the_news,
    "definition_malware" = V.definition_malware,
    "definition_name" = V.definition_name,
    "definition_patch_publication_date" = V.definition_patch_publication_date,
    "definition_publication_date" = V.definition_publication_date,
    "definition_modification_date" = V.definition_modification_date,
    "definition_plugin_version" = V.definition_plugin_version,
    "definition_references" = V.definition_references,
    "definition_see_also" = V.definition_see_also,
    "definition_severity" = V.definition_severity,
    "definition_solution" = V.definition_solution,
    "definition_stig_severity" = V.definition_stig_severity,
    "definition_synopsis" = V.definition_synopsis,
    "definition_type" = V.definition_type,
    "definition_unsupported_by_vendor" = V.definition_unsupported_by_vendor,
    "definition_vpr_drivers_age_of_vulns_high" = V.definition_vpr_drivers_age_of_vulns_high,
    "definition_vpr_drivers_age_of_vulns_low" = V.definition_vpr_drivers_age_of_vulns_low,
    "definition_vpr_drivers_cvss3_impact_score" = V.definition_vpr_drivers_cvss3_impact_score,
    "definition_vpr_drivers_exploit_code_maturity" = V.definition_vpr_drivers_exploit_code_maturity,
    "definition_vpr_drivers_product_coverage" = V.definition_vpr_drivers_product_coverage,
    "definition_vpr_drivers_threat_intensity" = V.definition_vpr_drivers_threat_intensity,
    "definition_vpr_drivers_threat_recency_high" = V.definition_vpr_drivers_threat_recency_high,
    "definition_vpr_drivers_threat_recency_low" = V.definition_vpr_drivers_threat_recency_low,
    "definition_vpr_drivers_threat_sources" = V.definition_vpr_drivers_threat_sources,
    "definition_vpr_score" = V.definition_vpr_score,
    "definition_vulnerability_published" = V.definition_vulnerability_published,
    "definition_workaround" = V.definition_workaround,
    "definition_workaround_published" = V.definition_workaround_published,
    "definition_workaround_type" = V.definition_workaround_type,
    "first_found" = V.first_found,
    "id" = V.id,
    "last_fixed" = V.last_fixed,
    "last_found" = V.last_found,
    "output" = V.output,
    "port" = V.port,
    "protocol" = V.protocol,
    "recast_reason" = V.recast_reason,
    "timestamp" = V.timestamp,
    "severity_modification_date" = V.severity_modification_date,
    "scan_id" = V.scan_id,
    "scan_target" = V.scan_target,
    "severity" = V.severity,
    "software_vulns" = V.software_vulns,
    "state" = V.state,
    "time_to_fix" = V.time_to_fix,
    "vuln_age" = V.vuln_age,
    "export_uuid" = V.export_uuid,
    "indexed_at" = V.indexed_at,
    "severity_default_id" = V.severity_default_id,
    "severity_id" = V.severity_id,
    "source_tool" = V.source_tool,
    "source_type" = V.source_type,
    "scan_started_at" = V.scan_started_at,
    "scan_completed_at" = V.scan_completed_at,
    "service" = V.service,
    "asset_agent_uuid" = V.asset_agent_uuid,
    "asset_device_type" = V.asset_device_type,
    "asset_aws_availability_zone" = V.asset_aws_availability_zone,
    "asset_aws_ec2_instance_ami_id" = V.asset_aws_ec2_instance_ami_id,
    "asset_aws_ec2_instance_group_name" = V.asset_aws_ec2_instance_group_name,
    "asset_aws_ec2_instance_id" = V.asset_aws_ec2_instance_id,
    "asset_aws_ec2_instance_state_name" = V.asset_aws_ec2_instance_state_name,
    "asset_aws_ec2_instance_type" = V.asset_aws_ec2_instance_type,
    "asset_aws_ec2_name" = V.asset_aws_ec2_name,
    "asset_aws_ec2_product_code" = V.asset_aws_ec2_product_code,
    "asset_aws_owner_id" = V.asset_aws_owner_id,
    "asset_aws_region" = V.asset_aws_region,
    "asset_aws_subnet_id" = V.asset_aws_subnet_id,
    "asset_aws_vpc_id" = V.asset_aws_vpc_id,
    "asset_azure_resource_id" = V.asset_azure_resource_id,
    "asset_azure_vm_id" = V.asset_azure_vm_id,
    "asset_bios_uuid" = V.asset_bios_uuid,
    "asset_fqdn" = V.asset_fqdn,
    "asset_ipv4" = V.asset_ipv4,
    "asset_ipv6" = V.asset_ipv6,
    "asset_mac_address" = V.asset_mac_address,
    "definition_check_type" = V.definition_check_type,
    "definition_exploit_available" = V.definition_exploit_available,
    "definition_exploit_frameworks" = V.definition_exploit_frameworks,
    "definition_vulnerability_publication_date" = V.definition_vulnerability_publication_date
WHEN NOT MATCHED THEN
  INSERT (
    "age_in_days",
    "asset_display_fqdn",
    "asset_display_ipv4_address",
    "asset_display_ipv6_address",
    "asset_display_mac_address",
    "asset_hostname",
    "asset_uuid",
    "asset_ipv4_addresses",
    "asset_name",
    "asset_netbios_name",
    "asset_network_id",
    "asset_network_name",
    "asset_operating_system",
    "asset_system_type",
    "asset_tags",
    "asset_tracked",
    "default_account",
    "definition_bugtraq",
    "definition_cpe",
    "definition_cve",
    "definition_cvss2_base_score",
    "definition_cvss2_base_vector",
    "definition_cvss2_temporal_score",
    "definition_cvss2_temporal_vector",
    "definition_cvss3_base_score",
    "definition_cvss3_base_vector",
    "definition_cvss3_temporal_score",
    "definition_cvss3_temporal_vector",
    "definition_cvss4_base_score",
    "definition_cvss4_base_vector",
    "definition_cwe",
    "definition_description",
    "definition_epss_score",
    "definition_exploitability_ease",
    "definition_exploited_by_malware",
    "definition_exploited_by_nessus",
    "definition_family",
    "definition_iava",
    "definition_iavb",
    "definition_iavm",
    "definition_iavt",
    "definition_id",
    "definition_in_the_news",
    "definition_malware",
    "definition_name",
    "definition_patch_publication_date",
    "definition_publication_date",
    "definition_modification_date",
    "definition_plugin_version",
    "definition_references",
    "definition_see_also",
    "definition_severity",
    "definition_solution",
    "definition_stig_severity",
    "definition_synopsis",
    "definition_type",
    "definition_unsupported_by_vendor",
    "definition_vpr_drivers_age_of_vulns_high",
    "definition_vpr_drivers_age_of_vulns_low",
    "definition_vpr_drivers_cvss3_impact_score",
    "definition_vpr_drivers_exploit_code_maturity",
    "definition_vpr_drivers_product_coverage",
    "definition_vpr_drivers_threat_intensity",
    "definition_vpr_drivers_threat_recency_high",
    "definition_vpr_drivers_threat_recency_low",
    "definition_vpr_drivers_threat_sources",
    "definition_vpr_score",
    "definition_vulnerability_published",
    "definition_workaround",
    "definition_workaround_published",
    "definition_workaround_type",
    "first_found",
    "id",
    "last_fixed",
    "last_found",
    "output",
    "port",
    "protocol",
    "recast_reason",
    "timestamp",
    "severity_modification_date",
    "scan_id",
    "scan_target",
    "severity",
    "software_vulns",
    "state",
    "time_to_fix",
    "vuln_age",
    "export_uuid",
    "indexed_at",
    "severity_default_id",
    "severity_id",
    "source_tool",
    "source_type",
    "scan_started_at",
    "scan_completed_at",
    "service",
    "asset_agent_uuid",
    "asset_device_type",
    "asset_aws_availability_zone",
    "asset_aws_ec2_instance_ami_id",
    "asset_aws_ec2_instance_group_name",
    "asset_aws_ec2_instance_id",
    "asset_aws_ec2_instance_state_name",
    "asset_aws_ec2_instance_type",
    "asset_aws_ec2_name",
    "asset_aws_ec2_product_code",
    "asset_aws_owner_id",
    "asset_aws_region",
    "asset_aws_subnet_id",
    "asset_aws_vpc_id",
    "asset_azure_resource_id",
    "asset_azure_vm_id",
    "asset_bios_uuid",
    "asset_fqdn",
    "asset_ipv4",
    "asset_ipv6",
    "asset_mac_address",
    "definition_check_type",
    "definition_exploit_available",
    "definition_exploit_frameworks",
    "definition_vulnerability_publication_date"
  )
  VALUES (
    V.age_in_days,
    V.asset_display_fqdn,
    V.asset_display_ipv4_address,
    V.asset_display_ipv6_address,
    V.asset_display_mac_address,
    V.asset_hostname,
    V.asset_uuid,
    V.asset_ipv4_addresses,
    V.asset_name,
    V.asset_netbios_name,
    V.asset_network_id,
    V.asset_network_name,
    V.asset_operating_system,
    V.asset_system_type,
    V.asset_tags,
    V.asset_tracked,
    V.default_account,
    V.definition_bugtraq,
    V.definition_cpe,
    V.definition_cve,
    V.definition_cvss2_base_score,
    V.definition_cvss2_base_vector,
    V.definition_cvss2_temporal_score,
    V.definition_cvss2_temporal_vector,
    V.definition_cvss3_base_score,
    V.definition_cvss3_base_vector,
    V.definition_cvss3_temporal_score,
    V.definition_cvss3_temporal_vector,
    V.definition_cvss4_base_score,
    V.definition_cvss4_base_vector,
    V.definition_cwe,
    V.definition_description,
    V.definition_epss_score,
    V.definition_exploitability_ease,
    V.definition_exploited_by_malware,
    V.definition_exploited_by_nessus,
    V.definition_family,
    V.definition_iava,
    V.definition_iavb,
    V.definition_iavm,
    V.definition_iavt,
    V.definition_id,
    V.definition_in_the_news,
    V.definition_malware,
    V.definition_name,
    V.definition_patch_publication_date,
    V.definition_publication_date,
    V.definition_modification_date,
    V.definition_plugin_version,
    V.definition_references,
    V.definition_see_also,
    V.definition_severity,
    V.definition_solution,
    V.definition_stig_severity,
    V.definition_synopsis,
    V.definition_type,
    V.definition_unsupported_by_vendor,
    V.definition_vpr_drivers_age_of_vulns_high,
    V.definition_vpr_drivers_age_of_vulns_low,
    V.definition_vpr_drivers_cvss3_impact_score,
    V.definition_vpr_drivers_exploit_code_maturity,
    V.definition_vpr_drivers_product_coverage,
    V.definition_vpr_drivers_threat_intensity,
    V.definition_vpr_drivers_threat_recency_high,
    V.definition_vpr_drivers_threat_recency_low,
    V.definition_vpr_drivers_threat_sources,
    V.definition_vpr_score,
    V.definition_vulnerability_published,
    V.definition_workaround,
    V.definition_workaround_published,
    V.definition_workaround_type,
    V.first_found,
    V.id,
    V.last_fixed,
    V.last_found,
    V.output,
    V.port,
    V.protocol,
    V.recast_reason,
    V.timestamp,
    V.severity_modification_date,
    V.scan_id,
    V.scan_target,
    V.severity,
    V.software_vulns,
    V.state,
    V.time_to_fix,
    V.vuln_age,
    V.export_uuid,
    V.indexed_at,
    V.severity_default_id,
    V.severity_id,
    V.source_tool,
    V.source_type,
    V.scan_started_at,
    V.scan_completed_at,
    V.service,
    V.asset_agent_uuid,
    V.asset_device_type,
    V.asset_aws_availability_zone,
    V.asset_aws_ec2_instance_ami_id,
    V.asset_aws_ec2_instance_group_name,
    V.asset_aws_ec2_instance_id,
    V.asset_aws_ec2_instance_state_name,
    V.asset_aws_ec2_instance_type,
    V.asset_aws_ec2_name,
    V.asset_aws_ec2_product_code,
    V.asset_aws_owner_id,
    V.asset_aws_region,
    V.asset_aws_subnet_id,
    V.asset_aws_vpc_id,
    V.asset_azure_resource_id,
    V.asset_azure_vm_id,
    V.asset_bios_uuid,
    V.asset_fqdn,
    V.asset_ipv4,
    V.asset_ipv6,
    V.asset_mac_address,
    V.definition_check_type,
    V.definition_exploit_available,
    V.definition_exploit_frameworks,
    V.definition_vulnerability_publication_date
  );
"""
    
    try:
        cursor = conn.cursor()
        
        # Execute the MERGE operation
        logger.info("Starting MERGE operation from variant table to structured table (vuln)...")
        cursor.execute(merge_sql)
        
        # Get the number of rows affected
        rows_affected = cursor.rowcount
        logger.info(f"MERGE operation completed successfully. Rows affected: {rows_affected}")
        
        cursor.close()
        
        return {
            'status': 'success',
            'message': 'MERGE operation completed successfully',
            'rows_affected': rows_affected
        }
        
    except SnowflakeError as e:
        logger.error(f"Snowflake error during MERGE operation: {e}")
        raise
    except Exception as e:
        logger.error(f"Error during MERGE operation: {e}")
        raise

def main():
    """Main function to execute the MERGE operation for vulnerabilities"""
    try:
        # Connect to Snowflake
        conn = get_snowflake_connection()
        
        # Execute MERGE operation
        result = execute_merge_operation(conn)
        
        # Close connection
        conn.close()
        
        logger.info("MERGE operation completed successfully")
        return result
    except Exception as e:
        logger.error(f"MERGE operation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 