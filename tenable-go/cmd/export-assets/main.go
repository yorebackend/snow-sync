package main

import (
	"bufio"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"

	"tenable-export/internal/tenable"

	"github.com/joho/godotenv"
)

// ChunkResult represents the result of downloading a chunk
type ChunkResult struct {
	ChunkID int
	Assets  []tenable.Asset
	Error   error
}

const MaxConcurrentDownloads = 5 // Number of concurrent chunk downloads

func main() {
	// Parse command line arguments with multiple date options
	var updatedAt int64
	var daysAgo int
	var dateStr string

	flag.Int64Var(&updatedAt, "updated_at", 0, "Start UNIX timestamp (e.g., 1704067200)")
	flag.IntVar(&daysAgo, "days_ago", 1, "Number of days ago to fetch data (default: 1 = yesterday)")
	flag.StringVar(&dateStr, "date", "", "Specific date in YYYY-MM-DD format (e.g., 2024-12-18)")
	flag.Parse()

	// Determine the timestamp to use
	timestamp := calculateTimestamp(updatedAt, daysAgo, dateStr)

	// Load environment variables
	if err := godotenv.Load(); err != nil {
		fmt.Printf("[!] Warning: Could not load .env file: %v\n", err)
	}

	accessKey := os.Getenv("TENABLE_ACCESS_KEY")
	secretKey := os.Getenv("TENABLE_SECRET_KEY")
	if accessKey == "" || secretKey == "" {
		fmt.Println("[!] TENABLE_ACCESS_KEY or TENABLE_SECRET_KEY missing.")
		os.Exit(1)
	}

	// Create Tenable client
	client := tenable.NewClient(accessKey, secretKey)

	// Generate output file name
	dateStr = time.Unix(timestamp, 0).UTC().Format("20060102")
	outFile := filepath.Join("data", fmt.Sprintf("tenable_assets_%s.ndjson", dateStr))

	// Ensure data directory exists
	if err := os.MkdirAll("data", 0755); err != nil {
		log.Fatalf("[!] Could not create data directory: %v", err)
	}

	startTime := time.Now()

	// Start asset export
	exportUUID, err := client.StartAssetExport(timestamp)
	if err != nil {
		log.Fatalf("[!] Failed to start asset export: %v", err)
	}

	// Wait a bit for the export to initialize
	time.Sleep(10 * time.Second)

	// Stream chunks to NDJSON with concurrency
	if err := streamChunksToNDJSONConcurrent(client, exportUUID, timestamp, outFile); err != nil {
		log.Fatalf("[!] Failed to stream chunks: %v", err)
	}

	elapsed := time.Since(startTime)
	fmt.Printf("[⏱] Completed in %.2f seconds\n", elapsed.Seconds())
}

// calculateTimestamp determines which timestamp to use based on provided options
func calculateTimestamp(updatedAt int64, daysAgo int, dateStr string) int64 {
	// Priority: explicit timestamp > specific date > days ago > default (yesterday)
	if updatedAt != 0 {
		fmt.Printf("[*] Using explicit timestamp: %d (%s)\n",
			updatedAt, time.Unix(updatedAt, 0).UTC().Format("2006-01-02 15:04:05 UTC"))
		return updatedAt
	}

	if dateStr != "" {
		parsedDate, err := time.Parse("2006-01-02", dateStr)
		if err != nil {
			log.Fatalf("[!] Invalid date format '%s'. Use YYYY-MM-DD format (e.g., 2024-12-18)", dateStr)
		}
		timestamp := parsedDate.UTC().Unix()
		fmt.Printf("[*] Using specific date: %s (timestamp: %d)\n", dateStr, timestamp)
		return timestamp
	}

	// Default: use days ago (default 1 = yesterday)
	targetDate := time.Now().UTC().AddDate(0, 0, -daysAgo)
	timestamp := time.Date(targetDate.Year(), targetDate.Month(), targetDate.Day(), 0, 0, 0, 0, time.UTC).Unix()
	fmt.Printf("[*] Using %d days ago: %s (timestamp: %d)\n",
		daysAgo, targetDate.Format("2006-01-02"), timestamp)
	return timestamp
}

