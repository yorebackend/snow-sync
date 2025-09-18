#!/usr/bin/env python3
"""
Snowflake MERGE Execution Script

This script executes the MERGE operation to load data from the variant table
(TENABLE_ASSET_DATA) to the structured table (TENABLE_ASSET_DATA_CLEANED).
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
    """Execute the MERGE operation from variant table to structured table"""
    
    # Get database and schema from environment
    database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
    schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

    # The MERGE SQL statement
    merge_sql = f"""
MERGE INTO {database}.{schema}.TENABLE_ASSET_DATA_CLEANED AS T
USING (
  SELECT * FROM (
    SELECT 
      DATA:"id"::STRING as id,
      DATA:"agent_name"::STRING as agent_name,
      DATA:"aws_availability_zone"::STRING as aws_availability_zone,
      DATA:"aws_ec2_instance_ami_id"::STRING as aws_ec2_instance_ami_id,
      DATA:"aws_ec2_instance_group_name"::STRING as aws_ec2_instance_group_name,
      DATA:"aws_ec2_instance_id"::STRING as aws_ec2_instance_id,
      DATA:"aws_ec2_instance_state_name"::STRING as aws_ec2_instance_state_name,
      DATA:"aws_ec2_instance_type"::STRING as aws_ec2_instance_type,
      DATA:"aws_ec2_name"::STRING as aws_ec2_name,
      DATA:"aws_ec2_product_code"::STRING as aws_ec2_product_code,
      DATA:"aws_owner_id"::STRING as aws_owner_id,
      DATA:"aws_region"::STRING as aws_region,
      DATA:"aws_subnet_id"::STRING as aws_subnet_id,
      DATA:"aws_vpc_id"::STRING as aws_vpc_id,
      DATA:"azure_location"::STRING as azure_location,
      DATA:"azure_resource_group"::STRING as azure_resource_group,
      DATA:"azure_resource_id"::STRING as azure_resource_id,
      DATA:"azure_subscription_id"::STRING as azure_subscription_id,
      DATA:"azure_type"::STRING as azure_type,
      DATA:"azure_vm_id"::STRING as azure_vm_id,
      DATA:"bios_uuid"::STRING as bios_uuid,
      DATA:"cloud.common.provider"::STRING as "cloud.common.provider",
      DATA:"cloud.common.resource_category"::STRING as "cloud.common.resource_category",
      DATA:"cloud.common.resource_tags"::STRING as "cloud.common.resource_tags",
      DATA:"cloud.common.resource_type"::STRING as "cloud.common.resource_type",
      DATA:"cloud.runtime.region"::STRING as "cloud.runtime.region",
      DATA:"cloud_source"::STRING as cloud_source,
      DATA:"created"::STRING as created,
      DATA:"custom_attributes"::STRING as custom_attributes,
      DATA:"disabled_at"::STRING as disabled_at,
      DATA:"discovery_information"::STRING as discovery_information,
      DATA:"display_fqdn"::STRING as display_fqdn,
      DATA:"display_ipv4_address"::STRING as display_ipv4_address,
      DATA:"display_ipv6_address"::STRING as display_ipv6_address,
      DATA:"display_mac_address"::STRING as display_mac_address,
      DATA:"display_operating_system"::STRING as display_operating_system,
      DATA:"first_seen"::STRING as first_seen,
      DATA:"first_scan_time"::STRING as first_scan_time,
      ARRAY_TO_STRING(DATA:"fqdns"::ARRAY, ',') as fqdns,
      DATA:"gcp_instance_id"::STRING as gcp_instance_id,
      DATA:"gcp_project_id"::STRING as gcp_project_id,
      DATA:"gcp_zone"::STRING as gcp_zone,
      DATA:"has_agent"::BOOLEAN as has_agent,
      DATA:"has_plugin_results"::BOOLEAN as has_plugin_results,
      DATA:"homepage_screenshot_url"::STRING as homepage_screenshot_url,
      ARRAY_TO_STRING(DATA:"hostnames"::ARRAY, ',') as hostnames,
      DATA:"hosting_provider"::STRING as hosting_provider,
      ARRAY_TO_STRING(DATA:"installed_software"::ARRAY, ',') as installed_software,
      ARRAY_TO_STRING(DATA:"ipv4s"::ARRAY, ',') as ipv4s,
      ARRAY_TO_STRING(DATA:"ipv6s"::ARRAY, ',') as ipv6s,
      DATA:"is_licensed"::BOOLEAN as is_licensed,
      DATA:"is_public"::BOOLEAN as is_public,
      DATA:"last_authenticated_scan_date"::STRING as last_authenticated_scan_date,
      DATA:"last_licensed_scan_date"::STRING as last_licensed_scan_date,
      DATA:"last_seen"::STRING as last_seen,
      DATA:"last_scan_id"::STRING as last_scan_id,
      DATA:"last_scan_schedule_id"::STRING as last_scan_schedule_id,
      DATA:"last_scan_target"::STRING as last_scan_target,
      DATA:"last_scan_time"::STRING as last_scan_time,
      ARRAY_TO_STRING(DATA:"mac_addresses"::ARRAY, ',') as mac_addresses,
      ARRAY_TO_STRING(DATA:"mitigations"::ARRAY, ',') as mitigations,
      DATA:"name"::STRING as name,
      ARRAY_TO_STRING(DATA:"netbios_names"::ARRAY, ',') as netbios_names,
      DATA:"network_id"::STRING as network_id,
      DATA:"network_name"::STRING as network_name,
      ARRAY_TO_STRING(DATA:"observation_sources"::ARRAY, ',') as observation_sources,
      ARRAY_TO_STRING(DATA:"operating_systems"::ARRAY, ',') as operating_systems,
      DATA:"sc_host_uuid"::STRING as sc_host_uuid,
      DATA:"service_now_sys_id"::STRING as service_now_sys_id,
      ARRAY_TO_STRING(DATA:"sources"::ARRAY, ',') as sources,
      DATA:"ssh_fingerprint"::STRING as ssh_fingerprint,
      DATA:"ssl_tls_enabled"::BOOLEAN as ssl_tls_enabled,
      ARRAY_TO_STRING(DATA:"system_types"::ARRAY, ',') as system_types,
      ARRAY_TO_STRING(DATA:"tags"::ARRAY, ',') as tags,
      DATA:"tenable_agent_days_since_active"::NUMBER as tenable_agent_days_since_active,
      DATA:"tenable_id"::STRING as tenable_id,
      DATA:"terminated_at"::STRING as terminated_at,
      DATA:"terminated_by"::STRING as terminated_by,
      DATA:"tpm_id"::STRING as tpm_id,
      ARRAY_TO_STRING(DATA:"types"::ARRAY, ',') as types,
      DATA:"updated_at"::STRING as updated_at,
      ROW_NUMBER() OVER (PARTITION BY DATA:"id"::STRING ORDER BY DATA:"updated_at"::STRING DESC) AS rn
    FROM {database}.{schema}.TENABLE_ASSET_DATA
  )
  WHERE rn = 1
) AS V
  ON T."id" = V.id
