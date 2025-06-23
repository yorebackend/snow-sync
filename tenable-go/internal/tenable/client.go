package tenable

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strings"
	"time"
)

const (
	BaseURL    = "https://cloud.tenable.com"
	ChunkSize  = 1000
	RetryDelay = 5 * time.Second
)

// Client represents a Tenable API client
type Client struct {
	accessKey  string
	secretKey  string
	httpClient *http.Client
	baseURL    string
}

// NewClient creates a new Tenable API client
func NewClient(accessKey, secretKey string) *Client {
	return &Client{
		accessKey:  accessKey,
		secretKey:  secretKey,
		httpClient: &http.Client{Timeout: 30 * time.Second},
		baseURL:    BaseURL,
	}
}

// makeRequest makes an HTTP request with authentication headers
func (c *Client) makeRequest(method, endpoint string, body interface{}) (*http.Response, error) {
	var reqBody io.Reader
	if body != nil {
		jsonBody, err := json.Marshal(body)
		if err != nil {
			return nil, fmt.Errorf("error marshaling request body: %w", err)
		}
		reqBody = bytes.NewBuffer(jsonBody)
	}

	req, err := http.NewRequest(method, c.baseURL+endpoint, reqBody)
	if err != nil {
		return nil, fmt.Errorf("error creating request: %w", err)
	}

	// Set headers
	req.Header.Set("X-ApiKeys", fmt.Sprintf("accessKey=%s;secretKey=%s", c.accessKey, c.secretKey))
	req.Header.Set("Content-Type", "application/json")

	return c.httpClient.Do(req)
}

