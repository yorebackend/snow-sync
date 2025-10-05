package service

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sync"
	"time"

	"tenable-data-ingestion/config"
	"tenable-data-ingestion/dao"
	"tenable-data-ingestion/model"
	"tenable-data-ingestion/utils"
)

// ExportService handles the business logic for data exports
type ExportService struct {
	cfg    *config.Config
	logger *utils.Logger
	dao    *dao.TenableDAO
}

// ExportResult represents the result of an export operation
type ExportResult struct {
	RecordCount int64         `json:"record_count"`
	FileCount   int           `json:"file_count"`
	Files       []FileInfo    `json:"files"`
	Duration    time.Duration `json:"duration"`
	ExportUUID  string        `json:"export_uuid"`
}

// FileInfo represents information about an exported file
type FileInfo struct {
	Path        string  `json:"path"`
	SizeMB      float64 `json:"size_mb"`
	RecordCount int64   `json:"record_count"`
}

// NewExportService creates a new export service
func NewExportService(cfg *config.Config, logger *utils.Logger) *ExportService {
	tenableDAO := dao.NewTenableDAO(cfg, logger)
	return &ExportService{
		cfg:    cfg,
		logger: logger,
		dao:    tenableDAO,
	}
}

// ExportAssets exports asset data from Tenable
func (s *ExportService) ExportAssets(ctx context.Context, timestamp int64, outputDir string, batchSize int) (*ExportResult, error) {
	s.logger.Info("Starting asset export", "timestamp", timestamp, "batch_size", batchSize)

	// Add timeout context (45 minutes total)
	timeoutCtx, cancel := context.WithTimeout(ctx, 45*time.Minute)
	defer cancel()

	startTime := time.Now()

	// Start asset export
	exportUUID, err := s.dao.StartAssetExport(timestamp)
	if err != nil {
		return nil, fmt.Errorf("failed to start asset export: %w", err)
	}

	s.logger.Info("Asset export started", "export_uuid", exportUUID)

	// Wait for export to be ready
	time.Sleep(10 * time.Second)

	// Stream and process chunks
	result, err := s.streamChunksToFiles(timeoutCtx, exportUUID, "assets", timestamp, outputDir, batchSize)
	if err != nil {
		return nil, fmt.Errorf("failed to stream asset chunks: %w", err)
	}

	result.Duration = time.Since(startTime)
	result.ExportUUID = exportUUID

	s.logger.Info("Asset export completed",
		"records", result.RecordCount,
		"files", result.FileCount,
		"duration", result.Duration)

	return result, nil
}

// ExportVulnerabilities exports vulnerability data from Tenable
func (s *ExportService) ExportVulnerabilities(ctx context.Context, timestamp int64, outputDir string, batchSize int) (*ExportResult, error) {
	s.logger.Info("Starting vulnerability export", "timestamp", timestamp, "batch_size", batchSize)

	// Add timeout context (45 minutes total)
	timeoutCtx, cancel := context.WithTimeout(ctx, 45*time.Minute)
	defer cancel()

	startTime := time.Now()

	// Start vulnerability export
	exportUUID, err := s.dao.StartVulnExport(timestamp)
	if err != nil {
		return nil, fmt.Errorf("failed to start vulnerability export: %w", err)
	}

	s.logger.Info("Vulnerability export started", "export_uuid", exportUUID)

	// Wait for export to be ready
	time.Sleep(10 * time.Second)

	// Stream and process chunks
	result, err := s.streamChunksToFiles(timeoutCtx, exportUUID, "vulnerabilities", timestamp, outputDir, batchSize)
	if err != nil {
		return nil, fmt.Errorf("failed to stream vulnerability chunks: %w", err)
	}

	result.Duration = time.Since(startTime)
	result.ExportUUID = exportUUID

	s.logger.Info("Vulnerability export completed",
		"records", result.RecordCount,
		"files", result.FileCount,
		"duration", result.Duration)

	return result, nil
}

