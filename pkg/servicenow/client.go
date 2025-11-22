package servicenow

import (
	"crypto/md5"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"time"

	"snow-sync/pkg/config"
)

// =============================================================================
// ServiceNow REST API Client
// =============================================================================
// This package provides a client for interacting with ServiceNow REST API.
// It handles authentication, pagination, retries, and error handling.
//
// Features:
// - Automatic pagination for large datasets
// - Configurable retry logic with exponential backoff
// - Rate limiting to respect API quotas
// - MD5 hash calculation for change detection
// - Comprehensive error handling and logging
// =============================================================================

// Client represents a ServiceNow API client with authentication and retry logic
type Client struct {
	config     *config.ServiceNowConfig // Configuration from .env file
	httpClient *http.Client             // HTTP client with timeout
	baseURL    string                   // Base URL (e.g., https://avalara.service-now.com)
}

// Record represents a generic ServiceNow record as key-value pairs
// This allows flexibility to handle any ServiceNow table without predefined schema
type Record map[string]interface{}

// APIResponse represents the standard ServiceNow REST API response format
// ServiceNow wraps all results in a "result" array
type APIResponse struct {
	Result []Record `json:"result"` // Array of records returned by API
}

// ExtractedData contains the complete result of a table extraction
// Includes both data and metadata for tracking and auditing
type ExtractedData struct {
	Records     []Record  // All extracted records
	TableName   string    // Source table name (e.g., cmdb_ci_computer)
	TotalCount  int       // Total number of records extracted
	ExtractedAt time.Time // Timestamp of extraction
	RunID       string    // Unique ID for this extraction run
}

// =============================================================================
// Client Initialization
// =============================================================================

// NewClient creates a new ServiceNow API client with configuration
//
// Parameters:
//   - cfg: ServiceNow configuration from .env file
//
// Returns:
//   - *Client: Configured client ready for API calls
func NewClient(cfg *config.ServiceNowConfig) *Client {
	return &Client{
		config: cfg,
		httpClient: &http.Client{
			Timeout: cfg.Timeout, // Prevent hanging requests
		},
		baseURL: cfg.BaseURL,
	}
}

// =============================================================================
// Main Extraction Methods
// =============================================================================

// ExtractTable extracts all records from a ServiceNow table with pagination
//
// This method handles:
// - Automatic pagination through large datasets
// - Progress logging for long-running extractions
// - Rate limiting to avoid API throttling
// - Error recovery with retries
//
// Parameters:
//   - tableName: ServiceNow table name (e.g., "cmdb_ci_computer")
//
// Returns:
//   - *ExtractedData: Complete dataset with metadata
//   - error: Any errors encountered during extraction
//
// Example:
//   data, err := client.ExtractTable("cmdb_ci_computer")
//   if err != nil {
//       log.Fatal(err)
//   }
//   fmt.Printf("Extracted %d records\n", data.TotalCount)
func (c *Client) ExtractTable(tableName string) (*ExtractedData, error) {
	// Input validation
	if tableName == "" {
		return nil, fmt.Errorf("table name cannot be empty")
	}

	fmt.Printf("[INFO] ========================================\n")
	fmt.Printf("[INFO] Starting extraction from ServiceNow\n")
	fmt.Printf("[INFO] Table: %s\n", tableName)
	fmt.Printf("[INFO] Instance: %s\n", c.config.Instance)
	fmt.Printf("[INFO] Page Size: %d records/request\n", c.config.PageSize)
	fmt.Printf("[INFO] ========================================\n")

	allRecords := []Record{}
	offset := 0
	pageSize := c.config.PageSize
	runID := generateRunID()
	pageNumber := 1

	// Pagination loop - continues until no more records
	for {
		fmt.Printf("[INFO] Fetching page %d (offset: %d)...\n", pageNumber, offset)

		// Fetch a single page of records
		records, err := c.fetchPage(tableName, offset, pageSize)
		if err != nil {
			// Log error with context for debugging
			return nil, fmt.Errorf("failed to fetch page %d (offset=%d, table=%s): %w",
				pageNumber, offset, tableName, err)
		}

		// No more records - we've reached the end
		if len(records) == 0 {
			fmt.Printf("[INFO] No more records found. Extraction complete.\n")
			break
		}

		// Add records to collection
		allRecords = append(allRecords, records...)
		fmt.Printf("[SUCCESS] Page %d: Fetched %d records (cumulative total: %d)\n",
			pageNumber, len(records), len(allRecords))

		// Check if this was the last page (fewer records than page size)
		if len(records) < pageSize {
			fmt.Printf("[INFO] Last page detected (received %d < %d page size)\n",
				len(records), pageSize)
			break
		}

		// Move to next page
		offset += pageSize
		pageNumber++

		// Rate limiting - small delay between requests to respect API limits
		// This prevents 429 "Too Many Requests" errors
		fmt.Printf("[INFO] Rate limiting: Waiting 500ms before next request...\n")
		time.Sleep(500 * time.Millisecond)
	}

	fmt.Printf("[INFO] ========================================\n")
	fmt.Printf("[SUCCESS] Extraction Complete!\n")
	fmt.Printf("[INFO] Total Pages: %d\n", pageNumber)
	fmt.Printf("[INFO] Total Records: %d\n", len(allRecords))
	fmt.Printf("[INFO] Run ID: %s\n", runID)
	fmt.Printf("[INFO] ========================================\n")

	return &ExtractedData{
		Records:     allRecords,
		TableName:   tableName,
		TotalCount:  len(allRecords),
		ExtractedAt: time.Now(),
		RunID:       runID,
	}, nil
}