func streamChunksToNDJSONConcurrent(client *tenable.Client, exportUUID string, updatedAt int64, outputFile string) error {
	downloaded := make(map[int]bool)
	var expectedChunks []int
	timestamp := time.Now().UTC().Format(time.RFC3339)
	totalRecordsWritten := 0

	// Mutex for thread-safe operations
	var downloadedMutex sync.Mutex
	var writerMutex sync.Mutex

	// Open output file
	file, err := os.Create(outputFile)
	if err != nil {
		return fmt.Errorf("error creating output file: %w", err)
	}
	defer file.Close()

	writer := bufio.NewWriter(file)
	defer writer.Flush()

	fmt.Println("[*] Starting concurrent chunk download and processing...")

	for {
		// Get export status
		status, err := client.GetExportStatus(exportUUID, "assets")
		if err != nil {
			fmt.Printf("[!] Status fetch failed: %v. Retrying...\n", err)
			time.Sleep(tenable.RetryDelay)
			continue
		}

		// Get available chunks (already integers)
		chunks := status.ChunksAvailable

		fmt.Printf("[*] Job status: %s | Chunks available: %d\n", strings.ToUpper(status.Status), len(chunks))

		// Set expected chunks on first iteration
		if len(expectedChunks) == 0 && len(chunks) > 0 {
			expectedChunks = make([]int, len(chunks))
			copy(expectedChunks, chunks)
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
			fmt.Printf("[*] Downloading %d chunks concurrently...\n", len(chunksToDownload))

			// Create channels for concurrent processing
			chunkChan := make(chan int, len(chunksToDownload))
			resultChan := make(chan ChunkResult, len(chunksToDownload))

			// Start worker goroutines
			var wg sync.WaitGroup
			for i := 0; i < MaxConcurrentDownloads && i < len(chunksToDownload); i++ {
				wg.Add(1)
				go chunkDownloadWorker(client, exportUUID, chunkChan, resultChan, &wg)
			}

			// Send chunks to workers
			for _, chunkID := range chunksToDownload {
				chunkChan <- chunkID
			}
			close(chunkChan)

			// Wait for all workers to complete
			go func() {
				wg.Wait()
				close(resultChan)
			}()

			// Process results as they come in
			for result := range resultChan {
				if result.Error != nil {
					fmt.Printf("[!] Failed to download chunk %d: %v\n", result.ChunkID, result.Error)
					continue
				}

				// Filter assets by updated_at timestamp
				filteredAssets := filterAssetsByTimestamp(result.Assets, updatedAt)

				// Add metadata and write to file (thread-safe)
				writerMutex.Lock()
				for _, asset := range filteredAssets {
					asset.SourceTool = "tenable"
					asset.SourceType = "asset"
					asset.ExportUUID = exportUUID
					asset.Timestamp = timestamp

					jsonBytes, err := json.Marshal(asset)
					if err != nil {
						fmt.Printf("[!] Error marshaling asset: %v\n", err)
						continue
					}

					if _, err := writer.WriteString(string(jsonBytes) + "\n"); err != nil {
						writerMutex.Unlock()
						return fmt.Errorf("error writing to file: %w", err)
					}
					totalRecordsWritten++
				}
				writerMutex.Unlock()

				// Mark chunk as downloaded
				downloadedMutex.Lock()
				downloaded[result.ChunkID] = true
				downloadedMutex.Unlock()

				fmt.Printf("[→] Downloaded chunk %d | Filtered: %d | Total written: %d\n",
					result.ChunkID, len(filteredAssets), totalRecordsWritten)
			}
		}

		// Check if job is finished
		if status.Status == "FINISHED" {
			// Check if all chunks are downloaded
			sort.Ints(expectedChunks)
			downloadedSlice := make([]int, 0, len(downloaded))
			downloadedMutex.Lock()
			for chunkID := range downloaded {
				downloadedSlice = append(downloadedSlice, chunkID)
			}
			downloadedMutex.Unlock()
			sort.Ints(downloadedSlice)

			missing := findMissingChunks(expectedChunks, downloadedSlice)

			fmt.Printf("[DEBUG] Expected:   %v\n", expectedChunks)
			fmt.Printf("[DEBUG] Downloaded: %v\n", downloadedSlice)
			fmt.Printf("[DEBUG] Missing:    %v\n", missing)

			if len(missing) == 0 {
				fmt.Println("[✓] All chunks downloaded and written.")
				break
			}
		}

		time.Sleep(tenable.RetryDelay)
	}

	fmt.Printf("[✓] Export complete: %d records written to %s\n", totalRecordsWritten, outputFile)
	return nil
}

// chunkDownloadWorker downloads chunks concurrently
func chunkDownloadWorker(client *tenable.Client, exportUUID string, chunkChan <-chan int, resultChan chan<- ChunkResult, wg *sync.WaitGroup) {
	defer wg.Done()

	for chunkID := range chunkChan {
		assets, err := client.DownloadAssetChunk(exportUUID, chunkID)
		resultChan <- ChunkResult{
			ChunkID: chunkID,
			Assets:  assets,
			Error:   err,
		}
	}
}

func filterAssetsByTimestamp(assets []tenable.Asset, updatedAt int64) []tenable.Asset {
	var filtered []tenable.Asset

	for _, asset := range assets {
		if asset.UpdatedAt == "" {
			continue
		}

		// Parse the timestamp
		updatedTime, err := time.Parse(time.RFC3339, asset.UpdatedAt)
		if err != nil {
			fmt.Printf("[!] Skipping asset with bad updated_at: %v\n", err)
			continue
		}

		// Check if it meets the timestamp filter
		if updatedTime.Unix() >= updatedAt {
			filtered = append(filtered, asset)
		}
	}

	return filtered
}

func findMissingChunks(expected, downloaded []int) []int {
	downloadedSet := make(map[int]bool)
	for _, chunk := range downloaded {
		downloadedSet[chunk] = true
	}

	var missing []int
	for _, chunk := range expected {
		if !downloadedSet[chunk] {
			missing = append(missing, chunk)
		}
	}

	return missing
}
