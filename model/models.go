package model

import (
	"crypto/sha256"
	"fmt"
)

// Asset represents a Tenable asset
type Asset struct {
	ID                        string         `json:"id"`
	HasAgent                  bool           `json:"has_agent"`
	HasPluginResults          bool           `json:"has_plugin_results"`
	CreatedAt                 string         `json:"created_at"`
	UpdatedAt                 string         `json:"updated_at"`
	TerminatedAt              *string        `json:"terminated_at"`
	TerminatedBy              *string        `json:"terminated_by"`
	FirstSeen                 string         `json:"first_seen"`
	LastSeen                  string         `json:"last_seen"`
	FirstScanTime             *string        `json:"first_scan_time"`
	LastScanTime              *string        `json:"last_scan_time"`
	LastAuthenticatedScanDate *string        `json:"last_authenticated_scan_date"`
	LastLicensedScanDate      *string        `json:"last_licensed_scan_date"`
	AzureVMID                 *string        `json:"azure_vm_id"`
	AzureResourceID           *string        `json:"azure_resource_id"`
	GCPPROJECTID              *string        `json:"gcp_project_id"`
	GCPZONE                   *string        `json:"gcp_zone"`
	GCPINSTANCEID             *string        `json:"gcp_instance_id"`
	AWSEC2InstanceAmiID       *string        `json:"aws_ec2_instance_ami_id"`
	AWSEC2InstanceID          *string        `json:"aws_ec2_instance_id"`
	AWSOWNERID                *string        `json:"aws_owner_id"`
	AWSAVAILABILITYZONE       *string        `json:"aws_availability_zone"`
	AWSREGION                 *string        `json:"aws_region"`
	AWSVPCID                  *string        `json:"aws_vpc_id"`
	AWSEC2InstanceGroupName   *string        `json:"aws_ec2_instance_group_name"`
	AWSEC2InstanceStateName   *string        `json:"aws_ec2_instance_state_name"`
	AWSEC2InstanceType        *string        `json:"aws_ec2_instance_type"`
	AWSSUBNETID               *string        `json:"aws_subnet_id"`
	AWSEC2ProductCode         *string        `json:"aws_ec2_product_code"`
	AWSEC2Name                *string        `json:"aws_ec2_name"`
	BiosUUID                  *string        `json:"bios_uuid"`
	NetworkID                 *string        `json:"network_id"`
	NetworkName               *string        `json:"network_name"`
	Fqdns                     []string       `json:"fqdns"`
	IPv4s                     []string       `json:"ipv4s"`
	IPv6s                     []string       `json:"ipv6s"`
	MacAddresses              []string       `json:"mac_addresses"`
	Hostnames                 []string       `json:"hostnames"`
	NetbiosNames              []string       `json:"netbios_names"`
	OperatingSystems          []string       `json:"operating_systems"`
	SystemTypes               []string       `json:"system_types"`
	Tags                      []AssetTag     `json:"tags"`
	Sources                   []AssetSource  `json:"sources"`
	ACRDrivers                *[]interface{} `json:"acr_drivers"`
	ACRScore                  *int           `json:"acr_score"`
	ExposureScore             *int           `json:"exposure_score"`

	// Metadata fields added during export
	SourceTool string `json:"source_tool"`
	SourceType string `json:"source_type"`
	ExportUUID string `json:"export_uuid"`
	Timestamp  string `json:"timestamp"`
}

// AssetTag represents a Tenable asset tag
type AssetTag struct {
	UUID    string `json:"uuid"`
	Key     string `json:"key"`
	Value   string `json:"value"`
	AddedBy string `json:"added_by"`
	AddedAt string `json:"added_at"`
}

// AssetSource represents a Tenable asset source
type AssetSource struct {
	Name      string `json:"name"`
	FirstSeen string `json:"first_seen"`
	LastSeen  string `json:"last_seen"`
}