WHEN MATCHED THEN
  UPDATE SET
    "agent_name"                       = V.agent_name,
    "aws_availability_zone"            = V.aws_availability_zone,
    "aws_ec2_instance_ami_id"          = V.aws_ec2_instance_ami_id,
    "aws_ec2_instance_group_name"      = V.aws_ec2_instance_group_name,
    "aws_ec2_instance_id"              = V.aws_ec2_instance_id,
    "aws_ec2_instance_state_name"      = V.aws_ec2_instance_state_name,
    "aws_ec2_instance_type"            = V.aws_ec2_instance_type,
    "aws_ec2_name"                     = V.aws_ec2_name,
    "aws_ec2_product_code"             = V.aws_ec2_product_code,
    "aws_owner_id"                     = V.aws_owner_id,
    "aws_region"                       = V.aws_region,
    "aws_subnet_id"                    = V.aws_subnet_id,
    "aws_vpc_id"                       = V.aws_vpc_id,
    "azure_location"                   = V.azure_location,
    "azure_resource_group"             = V.azure_resource_group,
    "azure_resource_id"                = V.azure_resource_id,
    "azure_subscription_id"            = V.azure_subscription_id,
    "azure_type"                       = V.azure_type,
    "azure_vm_id"                      = V.azure_vm_id,
    "bios_uuid"                        = V.bios_uuid,
    "cloud.common.provider"            = V."cloud.common.provider",
    "cloud.common.resource_category"   = V."cloud.common.resource_category",
    "cloud.common.resource_tags"       = V."cloud.common.resource_tags",
    "cloud.common.resource_type"       = V."cloud.common.resource_type",
    "cloud.runtime.region"             = V."cloud.runtime.region",
    "cloud_source"                     = V.cloud_source,
    "created"                          = V.created,
    "custom_attributes"                = V.custom_attributes,
    "disabled_at"                      = V.disabled_at,
    "discovery_information"            = V.discovery_information,
    "display_fqdn"                     = V.display_fqdn,
    "display_ipv4_address"             = V.display_ipv4_address,
    "display_ipv6_address"             = V.display_ipv6_address,
    "display_mac_address"              = V.display_mac_address,
    "display_operating_system"         = V.display_operating_system,
    "first_seen"                       = V.first_seen,
    "first_scan_time"                  = V.first_scan_time,
    "fqdns"                            = V.fqdns,
    "gcp_instance_id"                  = V.gcp_instance_id,
    "gcp_project_id"                   = V.gcp_project_id,
    "gcp_zone"                         = V.gcp_zone,
    "has_agent"                        = V.has_agent,
    "has_plugin_results"               = V.has_plugin_results,
    "homepage_screenshot_url"          = V.homepage_screenshot_url,
    "hostnames"                        = V.hostnames,
    "hosting_provider"                 = V.hosting_provider,
    "installed_software"               = V.installed_software,
    "ipv4s"                            = V.ipv4s,
    "ipv6s"                            = V.ipv6s,
    "is_licensed"                      = V.is_licensed,
    "is_public"                        = V.is_public,
    "last_authenticated_scan_date"     = V.last_authenticated_scan_date,
    "last_licensed_scan_date"          = V.last_licensed_scan_date,
    "last_seen"                        = V.last_seen,
    "last_scan_id"                     = V.last_scan_id,
    "last_scan_schedule_id"            = V.last_scan_schedule_id,
    "last_scan_target"                 = V.last_scan_target,
    "last_scan_time"                   = V.last_scan_time,
    "mac_addresses"                    = V.mac_addresses,
    "mitigations"                      = V.mitigations,
    "name"                             = V.name,
    "netbios_names"                    = V.netbios_names,
    "network_id"                       = V.network_id,
    "network_name"                     = V.network_name,
    "observation_sources"              = V.observation_sources,
    "operating_systems"                = V.operating_systems,
    "sc_host_uuid"                     = V.sc_host_uuid,
    "service_now_sys_id"               = V.service_now_sys_id,
    "sources"                          = V.sources,
    "ssh_fingerprint"                  = V.ssh_fingerprint,
    "ssl_tls_enabled"                  = V.ssl_tls_enabled,
    "system_types"                     = V.system_types,
    "tags"                             = V.tags,
    "tenable_agent_days_since_active"  = V.tenable_agent_days_since_active,
    "tenable_id"                       = V.tenable_id,
    "terminated_at"                    = V.terminated_at,
    "terminated_by"                    = V.terminated_by,
    "tpm_id"                           = V.tpm_id,
    "types"                            = V.types,
    "updated_at"                       = V.updated_at
