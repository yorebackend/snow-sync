package main

import (
	"context"
	"flag"
	"log"
	"os"
	"os/signal"
	"syscall"
	"time"

	"tenable-data-ingestion/config"
	"tenable-data-ingestion/service"
	"tenable-data-ingestion/utils"

	"github.com/joho/godotenv"
)

func main() {
	// Parse command line arguments
	var (
		exportType = flag.String("type", "", "Export type: assets or vulnerabilities")
		daysAgo    = flag.Int("days_ago", 1, "Number of days ago to fetch data (default: 1 = yesterday)")
		dateStr    = flag.String("date", "", "Specific date in YYYY-MM-DD format (e.g., 2024-12-18)")
		updatedAt  = flag.Int64("updated_at", 0, "Start UNIX timestamp (e.g., 1704067200)")
		outputDir  = flag.String("output", "data", "Output directory for exported files")
		batchSize  = flag.Int("batch_size", 1000, "Batch size for processing")
		verbose    = flag.Bool("verbose", false, "Enable verbose logging")
	)
	flag.Parse()

	// Load environment variables
	if err := godotenv.Load(); err != nil {
		log.Printf("[WARN] Could not load .env file: %v", err)
	}

	// Initialize logger
	logger := utils.NewLogger(*verbose)
	logger.Info("Starting Tenable Data Ingestion Service")

	// Load configuration
	cfg, err := config.Load()
	if err != nil {
		logger.Fatal("Failed to load configuration", "error", err)
	}

	// Initialize service
	exportService := service.NewExportService(cfg, logger)

	// Determine export type and parameters
	if *exportType == "" {
		logger.Fatal("Export type is required. Use -type=assets or -type=vulnerabilities")
	}

	// Calculate timestamp based on provided options
	timestamp := calculateTimestamp(*updatedAt, *daysAgo, *dateStr, logger)

	// Create output directory
	if err := os.MkdirAll(*outputDir, 0755); err != nil {
		logger.Fatal("Failed to create output directory", "error", err, "path", *outputDir)
	}

	// Setup context with cancellation
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	// Setup signal handling for graceful shutdown
	sigChan := make(chan os.Signal, 1)
	signal.Notify(sigChan, syscall.SIGINT, syscall.SIGTERM)
	go func() {
		<-sigChan
		logger.Info("Received shutdown signal, cancelling operations...")
		cancel()
	}()

	// Execute export based on type
	startTime := time.Now()
	var result *service.ExportResult
	var exportErr error

	switch *exportType {
	case "assets":
		logger.Info("Starting asset export", "timestamp", timestamp, "date", time.Unix(timestamp, 0).UTC().Format("2006-01-02"))
		result, exportErr = exportService.ExportAssets(ctx, timestamp, *outputDir, *batchSize)
	case "vulnerabilities":
		logger.Info("Starting vulnerability export", "timestamp", timestamp, "date", time.Unix(timestamp, 0).UTC().Format("2006-01-02"))
		result, exportErr = exportService.ExportVulnerabilities(ctx, timestamp, *outputDir, *batchSize)
	default:
		logger.Fatal("Invalid export type", "type", *exportType, "valid_types", []string{"assets", "vulnerabilities"})
	}

	// Handle export result
	if exportErr != nil {
		logger.Fatal("Export failed", "error", exportErr, "type", *exportType)
	}

	elapsed := time.Since(startTime)
	logger.Info("Export completed successfully",
		"type", *exportType,
		"records", result.RecordCount,
		"files", result.FileCount,
		"duration", elapsed,
		"output_dir", *outputDir)

	// Log file details
	for _, file := range result.Files {
		logger.Info("Generated file", "file", file.Path, "size_mb", file.SizeMB, "records", file.RecordCount)
	}
}

// calculateTimestamp determines which timestamp to use based on provided options
func calculateTimestamp(updatedAt int64, daysAgo int, dateStr string, logger *utils.Logger) int64 {
	// Priority: explicit timestamp > specific date > days ago > default (yesterday)
	if updatedAt != 0 {
		logger.Info("Using explicit timestamp", "timestamp", updatedAt, "date", time.Unix(updatedAt, 0).UTC().Format("2006-01-02 15:04:05 UTC"))
		return updatedAt
	}

	if dateStr != "" {
		parsedDate, err := time.Parse("2006-01-02", dateStr)
		if err != nil {
			logger.Fatal("Invalid date format", "date", dateStr, "error", err, "expected_format", "YYYY-MM-DD")
		}
		timestamp := parsedDate.UTC().Unix()
		logger.Info("Using specific date", "date", dateStr, "timestamp", timestamp)
		return timestamp
	}

	// Default: use days ago (default 1 = yesterday)
	targetDate := time.Now().UTC().AddDate(0, 0, -daysAgo)
	timestamp := time.Date(targetDate.Year(), targetDate.Month(), targetDate.Day(), 0, 0, 0, 0, time.UTC).Unix()
	logger.Info("Using days ago", "days_ago", daysAgo, "date", targetDate.Format("2006-01-02"), "timestamp", timestamp)
	return timestamp
}
