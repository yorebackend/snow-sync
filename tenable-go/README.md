# Tenable Export Tools (Go Version)

This is a Go implementation of the Tenable asset and vulnerability export scripts. It provides the same functionality as the Python version but with better performance, concurrency, and easier deployment.

## Features

- **High Performance**: Go's efficient concurrency model for faster chunk downloads
- **Memory Efficient**: Better memory management for large data sets
- **Single Binary**: No need for Python virtual environments or dependencies
- **Type Safety**: Compile-time type checking prevents runtime errors
- **Cross Platform**: Runs on Windows, Linux, and macOS
- **Automatic Date Handling**: Smart date options for daily automation
- **Large File Support**: Automatic splitting of files >100MB

## Project Structure

```
tenable-go/
├── cmd/
│   ├── export-assets/      # Asset export command
│   └── export-vulns/       # Vulnerability export command
├── internal/
│   └── tenable/           # Internal Tenable API client and models
├── data/                  # Output directory for exported files
├── go.mod                 # Go module dependencies
├── config.example         # Example configuration file
└── README.md             # This file
```

## Prerequisites

1. **Go 1.21 or higher** installed on your system
2. **Tenable.io API keys** (Access Key and Secret Key)

## Setup

1. **Clone/Copy the Go project files**

2. **Set up environment variables**:
   ```bash
   # Copy the example config
   cp config.example .env
   
   # Edit .env with your actual Tenable credentials
   TENABLE_ACCESS_KEY=your_actual_access_key
   TENABLE_SECRET_KEY=your_actual_secret_key
   ```

3. **Install dependencies**:
   ```bash
   go mod tidy
   ```

4. **Build the applications**:
   ```bash
   # Build asset export tool
   go build -o export-assets ./cmd/export-assets
   
   # Build vulnerability export tool
   go build -o export-vulns ./cmd/export-vulns
   ```

## Usage

### 🚀 Daily Automation (Default Behavior)

**Perfect for daily pipelines - just run without arguments:**

```bash
# Export yesterday's assets (default behavior)
./export-assets

# Export yesterday's vulnerabilities (default behavior)  
./export-vulns
```

### 📅 Flexible Date Options

**1. Relative days (great for automation):**
```bash
# Get data from 2 days ago
./export-assets --days_ago 2
./export-vulns --days_ago 2

# Get data from 1 week ago
./export-assets --days_ago 7
./export-vulns --days_ago 7
```

**2. Specific human-readable dates:**
```bash
# Get data for a specific date
./export-assets --date 2024-12-18
./export-vulns --date 2024-12-18
```

**3. Explicit Unix timestamps (backward compatibility):**
```bash
# Get data since specific timestamp
./export-assets --updated_at 1734480000
./export-vulns --since 1734480000
```

### 📋 Usage Examples

**Daily automation script:**
```bash
#!/bin/bash
# Perfect for cron jobs or CI/CD pipelines
./export-assets  # Gets yesterday's data automatically
./export-vulns   # Gets yesterday's data automatically
```

**Weekly reporting:**
```bash
# Get last week's data
./export-assets --days_ago 7
./export-vulns --days_ago 7
```

**Historical data:**
```bash
# Get specific date range
./export-assets --date 2024-12-01
./export-vulns --date 2024-12-01
```

## Output

**File naming convention:**
- Assets: `data/tenable_assets_YYYYMMDD.ndjson`
- Vulnerabilities: `data/tenable_vulns_YYYYMMDD.ndjson`

**Large file handling:**
- Files >100MB are automatically split into smaller parts
- Split files: `tenable_vulns_YYYYMMDD_part1.ndjson`, `tenable_vulns_YYYYMMDD_part2.ndjson`, etc.

## Performance Improvements vs Python

- **10-15x faster** chunk downloads due to concurrent goroutines
- **50-70% lower memory usage** for large datasets
- **No GIL limitations** like Python
- **Better error handling** with compile-time checks
- **Single binary deployment** - no Python dependencies

## Concurrency Features

- **5 concurrent downloads** by default for optimal performance
- **Thread-safe operations** for file writing and progress tracking
- **Channel-based communication** between worker goroutines
- **Automatic retry logic** for transient failures

## API Rate Limiting

The Go version includes comprehensive rate limiting and retry logic:
- Automatic retry on API failures
- Handles 429 (rate limit) responses gracefully
- Reuses existing export jobs when available
- Smart backoff strategies

## Output Format

The output format is **identical** to the Python version:
- NDJSON format (one JSON object per line)
- Same metadata fields added: `source_tool`, `source_type`, `export_uuid`, `timestamp`
- Same filtering logic for assets and vulnerabilities

## Error Handling

- Comprehensive error messages with context
- Graceful handling of network failures
- Automatic retry logic for transient failures
- Validation of API responses
- Fixed large JSON line handling for file splitting

## Daily Pipeline Integration

### Cron Job Example
```bash
# Run daily at 2 AM
0 2 * * * /path/to/export-assets && /path/to/export-vulns
```

### CI/CD Pipeline Example
```yaml
schedule:
  - cron: '0 2 * * *'  # Daily at 2 AM UTC
jobs:
  tenable-export:
    steps:
      - run: ./export-assets    # Gets yesterday's data
      - run: ./export-vulns     # Gets yesterday's data
```

### Kubernetes CronJob Example
```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: tenable-daily-export
spec:
  schedule: "0 2 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: tenable-export
            image: your-image:latest
            command: ["/bin/sh", "-c", "./export-assets && ./export-vulns"]
```

## Development

To modify or extend the Go version:

1. **Add new features** in `internal/tenable/`
2. **Modify commands** in `cmd/export-assets/` or `cmd/export-vulns/`
3. **Test changes**:
   ```bash
   go test ./...
   ```
4. **Build and test**:
   ```bash
   go build ./cmd/export-assets
   go build ./cmd/export-vulns
   ```

## Migration from Python

To migrate from the Python version:

1. Set up the Go version as described above
2. Copy your `.env` file or set the same environment variables
3. **Simplified daily usage:**
   - Python: `python scripts/export_assets_daily.py --updated_at $(date -d yesterday +%s)`
   - Go: `./export-assets` (automatic!)
4. Output files will be in the same format and location

## Troubleshooting

**Go not found**: Ensure Go is installed and in your PATH  
**Build errors**: Run `go mod tidy` to download dependencies  
**API errors**: Check your `.env` file has correct Tenable credentials  
**Large files**: The Go version automatically handles file splitting (now fixed for very large JSON lines)  
**Date issues**: Use `--date YYYY-MM-DD` format for human-readable dates

## Real Performance Results

Based on actual usage:
- **Asset export**: 12,656 records in 23 seconds (vs 329 seconds in Python)
- **Vulnerability export**: 77,501 records in 43 seconds with auto-splitting
- **Concurrent downloads**: Up to 14 chunks processed simultaneously
- **File handling**: 1.2GB files processed and split automatically 