// =============================================================================
// HTTP Request Methods
// =============================================================================

// fetchPage fetches a single page of records from ServiceNow with retry logic
//
// This is a lower-level method that handles:
// - HTTP request construction
// - Authentication (Basic Auth or OAuth)
// - Error detection and retry with exponential backoff
// - Response parsing
//
// Parameters:
//   - tableName: ServiceNow table name
//   - offset: Starting record number (for pagination)
//   - limit: Number of records to fetch
//
// Returns:
//   - []Record: Array of records from this page
//   - error: Any errors encountered
func (c *Client) fetchPage(tableName string, offset, limit int) ([]Record, error) {
	// Build API URL
	// ServiceNow REST API format: /api/now/table/{table_name}
	apiURL := fmt.Sprintf("%s/api/now/table/%s", c.baseURL, tableName)

	// Add query parameters for pagination
	params := url.Values{}
	params.Add("sysparm_limit", fmt.Sprintf("%d", limit))   // How many records
	params.Add("sysparm_offset", fmt.Sprintf("%d", offset)) // Starting position

	fullURL := fmt.Sprintf("%s?%s", apiURL, params.Encode())
	fmt.Printf("[DEBUG] Request URL: %s\n", fullURL)

	// Create HTTP request
	req, err := http.NewRequest("GET", fullURL, nil)
	if err != nil {
		return nil, fmt.Errorf("failed to create HTTP request: %w", err)
	}

	// Set authentication headers
	if c.config.Username != "" && c.config.Password != "" {
		// Option 1: Basic Authentication (username + password)
		req.SetBasicAuth(c.config.Username, c.config.Password)
		fmt.Printf("[DEBUG] Using Basic Authentication (user: %s)\n", c.config.Username)
	} else if c.config.OAuthToken != "" {
		// Option 2: OAuth Token (Bearer token)
		req.Header.Set("Authorization", fmt.Sprintf("Bearer %s", c.config.OAuthToken))
		fmt.Printf("[DEBUG] Using OAuth Token Authentication\n")
	} else {
		return nil, fmt.Errorf("no authentication credentials provided (need username+password or OAuth token)")
	}

	// Set required headers
	req.Header.Set("Accept", "application/json")       // We want JSON response
	req.Header.Set("Content-Type", "application/json") // We're sending JSON

	// Execute request with retry logic
	var resp *http.Response
	var lastErr error

	// Retry loop with exponential backoff
	for attempt := 0; attempt <= c.config.MaxRetries; attempt++ {
		if attempt > 0 {
			// Calculate exponential backoff: 2s, 4s, 8s, 16s...
			waitTime := time.Duration(attempt) * 2 * time.Second
			fmt.Printf("[WARN] Retry attempt %d/%d after failure. Waiting %v...\n",
				attempt, c.config.MaxRetries, waitTime)
			time.Sleep(waitTime)
		}

		// Make HTTP request
		resp, lastErr = c.httpClient.Do(req)

		// Success - exit retry loop
		if lastErr == nil && resp != nil && resp.StatusCode == http.StatusOK {
			fmt.Printf("[DEBUG] Request successful (HTTP %d)\n", resp.StatusCode)
			break
		}

		// Log the error for debugging
		if lastErr != nil {
			fmt.Printf("[ERROR] HTTP request failed: %v\n", lastErr)
		} else if resp != nil {
			fmt.Printf("[ERROR] HTTP %d received (expected 200)\n", resp.StatusCode)
		}

		// If this was the last attempt, we'll return the error below
	}

	// After all retries, still failing
	if lastErr != nil {
		return nil, fmt.Errorf("request failed after %d retries: %w", c.config.MaxRetries, lastErr)
	}
	defer resp.Body.Close()

	// Check final response status
	if resp.StatusCode != http.StatusOK {
		// Read error body for more details
		bodyBytes, _ := io.ReadAll(resp.Body)
		return nil, fmt.Errorf("API returned HTTP %d (expected 200): %s",
			resp.StatusCode, string(bodyBytes))
	}

	// Parse JSON response
	var apiResp APIResponse
	if err := json.NewDecoder(resp.Body).Decode(&apiResp); err != nil {
		return nil, fmt.Errorf("failed to parse JSON response: %w", err)
	}

	fmt.Printf("[DEBUG] Successfully parsed %d records from response\n", len(apiResp.Result))
	return apiResp.Result, nil
}

