package config

import (
	"fmt"
	"os"
	"strconv"
	"time"

	"github.com/joho/godotenv"
)

// Config holds all configuration for the ServiceNow to Snowflake extraction
type Config struct {
	ServiceNow ServiceNowConfig
	Snowflake  SnowflakeConfig
	Extraction ExtractionConfig
	Logging    LoggingConfig
}

// ServiceNowConfig contains ServiceNow API configuration
type ServiceNowConfig struct {
	Instance      string        // avalara.service-now.com
	BaseURL       string        // https://avalara.service-now.com
	Username      string        // API username
	Password      string        // API password
	ClientID      string        // OAuth client ID (if using OAuth)
	ClientSecret  string        // OAuth client secret (if using OAuth)
	OAuthToken    string        // OAuth token (if using OAuth)
	Timeout       time.Duration // API timeout
	PageSize      int           // Records per API call
	MaxRetries    int           // Max retry attempts
	TableName     string        // Source table (e.g., cmdb_ci_computer)
}

// SnowflakeConfig contains Snowflake connection configuration
type SnowflakeConfig struct {
	Account       string        // AVALARA-AVALARA_AWS_US_WEST_2
	User          string        // Your Snowflake user email
	Password      string        // Password (if using password auth)
	Authenticator string        // externalbrowser or snowflake
	Role          string        // PUBLIC
	Warehouse     string        // SECURITYENG_MAIN_COR_XS_WH
	Database      string        // SECDATA_DEV
	Schema        string        // RAW
	TableName     string        // SERVICENOW_CMDB_CI_COMPUTER_RAW
	Timeout       time.Duration // Connection timeout
	MaxRetries    int           // Max retry attempts
}

// ExtractionConfig contains extraction settings
type ExtractionConfig struct {
	Mode              string    // full or incremental
	LastExtraction    time.Time // Last extraction timestamp
	DataDir           string    // ./data
	WorkerPoolSize    int       // Number of concurrent workers
	BatchSize         int       // Batch size for Snowflake inserts
	EnableCompression bool      // Enable data compression
	FailOnError       bool      // Fail fast on errors
	MaxErrors         int       // Maximum errors before stopping
	RetryDelay        int       // Retry delay in seconds
}

// LoggingConfig contains logging configuration
type LoggingConfig struct {
	Level      string // info, debug, warn, error
	Format     string // json or text
	OutputPath string // Log file path
}

// Load reads configuration from environment variables
func Load() (*Config, error) {
	// Load .env file if it exists
	if err := godotenv.Load(); err != nil {
		fmt.Println("[WARN] Could not load .env file, using environment variables")
	}

	config := &Config{
		ServiceNow: ServiceNowConfig{
			Instance:     getEnv("SERVICENOW_INSTANCE", "avalara.service-now.com"),
			BaseURL:      getEnv("SERVICENOW_BASE_URL", "https://avalara.service-now.com"),
			Username:     os.Getenv("SERVICENOW_USERNAME"),
			Password:     os.Getenv("SERVICENOW_PASSWORD"),
			ClientID:     os.Getenv("SERVICENOW_CLIENT_ID"),
			ClientSecret: os.Getenv("SERVICENOW_CLIENT_SECRET"),
			OAuthToken:   os.Getenv("SERVICENOW_OAUTH_TOKEN"),
			Timeout:      parseDuration(getEnv("SERVICENOW_TIMEOUT", "30s")),
			PageSize:     parseInt(getEnv("SERVICENOW_PAGE_SIZE", "10000")),
			MaxRetries:   parseInt(getEnv("SERVICENOW_MAX_RETRIES", "3")),
			TableName:    getEnv("SERVICENOW_TABLE_NAME", "cmdb_ci_computer"),
		},
		Snowflake: SnowflakeConfig{
			Account:       os.Getenv("SNOWFLAKE_ACCOUNT"),
			User:          os.Getenv("SNOWFLAKE_USER"),
			Password:      os.Getenv("SNOWFLAKE_PASSWORD"),
			Authenticator: getEnv("SNOWFLAKE_AUTHENTICATOR", "externalbrowser"),
			Role:          getEnv("SNOWFLAKE_ROLE", "PUBLIC"),
			Warehouse:     os.Getenv("SNOWFLAKE_WAREHOUSE"),
			Database:      os.Getenv("SNOWFLAKE_DATABASE"),
			Schema:        os.Getenv("SNOWFLAKE_SCHEMA"),
			TableName:     getEnv("SNOWFLAKE_TABLE_NAME", "SERVICENOW_CMDB_CI_COMPUTER_RAW"),
			Timeout:       parseDuration(getEnv("SNOWFLAKE_TIMEOUT", "30s")),
			MaxRetries:    parseInt(getEnv("SNOWFLAKE_MAX_RETRIES", "3")),
		},
		Extraction: ExtractionConfig{
			Mode:              getEnv("EXTRACTION_MODE", "full"),
			DataDir:           getEnv("DATA_DIR", "./data"),
			WorkerPoolSize:    parseInt(getEnv("WORKER_POOL_SIZE", "5")),
			BatchSize:         parseInt(getEnv("SNOWFLAKE_BATCH_SIZE", "1000")),
			EnableCompression: parseBool(getEnv("ENABLE_COMPRESSION", "true")),
			FailOnError:       parseBool(getEnv("FAIL_ON_ERROR", "false")),
			MaxErrors:         parseInt(getEnv("MAX_ERRORS", "100")),
			RetryDelay:        parseInt(getEnv("RETRY_DELAY_SECONDS", "5")),
		},
		Logging: LoggingConfig{
			Level:      getEnv("LOG_LEVEL", "info"),
			Format:     getEnv("LOG_FORMAT", "json"),
			OutputPath: getEnv("LOG_OUTPUT_PATH", ""),
		},
	}

	// Validate required fields
	if err := config.Validate(); err != nil {
		return nil, err
	}

	return config, nil
}

// Validate checks if all required configuration is present
func (c *Config) Validate() error {
	// Validate ServiceNow config
	if c.ServiceNow.Username == "" && c.ServiceNow.OAuthToken == "" {
		return fmt.Errorf("SERVICENOW_USERNAME or SERVICENOW_OAUTH_TOKEN is required")
	}
	if c.ServiceNow.Username != "" && c.ServiceNow.Password == "" {
		return fmt.Errorf("SERVICENOW_PASSWORD is required when using username authentication")
	}

	// Validate Snowflake config
	if c.Snowflake.Account == "" {
		return fmt.Errorf("SNOWFLAKE_ACCOUNT is required")
	}
	if c.Snowflake.User == "" {
		return fmt.Errorf("SNOWFLAKE_USER is required")
	}
	if c.Snowflake.Warehouse == "" {
		return fmt.Errorf("SNOWFLAKE_WAREHOUSE is required")
	}
	if c.Snowflake.Database == "" {
		return fmt.Errorf("SNOWFLAKE_DATABASE is required")
	}
	if c.Snowflake.Schema == "" {
		return fmt.Errorf("SNOWFLAKE_SCHEMA is required")
	}

	return nil
}

// Helper functions
func getEnv(key, defaultValue string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return defaultValue
}

func parseInt(value string) int {
	if i, err := strconv.Atoi(value); err == nil {
		return i
	}
	return 0
}

func parseBool(value string) bool {
	if b, err := strconv.ParseBool(value); err == nil {
		return b
	}
	return false
}

func parseDuration(value string) time.Duration {
	if d, err := time.ParseDuration(value); err == nil {
		return d
	}
	return 30 * time.Second
}
