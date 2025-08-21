# Tenable Data Ingestion Service (MVC Model)

This service follows the Avalara Security MVC model for vulnerability management ingestion pipelines. It provides high-performance data extraction from Tenable.io with proper separation of concerns and compliance with RELE/SRE requirements.

## 🏗️ Project Structure (MVC + Service-Oriented)

```
/tenable/
  |- model/         # Go structs, JSON schemas, output formatting
  |- service/       # Business logic, transformation, batching, aggregation
  |- dao/           # External integrations: APIs, Snowflake CLI, GitLab jobs
  |- config/        # Viper-based config loader, env support
  |- utils/         # Shared helper functions (logging, retry, marshalling)
  |- main.go        # Application entry point
  |- go.mod / sum   # Dependency definitions
  |- Dockerfile     # For CIP container deployment
```

## 🔁 Component Responsibilities

| Layer | Role |
|-------|------|
| `main.go` | Loads config, initiates service, defines control flow |
| `service/` | Implements core logic: data batching, JSON marshaling, retry handling |
| `dao/` | External interactions: tool APIs, Snowflake CLI calls, GitLab artifacts |
| `model/` | Struct definitions for API responses and internal data formats |
| `config/` | Load config via Viper; sensitive values must come from environment |
| `utils/` | Common methods for splitting batches, marshaling, logging, timestamp formatting |

## 🚀 Quick Start

### Prerequisites

- Go 1.21 or higher
- Tenable.io API credentials
- Snowflake credentials (for data ingestion)

### Local Development

1. **Set up environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your actual credentials
   ```

2. **Install dependencies**:
   ```bash
   go mod tidy
   ```

3. **Run the service**:
   ```bash
   # Export assets from yesterday
   go run main.go -type=assets -days_ago=1

   # Export vulnerabilities from specific date
   go run main.go -type=vulnerabilities -date=2024-12-18

   # Export with custom batch size
   go run main.go -type=assets -batch_size=500 -verbose

   # Export assets including terminated ones
   go run main.go -type=assets -include_terminated=true -verbose

   # Export only managed assets (NOTE: Currently disabled due to API limitations)
   # go run main.go -type=assets -managed_only=true -verbose

   # Export managed assets (excluding terminated) (NOTE: Currently disabled due to API limitations)
   # go run main.go -type=assets -managed_only=true -include_terminated=false -verbose

   # Export all assets (including terminated) from specific date
   go run main.go -type=assets -date=2024-12-18 -include_terminated=true -verbose
   ```

### Command Line Options

- `-type`: Export type (`assets` or `vulnerabilities`)
- `-days_ago`: Number of days ago to fetch data (default: 1)
- `-date`: Specific date in YYYY-MM-DD format
- `-updated_at`: Start UNIX timestamp
- `-all`: Extract ALL data without date filtering
- `-include_terminated`: Include terminated assets (default: false, excludes terminated assets)
- `-managed_only`: Extract only managed assets (NOTE: Currently disabled due to API filter limitations)
- `-output`: Output directory (default: `data`)
- `-batch_size`: Batch size for processing (default: 1000)
- `-verbose`: Enable verbose logging

## 🔧 Configuration

The service uses Viper for configuration management with the following sources:

1. **Environment Variables** (recommended for production)
2. **Configuration files** (`config.yaml`)
3. **Default values**

### Required Environment Variables

```bash
# Tenable API Configuration
TENABLE_ACCESS_KEY=your_access_key
TENABLE_SECRET_KEY=your_secret_key
TENABLE_BASE_URL=https://cloud.tenable.com

# Snowflake Configuration (for data ingestion)
SNOWFLAKE_ACCOUNT=your_account
SNOWFLAKE_USER=your_user
SNOWFLAKE_ROLE=your_role
SNOWFLAKE_WAREHOUSE=your_warehouse
SNOWFLAKE_DATABASE=your_database
SNOWFLAKE_SCHEMA=your_schema
SNOWFLAKE_PRIVATE_KEY=your_private_key
SNOWFLAKE_PRIVATE_KEY_PASSPHRASE=your_passphrase
```

## 🧪 Testing

### Unit Tests

```bash
# Run all tests
go test ./...

# Run with coverage
go test -cover ./...