// StartAssetExport starts an asset export job
func (c *Client) StartAssetExport(updatedAt int64) (string, error) {
	fmt.Printf("[*] Starting asset export from timestamp: %d\n", updatedAt)

	request := ExportRequest{
		ChunkSize: ChunkSize,
		Filters: map[string]interface{}{
			"updated_at": updatedAt,
		},
	}

	resp, err := c.makeRequest("POST", "/assets/export", request)
	if err != nil {
		return "", fmt.Errorf("error making export request: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode == 200 {
		var exportResp ExportResponse
		if err := json.NewDecoder(resp.Body).Decode(&exportResp); err != nil {
			return "", fmt.Errorf("error decoding export response: %w", err)
		}
		fmt.Printf("[+] Asset Export UUID: %s\n", exportResp.ExportUUID)
		return exportResp.ExportUUID, nil
	}

	if resp.StatusCode == 429 {
		fmt.Println("[!] Export already in progress. Reusing existing export UUID.")
		bodyBytes, err := io.ReadAll(resp.Body)
		if err != nil {
			return "", fmt.Errorf("error reading 429 response body: %w", err)
		}

		re := regexp.MustCompile(`job_uuid=([a-f0-9\-]+)`)
		matches := re.FindStringSubmatch(string(bodyBytes))
		if len(matches) > 1 {
			exportUUID := matches[1]
			fmt.Printf("[+] Reused export_uuid: %s\n", exportUUID)
			return exportUUID, nil
		}
		return "", fmt.Errorf("could not extract export_uuid from 429 response")
	}

	bodyBytes, _ := io.ReadAll(resp.Body)
	return "", fmt.Errorf("export failed: %d %s", resp.StatusCode, string(bodyBytes))
}

// StartVulnExport starts a vulnerability export job
func (c *Client) StartVulnExport(since int64) (string, error) {
	fmt.Printf("[*] Starting vuln export from %d (%s)...\n", since, time.Unix(since, 0).UTC().Format(time.RFC3339))

	// Vulnerability export API doesn't accept chunk_size parameter
	request := map[string]interface{}{
		"filters": map[string]interface{}{
			"since": since,
		},
	}

	resp, err := c.makeRequest("POST", "/vulns/export", request)
	if err != nil {
		return "", fmt.Errorf("error making export request: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		bodyBytes, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("export failed: %d %s", resp.StatusCode, string(bodyBytes))
	}

	var exportResp ExportResponse
	if err := json.NewDecoder(resp.Body).Decode(&exportResp); err != nil {
		return "", fmt.Errorf("error decoding export response: %w", err)
	}
	fmt.Printf("[+] Export UUID: %s\n", exportResp.ExportUUID)
	return exportResp.ExportUUID, nil
}

// GetExportStatus gets the status of an export job
func (c *Client) GetExportStatus(exportUUID string, exportType string) (*ExportStatus, error) {
	var endpoint string
	if exportType == "assets" {
		endpoint = fmt.Sprintf("/assets/export/%s/status", exportUUID)
	} else {
		endpoint = fmt.Sprintf("/vulns/export/%s/status", exportUUID)
	}

	resp, err := c.makeRequest("GET", endpoint, nil)
	if err != nil {
		return nil, fmt.Errorf("error getting export status: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("status fetch failed: %d", resp.StatusCode)
	}

	var status ExportStatus
	if err := json.NewDecoder(resp.Body).Decode(&status); err != nil {
		return nil, fmt.Errorf("error decoding status response: %w", err)
	}

	return &status, nil
}

// DownloadAssetChunk downloads a specific chunk of asset data
func (c *Client) DownloadAssetChunk(exportUUID string, chunkID int) ([]Asset, error) {
	endpoint := fmt.Sprintf("/assets/export/%s/chunks/%d", exportUUID, chunkID)

	resp, err := c.makeRequest("GET", endpoint, nil)
	if err != nil {
		return nil, fmt.Errorf("error downloading chunk %d: %w", chunkID, err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("failed to download chunk %d: %d", chunkID, resp.StatusCode)
	}

	// The response can be either a direct array or an object with "assets" field
	bodyBytes, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, fmt.Errorf("error reading chunk response: %w", err)
	}

	// Try to unmarshal as direct array first
	var assets []Asset
	if err := json.Unmarshal(bodyBytes, &assets); err == nil {
		return assets, nil
	}

	// If that fails, try as object with "assets" field
	var chunkResp struct {
		Assets []Asset `json:"assets"`
	}
	if err := json.Unmarshal(bodyBytes, &chunkResp); err != nil {
		return nil, fmt.Errorf("error unmarshaling chunk response: %w", err)
	}

	return chunkResp.Assets, nil
}

// DownloadVulnChunk downloads a specific chunk of vulnerability data
func (c *Client) DownloadVulnChunk(exportUUID string, chunkID int) ([]Vulnerability, error) {
	endpoint := fmt.Sprintf("/vulns/export/%s/chunks/%d", exportUUID, chunkID)

	resp, err := c.makeRequest("GET", endpoint, nil)
	if err != nil {
		return nil, fmt.Errorf("error downloading chunk %d: %w", chunkID, err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("failed to download chunk %d: %d", chunkID, resp.StatusCode)
	}

	var vulns []Vulnerability
	if err := json.NewDecoder(resp.Body).Decode(&vulns); err != nil {
		return nil, fmt.Errorf("error decoding vulnerabilities: %w", err)
	}

	return vulns, nil
}

// WaitForChunks waits for chunks to become available for vulnerability export
func (c *Client) WaitForChunks(exportUUID string, maxWait time.Duration) ([]int, error) {
	fmt.Println("[*] Waiting for chunks to become available...")
	startTime := time.Now()

	for time.Since(startTime) < maxWait {
		status, err := c.GetExportStatus(exportUUID, "vulns")
		if err != nil {
			time.Sleep(RetryDelay)
			continue
		}

		fmt.Printf("[*] Status: %s | Chunks available: %d\n", strings.ToUpper(status.Status), len(status.ChunksAvailable))

		if len(status.ChunksAvailable) > 0 {
			return status.ChunksAvailable, nil
		}

		if status.Status == "cancelled" || status.Status == "error" {
			return nil, fmt.Errorf("export failed with status: %s", status.Status)
		}

		time.Sleep(RetryDelay)
	}

	return nil, fmt.Errorf("timeout waiting for chunks")
}
