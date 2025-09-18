package dao

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"time"

	"tenable-data-ingestion/config"
	"tenable-data-ingestion/model"
	"tenable-data-ingestion/utils"
)

const (
	MaxConcurrentDownloads = 5
	RetryDelay             = 5 * time.Second
)

// TenableDAO handles external interactions with Tenable API
type TenableDAO struct {
	cfg        *config.Config
	logger     *utils.Logger
	httpClient *http.Client
	baseURL    string
	accessKey  string
	secretKey  string
}

// NewTenableDAO creates a new Tenable DAO instance
func NewTenableDAO(cfg *config.Config, logger *utils.Logger) *TenableDAO {
	return &TenableDAO{
		cfg:        cfg,
		logger:     logger,
		httpClient: &http.Client{Timeout: cfg.Tenable.Timeout},
		baseURL:    cfg.Tenable.BaseURL,
		accessKey:  cfg.Tenable.AccessKey,
		secretKey:  cfg.Tenable.SecretKey,
	}
}

// StartAssetExport starts an asset export job
func (dao *TenableDAO) StartAssetExport(updatedAt int64) (string, error) {
	dao.logger.Info("Starting asset export", "timestamp", updatedAt)

	request := model.ExportRequest{
		ChunkSize: dao.cfg.Tenable.ChunkSize,
		Filters: map[string]interface{}{
			"updated_at": updatedAt,
		},
	}

	resp, err := dao.makeRequest("POST", "/assets/export", request)
	if err != nil {
		return "", fmt.Errorf("error making export request: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode == 200 {
		var exportResp model.ExportResponse
		if err := json.NewDecoder(resp.Body).Decode(&exportResp); err != nil {
			return "", fmt.Errorf("error decoding export response: %w", err)
		}
		dao.logger.Info("Asset export started", "export_uuid", exportResp.ExportUUID)
		return exportResp.ExportUUID, nil
	}

	if resp.StatusCode == 429 {
		dao.logger.Info("Export already in progress, reusing existing export")
		bodyBytes, err := io.ReadAll(resp.Body)
		if err != nil {
			return "", fmt.Errorf("error reading 429 response body: %w", err)
		}

		re := regexp.MustCompile(`job_uuid=([a-f0-9\-]+)`)
		matches := re.FindStringSubmatch(string(bodyBytes))
		if len(matches) > 1 {
			exportUUID := matches[1]
			dao.logger.Info("Reused existing export", "export_uuid", exportUUID)
			return exportUUID, nil
		}
		return "", fmt.Errorf("could not extract export_uuid from 429 response")
	}

	bodyBytes, _ := io.ReadAll(resp.Body)
	return "", fmt.Errorf("export failed: %d %s", resp.StatusCode, string(bodyBytes))
}

// StartVulnExport starts a vulnerability export job
func (dao *TenableDAO) StartVulnExport(since int64) (string, error) {
	dao.logger.Info("Starting vulnerability export", "timestamp", since, "date", time.Unix(since, 0).UTC().Format(time.RFC3339))

	request := map[string]interface{}{
		"filters": map[string]interface{}{
			"since": since,
		},
	}

	resp, err := dao.makeRequest("POST", "/vulns/export", request)
	if err != nil {
		return "", fmt.Errorf("error making export request: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode == 200 {
		var exportResp model.ExportResponse
		if err := json.NewDecoder(resp.Body).Decode(&exportResp); err != nil {
			return "", fmt.Errorf("error decoding export response: %w", err)
		}
		dao.logger.Info("Vulnerability export started", "export_uuid", exportResp.ExportUUID)
		return exportResp.ExportUUID, nil
	}

	// Handle 409 conflict - export already in progress
	if resp.StatusCode == 409 {
		dao.logger.Info("Vulnerability export already in progress, extracting existing job ID")
		bodyBytes, err := io.ReadAll(resp.Body)
		if err != nil {
			return "", fmt.Errorf("error reading 409 response body: %w", err)
		}

		// Parse the JSON response to extract the active_job_id
		var conflictResp struct {
			ActiveJobID string `json:"active_job_id"`
		}
		if err := json.Unmarshal(bodyBytes, &conflictResp); err != nil {
			dao.logger.Warn("Failed to parse 409 response JSON, trying regex fallback", "error", err)
			// Fallback to regex extraction like in asset export
			re := regexp.MustCompile(`"active_job_id":"([a-f0-9\-]+)"`)
			matches := re.FindStringSubmatch(string(bodyBytes))
			if len(matches) > 1 {
				exportUUID := matches[1]
				dao.logger.Info("Reused existing vulnerability export", "export_uuid", exportUUID)
				return exportUUID, nil
			}
			return "", fmt.Errorf("could not extract active_job_id from 409 response")
		}

		if conflictResp.ActiveJobID != "" {
			dao.logger.Info("Reused existing vulnerability export", "export_uuid", conflictResp.ActiveJobID)
			dao.logger.Info("Note: The existing export may take some time to complete. The pipeline will wait for it to finish.")
			return conflictResp.ActiveJobID, nil
		}
		return "", fmt.Errorf("active_job_id is empty in 409 response")
	}

	// Handle 429 rate limit (similar to asset export)
	if resp.StatusCode == 429 {
		dao.logger.Info("Export rate limited, reusing existing export")
		bodyBytes, err := io.ReadAll(resp.Body)
		if err != nil {
			return "", fmt.Errorf("error reading 429 response body: %w", err)
		}

		re := regexp.MustCompile(`job_uuid=([a-f0-9\-]+)`)
		matches := re.FindStringSubmatch(string(bodyBytes))
		if len(matches) > 1 {
			exportUUID := matches[1]
			dao.logger.Info("Reused existing vulnerability export", "export_uuid", exportUUID)
			return exportUUID, nil
		}
		return "", fmt.Errorf("could not extract export_uuid from 429 response")
	}

	bodyBytes, _ := io.ReadAll(resp.Body)
	return "", fmt.Errorf("export failed: %d %s", resp.StatusCode, string(bodyBytes))
}

// GetExportStatus gets the status of an export job
func (dao *TenableDAO) GetExportStatus(exportUUID string, exportType string) (*model.ExportStatus, error) {
	var endpoint string
	if exportType == "assets" {
		endpoint = fmt.Sprintf("/assets/export/%s/status", exportUUID)
	} else {
		endpoint = fmt.Sprintf("/vulns/export/%s/status", exportUUID)
	}

	resp, err := dao.makeRequest("GET", endpoint, nil)
	if err != nil {
		return nil, fmt.Errorf("error getting export status: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("status fetch failed: %d", resp.StatusCode)
	}

	var status model.ExportStatus
	if err := json.NewDecoder(resp.Body).Decode(&status); err != nil {
		return nil, fmt.Errorf("error decoding status response: %w", err)
	}

	return &status, nil
}

// CheckExistingExports checks if there are any existing exports that can be reused
func (dao *TenableDAO) CheckExistingExports(exportType string) ([]string, error) {
	var endpoint string
	if exportType == "assets" {
		endpoint = "/assets/export"
	} else {
		endpoint = "/vulns/export"
	}

	resp, err := dao.makeRequest("GET", endpoint, nil)
	if err != nil {
		return nil, fmt.Errorf("error checking existing exports: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("failed to check existing exports: %d", resp.StatusCode)
	}

	var exports []struct {
		ExportUUID string `json:"export_uuid"`
		Status     string `json:"status"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&exports); err != nil {
		return nil, fmt.Errorf("error decoding exports response: %w", err)
	}

	var activeExports []string
	for _, export := range exports {
		if export.Status == "QUEUED" || export.Status == "PROCESSING" {
			activeExports = append(activeExports, export.ExportUUID)
		}
	}

	return activeExports, nil
}

// DownloadAssetChunk downloads a specific chunk of asset data
func (dao *TenableDAO) DownloadAssetChunk(exportUUID string, chunkID int) ([]model.Asset, error) {
	endpoint := fmt.Sprintf("/assets/export/%s/chunks/%d", exportUUID, chunkID)

	resp, err := dao.makeRequest("GET", endpoint, nil)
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
	var assets []model.Asset
	if err := json.Unmarshal(bodyBytes, &assets); err == nil {
		return assets, nil
	}

	// If that fails, try as object with "assets" field
	var chunkResp struct {
		Assets []model.Asset `json:"assets"`
	}
	if err := json.Unmarshal(bodyBytes, &chunkResp); err != nil {
		return nil, fmt.Errorf("error unmarshaling chunk response: %w", err)
	}

	return chunkResp.Assets, nil
}

// DownloadVulnChunk downloads a specific chunk of vulnerability data
func (dao *TenableDAO) DownloadVulnChunk(exportUUID string, chunkID int) ([]model.Vulnerability, error) {
	endpoint := fmt.Sprintf("/vulns/export/%s/chunks/%d", exportUUID, chunkID)

	resp, err := dao.makeRequest("GET", endpoint, nil)
	if err != nil {
		return nil, fmt.Errorf("error downloading chunk %d: %w", chunkID, err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("failed to download chunk %d: %d", chunkID, resp.StatusCode)
	}

	// The response can be either a direct array or an object with "vulnerabilities" field
	bodyBytes, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, fmt.Errorf("error reading chunk response: %w", err)
	}

	// Try to unmarshal as direct array first
	var vulns []model.Vulnerability
	if err := json.Unmarshal(bodyBytes, &vulns); err == nil {
		return vulns, nil
	}

	// If that fails, try as object with "vulnerabilities" field
	var chunkResp struct {
		Vulnerabilities []model.Vulnerability `json:"vulnerabilities"`
	}
	if err := json.Unmarshal(bodyBytes, &chunkResp); err != nil {
		return nil, fmt.Errorf("error unmarshaling chunk response: %w", err)
	}

	return chunkResp.Vulnerabilities, nil
}

// makeRequest makes an HTTP request with authentication headers
func (dao *TenableDAO) makeRequest(method, endpoint string, body interface{}) (*http.Response, error) {
	var reqBody io.Reader
	if body != nil {
		jsonBody, err := json.Marshal(body)
		if err != nil {
			return nil, fmt.Errorf("error marshaling request body: %w", err)
		}
		reqBody = bytes.NewBuffer(jsonBody)
	}

	req, err := http.NewRequest(method, dao.baseURL+endpoint, reqBody)
	if err != nil {
		return nil, fmt.Errorf("error creating request: %w", err)
	}

	// Set headers
	req.Header.Set("X-ApiKeys", fmt.Sprintf("accessKey=%s;secretKey=%s", dao.accessKey, dao.secretKey))
	req.Header.Set("Content-Type", "application/json")

	return dao.httpClient.Do(req)
}