# Run specific test
go test -v ./tests -run TestConfigurationValidation
```

### Integration Tests

```bash
# Run integration tests (requires valid credentials)
INTEGRATION_TEST=true go test -v ./tests -run TestTenableIntegration
```

### Benchmark Tests

```bash
# Run benchmark tests
BENCHMARK_TEST=true go test -bench=. ./tests
```

## 🐳 Docker Deployment

### Build Image

```bash
docker build -t tenable-ingestion .
```

### Run Container

```bash
docker run -d \
  --name tenable-ingestion \
  -p 8080:8080 \
  -e TENABLE_ACCESS_KEY=your_key \
  -e TENABLE_SECRET_KEY=your_secret \
  tenable-ingestion
```

## 📊 Performance Features

- **Concurrent Processing**: 5 concurrent downloads for optimal performance
- **Batching**: Configurable batch sizes for memory efficiency
- **File Splitting**: Automatic splitting of large files (>100MB)
- **Rate Limiting**: Built-in API rate limiting and retry logic
- **Memory Management**: Efficient memory usage for large datasets

## 🔒 Security Features

- **No Hardcoded Credentials**: All secrets via environment variables
- **Private Key Authentication**: Secure Snowflake authentication
- **Non-root Container**: Docker container runs as non-root user
- **Input Validation**: Comprehensive input validation and sanitization
- **Audit Logging**: Detailed logging for compliance and debugging

## 📈 Data Flow

1. **Configuration Loading**: Viper loads config from environment/files
2. **Service Initialization**: Business logic service with DAO injection
3. **Export Request**: DAO makes authenticated API calls to Tenable
4. **Chunk Processing**: Concurrent download and processing of data chunks
5. **Data Transformation**: Business logic applies transformations and metadata
6. **File Output**: NDJSON files with proper formatting and splitting
7. **Snowflake Integration**: Optional data ingestion to Snowflake

## 🚀 GitLab CI/CD Integration

The service is designed to integrate with GitLab CI/CD pipelines:

- **Environment Variables**: All secrets managed via GitLab variables
- **Artifact Management**: Generated files can be uploaded as artifacts
- **Snowflake CLI**: Integration with Snowflake CLI for data ingestion
- **Health Checks**: Built-in health check endpoints for monitoring

### Pipeline Control

The pipeline provides three different extraction jobs:

1. **`extract_tenable_data`** (default): Extracts both assets and vulnerabilities
2. **`extract_assets_only`** (manual): Extracts only asset data
3. **`extract_vulnerabilities_only`** (manual): Extracts only vulnerability data

#### Environment Variable Control

You can control what gets extracted by setting these environment variables:

```bash
# Extract only assets
EXTRACT_ASSETS=true
EXTRACT_VULNERABILITIES=false

# Extract only vulnerabilities  
EXTRACT_ASSETS=false
EXTRACT_VULNERABILITIES=true

# Extract both (default)
EXTRACT_ASSETS=true
EXTRACT_VULNERABILITIES=true
```

#### Command Line Control

For local development, you can run specific types:

```bash
# Extract only assets
go run main.go -type=assets -days_ago=1

# Extract only vulnerabilities
go run main.go -type=vulnerabilities -days_ago=1
```

#### Pipeline Variable Control

In GitLab CI, you can override extraction behavior:

```yaml
variables:
  EXTRACT_ASSETS: "true"
  EXTRACT_VULNERABILITIES: "false"
```

## 📋 RELE Compliance Checklist

- ✅ Unit tests for all service and DAO layers
- ✅ Integration tests with actual API calls
- ✅ Test coverage >70%
- ✅ All secrets via environment variables (no hardcoded values)
- ✅ Code linting and formatting
- ✅ Docker container with health checks
- ✅ Comprehensive error handling and logging
- ✅ Graceful shutdown and signal handling

## 🔧 Development Guidelines

### Code Style

- Use Go structs with `json:"field_name"` tags for API responses
- Implement batching logic with configurable batch sizes
- Handle all external calls in DAO layer
- Push errors back up the stack to main
- Use tool-agnostic reusable utilities

### Error Handling

- Don't suppress errors silently
- Provide meaningful error messages
- Implement retry logic for transient failures
- Log errors with appropriate context

### Testing

- Define interfaces for external dependencies
- Use mocks for unit testing
- Implement integration tests for API calls
- Add benchmark tests for performance validation

## 📚 Documentation

- [Avalara Security MVC Guidelines](./docs/MVC_GUIDELINES.md)
- [RELE Compliance Requirements](./docs/RELE_COMPLIANCE.md)
- [Snowflake Integration Guide](./docs/SNOWFLAKE_INTEGRATION.md)
- [API Documentation](./docs/API.md) 