WHEN NOT MATCHED THEN
  INSERT (
    "id",
    "agent_name",
    "aws_availability_zone",
    "aws_ec2_instance_ami_id",
    "aws_ec2_instance_group_name",
    "aws_ec2_instance_id",
    "aws_ec2_instance_state_name",
    "aws_ec2_instance_type",
    "aws_ec2_name",
    "aws_ec2_product_code",
    "aws_owner_id",
    "aws_region",
    "aws_subnet_id",
    "aws_vpc_id",
    "azure_location",
    "azure_resource_group",
    "azure_resource_id",
    "azure_subscription_id",
    "azure_type",
    "azure_vm_id",
    "bios_uuid",
    "cloud.common.provider",
    "cloud.common.resource_category",
    "cloud.common.resource_tags",
    "cloud.common.resource_type",
    "cloud.runtime.region",
    "cloud_source",
    "created",
    "custom_attributes",
    "disabled_at",
    "discovery_information",
    "display_fqdn",
    "display_ipv4_address",
    "display_ipv6_address",
    "display_mac_address",
    "display_operating_system",
    "first_seen",
    "first_scan_time",
    "fqdns",
    "gcp_instance_id",
    "gcp_project_id",
    "gcp_zone",
    "has_agent",
    "has_plugin_results",
    "homepage_screenshot_url",
    "hostnames",
    "hosting_provider",
    "installed_software",
    "ipv4s",
    "ipv6s",
    "is_licensed",
    "is_public",
    "last_authenticated_scan_date",
    "last_licensed_scan_date",
    "last_seen",
    "last_scan_id",
    "last_scan_schedule_id",
    "last_scan_target",
    "last_scan_time",
    "mac_addresses",
    "mitigations",
    "name",
    "netbios_names",
    "network_id",
    "network_name",
    "observation_sources",
    "operating_systems",
    "sc_host_uuid",
    "service_now_sys_id",
    "sources",
    "ssh_fingerprint",
    "ssl_tls_enabled",
    "system_types",
    "tags",
    "tenable_agent_days_since_active",
    "tenable_id",
    "terminated_at",
    "terminated_by",
    "tpm_id",
    "types",
    "updated_at"
  )
  VALUES (
    V.id,
    V.agent_name,
    V.aws_availability_zone,
    V.aws_ec2_instance_ami_id,
    V.aws_ec2_instance_group_name,
    V.aws_ec2_instance_id,
    V.aws_ec2_instance_state_name,
    V.aws_ec2_instance_type,
    V.aws_ec2_name,
    V.aws_ec2_product_code,
    V.aws_owner_id,
    V.aws_region,
    V.aws_subnet_id,
    V.aws_vpc_id,
    V.azure_location,
    V.azure_resource_group,
    V.azure_resource_id,
    V.azure_subscription_id,
    V.azure_type,
    V.azure_vm_id,
    V.bios_uuid,
    V."cloud.common.provider",
    V."cloud.common.resource_category",
    V."cloud.common.resource_tags",
    V."cloud.common.resource_type",
    V."cloud.runtime.region",
    V.cloud_source,
    V.created,
    V.custom_attributes,
    V.disabled_at,
    V.discovery_information,
    V.display_fqdn,
    V.display_ipv4_address,
    V.display_ipv6_address,
    V.display_mac_address,
    V.display_operating_system,
    V.first_seen,
    V.first_scan_time,
    V.fqdns,
    V.gcp_instance_id,
    V.gcp_project_id,
    V.gcp_zone,
    V.has_agent,
    V.has_plugin_results,
    V.homepage_screenshot_url,
    V.hostnames,
    V.hosting_provider,
    V.installed_software,
    V.ipv4s,
    V.ipv6s,
    V.is_licensed,
    V.is_public,
    V.last_authenticated_scan_date,
    V.last_licensed_scan_date,
    V.last_seen,
    V.last_scan_id,
    V.last_scan_schedule_id,
    V.last_scan_target,
    V.last_scan_time,
    V.mac_addresses,
    V.mitigations,
    V.name,
    V.netbios_names,
    V.network_id,
    V.network_name,
    V.observation_sources,
    V.operating_systems,
    V.sc_host_uuid,
    V.service_now_sys_id,
    V.sources,
    V.ssh_fingerprint,
    V.ssl_tls_enabled,
    V.system_types,
    V.tags,
    V.tenable_agent_days_since_active,
    V.tenable_id,
    V.terminated_at,
    V.terminated_by,
    V.tpm_id,
    V.types,
    V.updated_at
  );