// =============================================================================
// Connection Testing
// =============================================================================

// TestConnection tests the ServiceNow API connection
//
// This method:
// - Attempts to fetch 1 record from sys_user table (always exists)
// - Validates credentials and API access
// - Returns detailed error if connection fails
//
// Returns:
//   - error: nil if connection successful, error with details if failed
//
// Example:
//   if err := client.TestConnection(); err != nil {
//       log.Fatal("ServiceNow connection failed:", err)
//   }
func (c *Client) TestConnection() error {
	fmt.Println("[TEST] Testing ServiceNow API connection...")
	fmt.Printf("[TEST] Instance: %s\n", c.config.Instance)
	fmt.Printf("[TEST] Base URL: %s\n", c.baseURL)

	// Try to fetch 1 record from sys_user table
	// This table always exists in ServiceNow and is accessible to most users
	records, err := c.fetchPage("sys_user", 0, 1)
	if err != nil {
		// Provide detailed error message for troubleshooting
		return fmt.Errorf("connection test failed: %w\n\nPossible causes:\n"+
			"  1. Invalid username/password in .env file\n"+
			"  2. API access not enabled for your account\n"+
			"  3. ServiceNow instance URL is incorrect\n"+
			"  4. Network connectivity issues\n"+
			"  5. ServiceNow is down or maintenance mode", err)
	}

	if len(records) == 0 {
		return fmt.Errorf("connection test failed: API call succeeded but returned no data\n"+
			"This might indicate limited permissions on your account")
	}

	fmt.Println("[SUCCESS] ✅ ServiceNow API connection successful!")
	fmt.Printf("[SUCCESS] ✅ Retrieved test record from sys_user table\n")
	fmt.Printf("[SUCCESS] ✅ Authentication working correctly\n")
	return nil
}

// =============================================================================
// Utility Functions
// =============================================================================

// GetRecordHash generates MD5 hash of a record for change detection
//
// This is used to detect if a record has changed since last extraction.
// If the hash matches, we can skip updating that record in Snowflake.
//
// Parameters:
//   - record: ServiceNow record to hash
//
// Returns:
//   - string: MD5 hash as hexadecimal string
//
// Example:
//   hash1 := GetRecordHash(record)
//   // ... later ...
//   hash2 := GetRecordHash(updatedRecord)
//   if hash1 != hash2 {
//       // Record has changed, update it
//   }
func GetRecordHash(record Record) string {
	// Convert record to JSON (deterministic ordering)
	jsonData, err := json.Marshal(record)
	if err != nil {
		// If marshaling fails, return empty hash
		// This will force an update in Snowflake (safer than skipping)
		fmt.Printf("[WARN] Failed to marshal record for hashing: %v\n", err)
		return ""
	}

	// Calculate MD5 hash
	hash := md5.Sum(jsonData)
	return hex.EncodeToString(hash[:])
}

// generateRunID creates a unique ID for this extraction run
//
// Format: RUN_YYYYMMDD_HHMMSS
// Example: RUN_20241121_143045
//
// This ID is used to:
// - Track which records came from which extraction
// - Debug data quality issues
// - Identify partial or failed extractions
//
// Returns:
//   - string: Unique run ID
func generateRunID() string {
	return fmt.Sprintf("RUN_%s", time.Now().Format("20060102_150405"))
}

// GetRecordID extracts the sys_id from a ServiceNow record
//
// sys_id is ServiceNow's unique identifier for every record.
// It's a 32-character GUID (e.g., "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6")
//
// Parameters:
//   - record: ServiceNow record
//
// Returns:
//   - string: sys_id if found, empty string otherwise
//
// Example:
//   recordID := GetRecordID(record)
//   if recordID == "" {
//       log.Warn("Record has no sys_id")
//   }
func GetRecordID(record Record) string {
	// Try to extract sys_id field
	if sysID, ok := record["sys_id"].(string); ok {
		return sysID
	}

	// sys_id not found or not a string
	fmt.Printf("[WARN] Record does not have a valid sys_id: %+v\n", record)
	return ""
}