// streamChunksToFiles streams chunks to files with batching and file splitting
func (s *ExportService) streamChunksToFiles(ctx context.Context, exportUUID, exportType string, timestamp int64, outputDir string, batchSize int) (*ExportResult, error) {
	result := &ExportResult{
		Files: []FileInfo{},
	}

	downloaded := make(map[int]bool)
	var expectedChunks []int
	totalRecordsWritten := int64(0)
	fileCounter := 1

	// Mutex for thread-safe operations
	var downloadedMutex sync.Mutex
	var writerMutex sync.Mutex

	// Create initial output file
	dateStr := time.Unix(timestamp, 0).UTC().Format("20060102")
	baseFileName := fmt.Sprintf("tenable_%s_%s", exportType, dateStr)

	// Function to create new file
	createNewFile := func() (*os.File, string, error) {
		var outputFile string
		if exportType == "vulnerabilities" && fileCounter > 1 {
			// For vulnerabilities, create numbered files after the first one
			outputFile = filepath.Join(outputDir, fmt.Sprintf("%s_part%03d.ndjson", baseFileName, fileCounter))
		} else {
			outputFile = filepath.Join(outputDir, baseFileName+".ndjson")
		}

		file, err := os.Create(outputFile)
		if err != nil {
			return nil, "", fmt.Errorf("error creating output file: %w", err)
		}
		return file, outputFile, nil
	}

	// Create first file
	file, outputFile, err := createNewFile()
	if err != nil {
		return nil, err
	}
	defer file.Close()

	// Track file info
	currentFileInfo := FileInfo{
		Path: outputFile,
	}

	// File size limit for splitting (100MB)
	const maxFileSizeMB = 100
	const maxFileSizeBytes = maxFileSizeMB * 1024 * 1024

	// Timeout configuration
	const maxWaitTime = 30 * time.Minute         // Maximum time to wait for export
	const statusCheckInterval = 10 * time.Second // How often to check status
	startTime := time.Now()
	lastStatusChange := startTime
	var lastStatus string

	s.logger.Info("Starting concurrent chunk processing", "export_type", exportType, "max_file_size_mb", maxFileSizeMB, "max_wait_time", maxWaitTime)

	for {
		select {
		case <-ctx.Done():
			return nil, ctx.Err()
		default:
		}

		// Check timeout
		if time.Since(startTime) > maxWaitTime {
			return nil, fmt.Errorf("export timed out after %v - export may be stuck in QUEUED status", maxWaitTime)
		}

		// Get export status
		status, err := s.dao.GetExportStatus(exportUUID, exportType)
		if err != nil {
			s.logger.Warn("Status fetch failed, retrying", "error", err)
			time.Sleep(5 * time.Second)
			continue
		}

		// Track status changes
		if status.Status != lastStatus {
			s.logger.Info("Export status changed", "from", lastStatus, "to", status.Status, "export_uuid", exportUUID)
			lastStatus = status.Status
			lastStatusChange = time.Now()
		}

		// Check for stuck status
		if status.Status == "QUEUED" && time.Since(lastStatusChange) > 5*time.Minute {
			s.logger.Warn("Export stuck in QUEUED status for more than 5 minutes", "export_uuid", exportUUID)
		}

		// Check for failed status
		if status.Status == "FAILED" {
			return nil, fmt.Errorf("export failed with status: %s", status.Status)
		}

		chunks := status.ChunksAvailable
		s.logger.Debug("Export status", "status", status.Status, "chunks_available", len(chunks))

		// Set expected chunks on first iteration
		if len(expectedChunks) == 0 && len(chunks) > 0 {
			expectedChunks = make([]int, len(chunks))
			copy(expectedChunks, chunks)
			s.logger.Info("Expected chunks identified", "count", len(expectedChunks))
		}

		// If still in QUEUED status and no chunks available, wait and continue
		if status.Status == "QUEUED" && len(chunks) == 0 {
			s.logger.Debug("Export still queued, waiting for chunks to become available", "export_uuid", exportUUID)
			time.Sleep(statusCheckInterval)
			continue
		}

		// Find chunks that need to be downloaded
		var chunksToDownload []int
		downloadedMutex.Lock()
		for _, chunkID := range chunks {
			if !downloaded[chunkID] {
				chunksToDownload = append(chunksToDownload, chunkID)
			}
		}
		downloadedMutex.Unlock()

		// Download chunks concurrently if there are any
		if len(chunksToDownload) > 0 {
			s.logger.Info("Downloading chunks", "count", len(chunksToDownload), "export_type", exportType)

			// Process chunks with batching
			for _, chunkID := range chunksToDownload {
				select {
				case <-ctx.Done():
					return nil, ctx.Err()
				default:
				}

				// Download chunk
				var records interface{}
				if exportType == "assets" {
					assets, err := s.dao.DownloadAssetChunk(exportUUID, chunkID)
					if err != nil {
						s.logger.Error("Failed to download asset chunk", "chunk_id", chunkID, "error", err)
						continue
					}
					records = assets
				} else {
					vulns, err := s.dao.DownloadVulnChunk(exportUUID, chunkID)
					if err != nil {
						s.logger.Error("Failed to download vulnerability chunk", "chunk_id", chunkID, "error", err)
						continue
					}
					records = vulns
				}

				// Process records in batches
				err := s.processRecordsBatch(ctx, records, timestamp, file, &currentFileInfo, &totalRecordsWritten, batchSize, &writerMutex)
				if err != nil {
					s.logger.Error("Failed to process records batch", "chunk_id", chunkID, "error", err)
					continue
				}

				// Check if we need to create a new file due to size (only for vulnerabilities)
				if exportType == "vulnerabilities" {
					writerMutex.Lock()
					if fileInfo, err := file.Stat(); err == nil && fileInfo.Size() >= maxFileSizeBytes {
						// Finalize current file
						if currentFileInfo.RecordCount > 0 {
							currentFileInfo.SizeMB = float64(fileInfo.Size()) / (1024 * 1024)
							result.Files = append(result.Files, currentFileInfo)
							result.FileCount++
							s.logger.Info("File size limit reached, created new file", "file", currentFileInfo.Path, "size_mb", currentFileInfo.SizeMB, "records", currentFileInfo.RecordCount)
						}

						// Close current file and create new one
						file.Close()
						fileCounter++
						file, outputFile, err = createNewFile()
						if err != nil {
							writerMutex.Unlock()
							return nil, err
						}
						defer file.Close()

						// Reset file info for new file
						currentFileInfo = FileInfo{
							Path: outputFile,
						}
					}
					writerMutex.Unlock()
				}

				// Mark chunk as downloaded
				downloadedMutex.Lock()
				downloaded[chunkID] = true
				downloadedMutex.Unlock()

				s.logger.Debug("Processed chunk", "chunk_id", chunkID, "total_records", totalRecordsWritten)
			}
		}

		// Check if all chunks are downloaded
		if len(expectedChunks) > 0 && len(downloaded) >= len(expectedChunks) {
			s.logger.Info("All chunks downloaded", "total_chunks", len(expectedChunks), "downloaded", len(downloaded))
			break
		}

		// Wait before next iteration
		time.Sleep(statusCheckInterval)
	}

	// Finalize current file
	if currentFileInfo.RecordCount > 0 {
		// Get file size
		if fileInfo, err := file.Stat(); err == nil {
			currentFileInfo.SizeMB = float64(fileInfo.Size()) / (1024 * 1024)
		}
		result.Files = append(result.Files, currentFileInfo)
		result.FileCount++
	}

	result.RecordCount = totalRecordsWritten

	s.logger.Info("Chunk processing completed",
		"total_records", totalRecordsWritten,
		"files_created", result.FileCount,
		"duration", time.Since(startTime))

	return result, nil
}