// Vulnerability represents a Tenable vulnerability
type Vulnerability struct {
	// Unique vulnerability identifier (generated from composite key)
	// Note: Output as "vuln_id" in JSON, maps to "id" column in Snowflake
	VulnID string `json:"vuln_id"`

	Asset                    VulnAsset  `json:"asset"`
	Plugin                   VulnPlugin `json:"plugin"`
	Scan                     VulnScan   `json:"scan"`
	Output                   string     `json:"output"`
	Port                     VulnPort   `json:"port"`
	Severity                 string     `json:"severity"`
	SeverityID               int        `json:"severity_id"`
	SeverityDefaultID        int        `json:"severity_default_id"`
	SeverityModificationDate *string    `json:"severity_modification_date"`
	FirstFound               string     `json:"first_found"`
	LastFound                string     `json:"last_found"`
	State                    string     `json:"state"`
	IndexedAt                string     `json:"indexed_at"`

	// Metadata fields added during export
	SourceTool string `json:"source_tool"`
	SourceType string `json:"source_type"`
	ExportUUID string `json:"export_uuid"`
	Timestamp  string `json:"timestamp"`
}

// VulnAsset represents asset information in vulnerability
type VulnAsset struct {
	DeviceType              string   `json:"device_type"`
	Fqdn                    string   `json:"fqdn"`
	Hostname                string   `json:"hostname"`
	UUID                    string   `json:"uuid"`
	IPv4                    string   `json:"ipv4"`
	IPv6                    string   `json:"ipv6"`
	MacAddress              string   `json:"mac_address"`
	NetbiosName             string   `json:"netbios_name"`
	OperatingSystem         []string `json:"operating_system"`
	SystemType              []string `json:"system_type"`
	AgentUUID               string   `json:"agent_uuid"`
	BiosUUID                string   `json:"bios_uuid"`
	AWSEC2InstanceAmiID     string   `json:"aws_ec2_instance_ami_id"`
	AWSEC2InstanceID        string   `json:"aws_ec2_instance_id"`
	AWSOWNERID              string   `json:"aws_owner_id"`
	AWSAVAILABILITYZONE     string   `json:"aws_availability_zone"`
	AWSREGION               string   `json:"aws_region"`
	AWSVPCID                string   `json:"aws_vpc_id"`
	AWSEC2InstanceGroupName string   `json:"aws_ec2_instance_group_name"`
	AWSEC2InstanceStateName string   `json:"aws_ec2_instance_state_name"`
	AWSEC2InstanceType      string   `json:"aws_ec2_instance_type"`
	AWSSUBNETID             string   `json:"aws_subnet_id"`
	AWSEC2ProductCode       string   `json:"aws_ec2_product_code"`
	AWSEC2Name              string   `json:"aws_ec2_name"`
	AzureVMID               string   `json:"azure_vm_id"`
	AzureResourceID         string   `json:"azure_resource_id"`
	GCPPROJECTID            string   `json:"gcp_project_id"`
	GCPZONE                 string   `json:"gcp_zone"`
	GCPINSTANCEID           string   `json:"gcp_instance_id"`
	Tracked                 bool     `json:"tracked"`
}

// VulnPlugin represents plugin information in vulnerability
type VulnPlugin struct {
	ID                   int      `json:"id"`
	Name                 string   `json:"name"`
	Family               string   `json:"family"`
	Type                 string   `json:"type"`
	PublicationDate      string   `json:"publication_date"`
	ModificationDate     string   `json:"modification_date"`
	HasPatch             bool     `json:"has_patch"`
	Version              string   `json:"version"`
	CPE                  []string `json:"cpe"`
	CVSS                 *CVSS    `json:"cvss,omitempty"`
	CVSS3                *CVSS3   `json:"cvss3,omitempty"`
	CVE                  []string `json:"cve"`
	BID                  []int    `json:"bid"`
	XRef                 []string `json:"xref"`
	SeeAlso              []string `json:"see_also"`
	CheckType            string   `json:"check_type"`
	ExploitAvailable     bool     `json:"exploit_available"`
	ExploitabilityEase   string   `json:"exploitability_ease"`
	ExploitFrameworks    []string `json:"exploit_frameworks"`
	InTheNews            bool     `json:"in_the_news"`
	Malware              bool     `json:"malware"`
	PatchPublicationDate *string  `json:"patch_publication_date"`
	UnsupportedByVendor  bool     `json:"unsupported_by_vendor"`
	VulnPublicationDate  string   `json:"vuln_publication_date"`
}