"""
    
    try:
        cursor = conn.cursor()
        
        # Execute the MERGE operation
        logger.info("Starting MERGE operation from variant table to structured table...")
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

def check_data_counts(conn: snowflake.connector.SnowflakeConnection) -> Dict[str, int]:
    """Check record counts in both tables"""
    
    try:
        cursor = conn.cursor()
        
        # Get database and schema from environment
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

        # Check variant table count
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_ASSET_DATA")
        variant_count = cursor.fetchone()[0]
        
        # Check structured table count
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_ASSET_DATA_CLEANED")
        structured_count = cursor.fetchone()[0]
        
        cursor.close()
        
        return {
            'variant_table_count': variant_count,
            'structured_table_count': structured_count
        }
        
    except Exception as e:
        logger.error(f"Error checking data counts: {e}")
        raise

def main():
    """Main function to execute the MERGE operation"""
    
    try:
        # Connect to Snowflake
        conn = get_snowflake_connection()
        
        # Check initial counts
        initial_counts = check_data_counts(conn)
        logger.info(f"Initial counts - Variant: {initial_counts['variant_table_count']}, Structured: {initial_counts['structured_table_count']}")
        
        # Execute MERGE operation
        result = execute_merge_operation(conn)
        
        # Check final counts
        final_counts = check_data_counts(conn)
        logger.info(f"Final counts - Variant: {final_counts['variant_table_count']}, Structured: {final_counts['structured_table_count']}")
        
        # Calculate changes
        structured_change = final_counts['structured_table_count'] - initial_counts['structured_table_count']
        logger.info(f"Records added/updated in structured table: {structured_change}")
        
        # Log results
        logger.info(f"MERGE operation result: {result}")
        
        # Close connection
        conn.close()
        
        return {
            **result,
            'initial_counts': initial_counts,
            'final_counts': final_counts,
            'structured_change': structured_change
        }
        
    except Exception as e:
        logger.error(f"MERGE operation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 