package tests

import (
	"context"
	"os"
	"testing"
	"time"

	"tenable-data-ingestion/config"
	"tenable-data-ingestion/service"
	"tenable-data-ingestion/utils"
)

// TestTenableIntegration tests the complete Tenable integration
func TestTenableIntegration(t *testing.T) {
	// Skip if not in integration test environment
	if os.Getenv("INTEGRATION_TEST") != "true" {
		t.Skip("Skipping integration test. Set INTEGRATION_TEST=true to run")
	}

	// Load configuration
	cfg, err := config.Load()
	if err != nil {
		t.Fatalf("Failed to load configuration: %v", err)
	}

	// Initialize logger
	logger := utils.NewLogger(true)

	// Initialize service
	exportService := service.NewExportService(cfg, logger)

	// Test context
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
	defer cancel()

	// Test asset export (small date range)
	t.Run("AssetExport", func(t *testing.T) {
		timestamp := time.Now().UTC().AddDate(0, 0, -1).Unix() // Yesterday

		result, err := exportService.ExportAssets(ctx, timestamp, "test_data", 100)
		if err != nil {
			t.Fatalf("Asset export failed: %v", err)
		}

		if result.RecordCount == 0 {
			t.Log("No asset records found (this may be normal)")
		} else {
			t.Logf("Exported %d asset records", result.RecordCount)
		}

		if result.FileCount == 0 {
			t.Error("Expected at least one file to be created")
		}
	})

	// Test vulnerability export (small date range)
	t.Run("VulnerabilityExport", func(t *testing.T) {
		timestamp := time.Now().UTC().AddDate(0, 0, -1).Unix() // Yesterday

		result, err := exportService.ExportVulnerabilities(ctx, timestamp, "test_data", 100)
		if err != nil {
			t.Fatalf("Vulnerability export failed: %v", err)
		}

		if result.RecordCount == 0 {
			t.Log("No vulnerability records found (this may be normal)")
		} else {
			t.Logf("Exported %d vulnerability records", result.RecordCount)
		}

		if result.FileCount == 0 {
			t.Error("Expected at least one file to be created")
		}
	})
}

// TestConfigurationValidation tests configuration validation
func TestConfigurationValidation(t *testing.T) {
	// Test with missing required environment variables
	originalAccessKey := os.Getenv("TENABLE_ACCESS_KEY")
	originalSecretKey := os.Getenv("TENABLE_SECRET_KEY")

	// Temporarily unset required variables
	os.Unsetenv("TENABLE_ACCESS_KEY")
	os.Unsetenv("TENABLE_SECRET_KEY")

	// Restore after test
	defer func() {
		if originalAccessKey != "" {
			os.Setenv("TENABLE_ACCESS_KEY", originalAccessKey)
		}
		if originalSecretKey != "" {
			os.Setenv("TENABLE_SECRET_KEY", originalSecretKey)
		}
	}()

	// Test that configuration fails with missing required variables
	_, err := config.Load()
	if err == nil {
		t.Error("Expected configuration to fail with missing required variables")
	}
}

// TestLogger tests the logger functionality
func TestLogger(t *testing.T) {
	logger := utils.NewLogger(true)

	// Test all log levels
	logger.Info("Test info message", "key", "value")
	logger.Warn("Test warning message", "key", "value")
	logger.Error("Test error message", "key", "value")
	logger.Debug("Test debug message", "key", "value")

	// Test with different data types
	logger.Info("Test with different types",
		"string", "test",
		"int", 123,
		"bool", true,
		"float", 3.14)
}

// BenchmarkExportService benchmarks the export service
func BenchmarkExportService(b *testing.B) {
	// Skip if not in benchmark environment
	if os.Getenv("BENCHMARK_TEST") != "true" {
		b.Skip("Skipping benchmark test. Set BENCHMARK_TEST=true to run")
	}

	cfg, err := config.Load()
	if err != nil {
		b.Fatalf("Failed to load configuration: %v", err)
	}

	logger := utils.NewLogger(false)
	exportService := service.NewExportService(cfg, logger)

	ctx := context.Background()
	timestamp := time.Now().UTC().AddDate(0, 0, -1).Unix()

	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		_, err := exportService.ExportAssets(ctx, timestamp, "benchmark_data", 1000)
		if err != nil {
			b.Fatalf("Benchmark failed: %v", err)
		}
	}
}