// CVSS represents CVSS v2 information
type CVSS struct {
	BaseScore     float64     `json:"base_score"`
	TemporalScore float64     `json:"temporal_score"`
	Vector        CVSS2Vector `json:"vector"`
}

// CVSS2Vector represents CVSS v2 vector
type CVSS2Vector struct {
	AccessVector          string `json:"access_vector"`
	AccessComplexity      string `json:"access_complexity"`
	Authentication        string `json:"authentication"`
	ConfidentialityImpact string `json:"confidentiality_impact"`
	IntegrityImpact       string `json:"integrity_impact"`
	AvailabilityImpact    string `json:"availability_impact"`
}

// CVSS3 represents CVSS v3 information
type CVSS3 struct {
	BaseScore     float64     `json:"base_score"`
	TemporalScore float64     `json:"temporal_score"`
	Vector        CVSS3Vector `json:"vector"`
}

// CVSS3Vector represents CVSS v3 vector
type CVSS3Vector struct {
	AttackVector          string `json:"attack_vector"`
	AttackComplexity      string `json:"attack_complexity"`
	PrivilegesRequired    string `json:"privileges_required"`
	UserInteraction       string `json:"user_interaction"`
	Scope                 string `json:"scope"`
	ConfidentialityImpact string `json:"confidentiality_impact"`
	IntegrityImpact       string `json:"integrity_impact"`
	AvailabilityImpact    string `json:"availability_impact"`
}

// VulnScan represents scan information in vulnerability
type VulnScan struct {
	UUID         string `json:"uuid"`
	CompletedAt  string `json:"completed_at"`
	StartedAt    string `json:"started_at"`
	ScheduleUUID string `json:"schedule_uuid"`
}

// VulnPort represents port information in vulnerability
type VulnPort struct {
	Port     int    `json:"port"`
	Protocol string `json:"protocol"`
	Service  string `json:"service"`
}

// ExportRequest represents a request to start an export
type ExportRequest struct {
	ChunkSize int                    `json:"chunk_size"`
	Filters   map[string]interface{} `json:"filters"`
}

// ExportResponse represents the response from starting an export
type ExportResponse struct {
	ExportUUID string `json:"export_uuid"`
}

// ExportStatus represents the status of an export
type ExportStatus struct {
	Status          string `json:"status"`
	ChunksAvailable []int  `json:"chunks_available"`
	ChunksCancelled []int  `json:"chunks_cancelled,omitempty"`
	ChunksCompleted []int  `json:"chunks_completed,omitempty"`
	ChunksFailed    []int  `json:"chunks_failed,omitempty"`
}

// GenerateVulnID creates a unique vulnerability ID from composite key
// This is necessary because Tenable's Vulnerability Export API does not provide
// a unique vulnerability ID. We generate it using a SHA256 hash of:
// - asset.uuid (unique asset identifier)
// - plugin.id (vulnerability/plugin type)
// - port.port (port number)
// - port.protocol (protocol type)
// This creates a deterministic, unique identifier for each vulnerability instance.
func (v *Vulnerability) GenerateVulnID() string {
	// Create composite key from critical fields
	compositeKey := fmt.Sprintf("%s:%d:%d:%s",
		v.Asset.UUID,
		v.Plugin.ID,
		v.Port.Port,
		v.Port.Protocol,
	)

	// Generate SHA256 hash
	hash := sha256.Sum256([]byte(compositeKey))

	// Return first 16 characters of hex string (sufficient for uniqueness)
	return fmt.Sprintf("vuln_%x", hash)[:21]
}
