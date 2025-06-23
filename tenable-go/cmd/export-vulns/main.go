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
	"sync"
	"time"

	"tenable-export/internal/tenable"

	"github.com/joho/godotenv"
)

// VulnChunkResult represents the result of downloading a vulnerability chunk
type VulnChunkResult struct {
	ChunkID int
	Vulns   []tenable.Vulnerability
	Error   error
}

const MaxConcurrentDownloads = 5 // Number of concurrent chunk downloads

func main() {
	// Parse command line arguments with multiple date options
	var since int64
	var daysAgo int
	var dateStr string

	flag.Int64Var(&since, "since", 0, "Start UNIX timestamp (e.g., 1704067200)")
	flag.IntVar(&daysAgo, "days_ago", 1, "Number of days ago to fetch data (default: 1 = yesterday)")
	flag.StringVar(&dateStr, "date", "", "Specific date in YYYY-MM-DD format (e.g., 2024-12-18)")
	flag.Parse()

	// Determine the timestamp to use
	timestamp := calculateTimestamp(since, daysAgo, dateStr)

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
	outFile := filepath.Join("data", fmt.Sprintf("tenable_vulns_%s.ndjson", dateStr))

	// Ensure data directory exists
	if err := os.MkdirAll("data", 0755); err != nil {
		log.Fatalf("[!] Could not create data directory: %v", err)
	}

	startTime := time.Now()

	// Start vulnerability export
	exportUUID, err := client.StartVulnExport(timestamp)
	if err != nil {
		log.Fatalf("[!] Failed to start vulnerability export: %v", err)
	}

	// Wait a bit for the export to initialize
	time.Sleep(10 * time.Second)

	// Wait for chunks to become available
	chunks, err := client.WaitForChunks(exportUUID, 10*time.Minute)
	if err != nil {
		log.Fatalf("[!] Failed to wait for chunks: %v", err)
	}

	// Download all chunks concurrently
	if err := downloadAllChunksConcurrent(client, exportUUID, chunks, outFile); err != nil {
		log.Fatalf("[!] Failed to download chunks: %v", err)
	}

	// Check file size and split if needed
	if err := checkAndSplitFile(outFile); err != nil {
		fmt.Printf("[!] Warning: Failed to check/split file: %v\n", err)
	}

	elapsed := time.Since(startTime)
	fmt.Printf("[⏱] Completed in %.2f seconds\n", elapsed.Seconds())
}