// processRecordsBatch processes records in batches and handles file splitting
func (s *ExportService) processRecordsBatch(ctx context.Context, records interface{}, timestamp int64, file *os.File, fileInfo *FileInfo, totalRecords *int64, batchSize int, writerMutex *sync.Mutex) error {
	writerMutex.Lock()
	defer writerMutex.Unlock()

	// Convert records to JSON lines
	var jsonLines []string
	switch v := records.(type) {
	case []model.Asset:
		s.logger.Info("Processing asset batch", "count", len(v))
		for i, asset := range v {
			// Add metadata
			asset.SourceTool = "tenable-go"
			asset.SourceType = "asset"
			asset.ExportUUID = fmt.Sprintf("%d", time.Now().Unix())
			asset.Timestamp = time.Now().UTC().Format(time.RFC3339)

			// For now, include all assets without timestamp filtering to debug the issue
			// TODO: Re-enable timestamp filtering once we understand the JSON issue
			shouldInclude := true

			// Debug logging for first few assets
			if i < 3 {
				s.logger.Debug("Processing asset", "index", i, "id", asset.ID, "updated_at", asset.UpdatedAt, "should_include", shouldInclude)
			}

			if shouldInclude {
				jsonData, err := json.Marshal(asset)
				if err != nil {
					s.logger.Error("Failed to marshal asset", "asset_id", asset.ID, "error", err)
					continue
				}
				jsonLines = append(jsonLines, string(jsonData))
			}
		}
		s.logger.Info("Asset processing complete", "total_assets", len(v), "json_lines_generated", len(jsonLines))
	case []model.Vulnerability:
		for _, vuln := range v {
			// Generate unique vulnerability ID (Tenable doesn't provide one)
			vuln.VulnID = vuln.GenerateVulnID()

			// Add metadata
			vuln.SourceTool = "tenable-go"
			vuln.SourceType = "vulnerability"
			vuln.ExportUUID = fmt.Sprintf("%d", time.Now().Unix())
			vuln.Timestamp = time.Now().UTC().Format(time.RFC3339)

			jsonData, err := json.Marshal(vuln)
			if err != nil {
				s.logger.Error("Failed to marshal vulnerability", "error", err)
				continue
			}
			jsonLines = append(jsonLines, string(jsonData))
		}
	}

	// Write JSON lines to file
	s.logger.Debug("Writing JSON lines to file", "count", len(jsonLines))
	for _, line := range jsonLines {
		if _, err := file.WriteString(line + "\n"); err != nil {
			return fmt.Errorf("failed to write to file: %w", err)
		}
		*totalRecords++
		fileInfo.RecordCount++
	}

	return nil
}