// calculateTimestamp determines which timestamp to use based on provided options
func calculateTimestamp(since int64, daysAgo int, dateStr string) int64 {
	// Priority: explicit timestamp > specific date > days ago > default (yesterday)
	if since != 0 {
		fmt.Printf("[*] Using explicit timestamp: %d (%s)\n",
			since, time.Unix(since, 0).UTC().Format("2006-01-02 15:04:05 UTC"))
		return since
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

func downloadAllChunksConcurrent(client *tenable.Client, exportUUID string, chunks []int, outFile string) error {
	totalWritten := 0
	timestamp := time.Now().UTC().Format(time.RFC3339)

	// Mutex for thread-safe file writing
	var writerMutex sync.Mutex
	var totalMutex sync.Mutex

	// Open output file
	file, err := os.Create(outFile)
	if err != nil {
		return fmt.Errorf("error creating output file: %w", err)
	}
	defer file.Close()

	writer := bufio.NewWriter(file)
	defer writer.Flush()

	// Sort chunks for consistent processing
	sort.Ints(chunks)

	fmt.Printf("[*] Downloading %d chunks concurrently...\n", len(chunks))

	// Create channels for concurrent processing
	chunkChan := make(chan int, len(chunks))
	resultChan := make(chan VulnChunkResult, len(chunks))

	// Start worker goroutines
	var wg sync.WaitGroup
	maxWorkers := MaxConcurrentDownloads
	if len(chunks) < maxWorkers {
		maxWorkers = len(chunks)
	}

	for i := 0; i < maxWorkers; i++ {
		wg.Add(1)
		go vulnChunkDownloadWorker(client, exportUUID, chunkChan, resultChan, &wg)
	}

	// Send chunks to workers
	for _, chunkID := range chunks {
		chunkChan <- chunkID
	}
	close(chunkChan)

	// Wait for all workers to complete
	go func() {
		wg.Wait()
		close(resultChan)
	}()

	// Process results as they come in
	processedChunks := 0
	for result := range resultChan {
		processedChunks++

		if result.Error != nil {
			fmt.Printf("\n[!] Failed to download chunk %d: %v\n", result.ChunkID, result.Error)
			return result.Error
		}

		// Add metadata and write to file (thread-safe)
		writerMutex.Lock()
		chunkWritten := 0
		for _, vuln := range result.Vulns {
			vuln.SourceTool = "tenable"
			vuln.SourceType = "vuln"
			vuln.ExportUUID = exportUUID
			vuln.Timestamp = timestamp

			jsonBytes, err := json.Marshal(vuln)
			if err != nil {
				fmt.Printf("[!] Error marshaling vulnerability: %v\n", err)
				continue
			}

			if _, err := writer.WriteString(string(jsonBytes) + "\n"); err != nil {
				writerMutex.Unlock()
				return fmt.Errorf("error writing to file: %w", err)
			}
			chunkWritten++
		}
		writerMutex.Unlock()

		// Update total count (thread-safe)
		totalMutex.Lock()
		totalWritten += chunkWritten
		totalMutex.Unlock()

		fmt.Printf("    → Chunk %d/%d (ID: %d) ✓ %d records | Total: %d\n",
			processedChunks, len(chunks), result.ChunkID, len(result.Vulns), totalWritten)
	}

	fmt.Printf("[✓] Saved %d records to %s\n", totalWritten, outFile)
	return nil
}

// vulnChunkDownloadWorker downloads vulnerability chunks concurrently
func vulnChunkDownloadWorker(client *tenable.Client, exportUUID string, chunkChan <-chan int, resultChan chan<- VulnChunkResult, wg *sync.WaitGroup) {
	defer wg.Done()

	for chunkID := range chunkChan {
		vulns, err := client.DownloadVulnChunk(exportUUID, chunkID)
		resultChan <- VulnChunkResult{
			ChunkID: chunkID,
			Vulns:   vulns,
			Error:   err,
		}
	}
}

func checkAndSplitFile(filename string) error {
	const maxSizeMB = 100
	const maxSizeBytes = maxSizeMB * 1024 * 1024

	// Get file info
	fileInfo, err := os.Stat(filename)
	if err != nil {
		return fmt.Errorf("error getting file info: %w", err)
	}

	fileSizeMB := float64(fileInfo.Size()) / (1024 * 1024)
	fmt.Printf("[*] File size: %.2f MB\n", fileSizeMB)

	if fileInfo.Size() > maxSizeBytes {
		fmt.Printf("[⚠️] File %s is %.2f MB. Splitting...\n", filename, fileSizeMB)

		// Generate prefix for split files
		ext := filepath.Ext(filename)
		prefix := filename[:len(filename)-len(ext)]

		return splitNDJSONFile(filename, prefix, maxSizeMB)
	}

	fmt.Printf("[✓] File size %.2f MB — no split needed.\n", fileSizeMB)
	return nil
}

func splitNDJSONFile(inputFile, outputPrefix string, maxMB int) error {
	maxBytes := int64(maxMB * 1024 * 1024)

	file, err := os.Open(inputFile)
	if err != nil {
		return fmt.Errorf("error opening input file: %w", err)
	}
	defer file.Close()

	// Use buffered reader instead of scanner for large lines
	reader := bufio.NewReader(file)
	part := 1
	var currentSize int64 = 0
	var outFile *os.File
	var outWriter *bufio.Writer

	openNewFile := func() error {
		if outFile != nil {
			outWriter.Flush()
			outFile.Close()
		}

		filename := fmt.Sprintf("%s_part%d.ndjson", outputPrefix, part)
		var err error
		outFile, err = os.Create(filename)
		if err != nil {
			return fmt.Errorf("error creating output file %s: %w", filename, err)
		}
		outWriter = bufio.NewWriter(outFile)
		currentSize = 0
		fmt.Printf("[→] Started: %s\n", filename)
		return nil
	}

	// Open first file
	if err := openNewFile(); err != nil {
		return err
	}
	defer func() {
		if outFile != nil {
			outWriter.Flush()
			outFile.Close()
		}
	}()

	for {
		line, err := reader.ReadString('\n')
		if err != nil {
			if err.Error() == "EOF" {
				// Write last line if it exists
				if len(line) > 0 {
					lineBytes := int64(len(line))
					if currentSize+lineBytes > maxBytes && currentSize > 0 {
						part++
						if err := openNewFile(); err != nil {
							return err
						}
					}
					if _, err := outWriter.WriteString(line); err != nil {
						return fmt.Errorf("error writing to output file: %w", err)
					}
				}
				break
			}
			return fmt.Errorf("error reading input file: %w", err)
		}

		lineBytes := int64(len(line))

		if currentSize+lineBytes > maxBytes && currentSize > 0 {
			part++
			if err := openNewFile(); err != nil {
				return err
			}
		}

		if _, err := outWriter.WriteString(line); err != nil {
			return fmt.Errorf("error writing to output file: %w", err)
		}
		currentSize += lineBytes
	}

	fmt.Printf("[✓] Split complete: %d file(s) under %d MB each.\n", part, maxMB)
	return nil
}
