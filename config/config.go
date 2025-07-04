package config

import (
	"fmt"
	"os"
	"strconv"
	"time"

	"github.com/spf13/viper"
)

// Config represents the application configuration
type Config struct {
	Tenable   TenableConfig   `mapstructure:"tenable"`
	Snowflake SnowflakeConfig `mapstructure:"snowflake"`
	Server    ServerConfig    `mapstructure:"server"`
	Logging   LoggingConfig   `mapstructure:"logging"`
}

// TenableConfig represents Tenable API configuration
type TenableConfig struct {
	AccessKey string        `mapstructure:"access_key"`
	SecretKey string        `mapstructure:"secret_key"`
	BaseURL   string        `mapstructure:"base_url"`
	Timeout   time.Duration `mapstructure:"timeout"`
	ChunkSize int           `mapstructure:"chunk_size"`
}

// SnowflakeConfig represents Snowflake configuration
type SnowflakeConfig struct {
	Account    string        `mapstructure:"account"`
	User       string        `mapstructure:"user"`
	Role       string        `mapstructure:"role"`
	Warehouse  string        `mapstructure:"warehouse"`
	Database   string        `mapstructure:"database"`
	Schema     string        `mapstructure:"schema"`
	PrivateKey string        `mapstructure:"private_key"`
	Passphrase string        `mapstructure:"passphrase"`
	Timeout    time.Duration `mapstructure:"timeout"`
}

// ServerConfig represents server configuration
type ServerConfig struct {
	Port         string        `mapstructure:"port"`
	ReadTimeout  time.Duration `mapstructure:"read_timeout"`
	WriteTimeout time.Duration `mapstructure:"write_timeout"`
	IdleTimeout  time.Duration `mapstructure:"idle_timeout"`
}

// LoggingConfig represents logging configuration
type LoggingConfig struct {
	Level      string `mapstructure:"level"`
	Format     string `mapstructure:"format"`
	OutputPath string `mapstructure:"output_path"`
}

// Load loads configuration from environment variables and config files
func Load() (*Config, error) {
	// Set up Viper
	viper.SetConfigName("config")
	viper.SetConfigType("yaml")
	viper.AddConfigPath(".")
	viper.AddConfigPath("./config")
	viper.AddConfigPath("/etc/tenable/")

	// Set environment variable prefix
	viper.SetEnvPrefix("TENABLE")
	viper.AutomaticEnv()

	// Bind environment variables
	bindEnvVars()

	// Set defaults
	setDefaults()

	// Read config file (optional)
	if err := viper.ReadInConfig(); err != nil {
		if _, ok := err.(viper.ConfigFileNotFoundError); !ok {
			return nil, fmt.Errorf("failed to read config file: %w", err)
		}
	}

	// Create config struct
	var cfg Config
	if err := viper.Unmarshal(&cfg); err != nil {
		return nil, fmt.Errorf("failed to unmarshal config: %w", err)
	}

	// Validate configuration
	if err := cfg.validate(); err != nil {
		return nil, fmt.Errorf("configuration validation failed: %w", err)
	}

	return &cfg, nil
}

// bindEnvVars binds environment variables to Viper
func bindEnvVars() {
	// Tenable configuration
	viper.BindEnv("tenable.access_key", "TENABLE_ACCESS_KEY")
	viper.BindEnv("tenable.secret_key", "TENABLE_SECRET_KEY")
	viper.BindEnv("tenable.base_url", "TENABLE_BASE_URL")
	viper.BindEnv("tenable.timeout", "TENABLE_TIMEOUT")
	viper.BindEnv("tenable.chunk_size", "TENABLE_CHUNK_SIZE")

	// Snowflake configuration
	viper.BindEnv("snowflake.account", "SNOWFLAKE_ACCOUNT")
	viper.BindEnv("snowflake.user", "SNOWFLAKE_USER")
	viper.BindEnv("snowflake.role", "SNOWFLAKE_ROLE")
	viper.BindEnv("snowflake.warehouse", "SNOWFLAKE_WAREHOUSE")
	viper.BindEnv("snowflake.database", "SNOWFLAKE_DATABASE")
	viper.BindEnv("snowflake.schema", "SNOWFLAKE_SCHEMA")
	viper.BindEnv("snowflake.private_key", "SNOWFLAKE_PRIVATE_KEY")
	viper.BindEnv("snowflake.passphrase", "SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
	viper.BindEnv("snowflake.timeout", "SNOWFLAKE_TIMEOUT")

	// Server configuration
	viper.BindEnv("server.port", "SERVER_PORT")
	viper.BindEnv("server.read_timeout", "SERVER_READ_TIMEOUT")
	viper.BindEnv("server.write_timeout", "SERVER_WRITE_TIMEOUT")
	viper.BindEnv("server.idle_timeout", "SERVER_IDLE_TIMEOUT")

	// Logging configuration
	viper.BindEnv("logging.level", "LOG_LEVEL")
	viper.BindEnv("logging.format", "LOG_FORMAT")
	viper.BindEnv("logging.output_path", "LOG_OUTPUT_PATH")
}

// setDefaults sets default configuration values
func setDefaults() {
	// Tenable defaults
	viper.SetDefault("tenable.base_url", "https://cloud.tenable.com")
	viper.SetDefault("tenable.timeout", "30s")
	viper.SetDefault("tenable.chunk_size", 1000)

	// Snowflake defaults
	viper.SetDefault("snowflake.timeout", "30s")

	// Server defaults
	viper.SetDefault("server.port", "8080")
	viper.SetDefault("server.read_timeout", "30s")
	viper.SetDefault("server.write_timeout", "30s")
	viper.SetDefault("server.idle_timeout", "60s")

	// Logging defaults
	viper.SetDefault("logging.level", "info")
	viper.SetDefault("logging.format", "json")
}

// validate validates the configuration
func (c *Config) validate() error {
	// Validate Tenable configuration
	if c.Tenable.AccessKey == "" {
		return fmt.Errorf("TENABLE_ACCESS_KEY is required")
	}
	if c.Tenable.SecretKey == "" {
		return fmt.Errorf("TENABLE_SECRET_KEY is required")
	}

	// Validate Snowflake configuration (optional for local testing)
	// Commented out for API testing - uncomment when Snowflake integration is needed
	/*
		if c.Snowflake.Account == "" {
			return fmt.Errorf("SNOWFLAKE_ACCOUNT is required")
		}
		if c.Snowflake.User == "" {
			return fmt.Errorf("SNOWFLAKE_USER is required")
		}
		if c.Snowflake.PrivateKey == "" {
			return fmt.Errorf("SNOWFLAKE_PRIVATE_KEY is required")
		}
	*/

	return nil
}

// GetEnv gets an environment variable with a default value
func GetEnv(key, defaultValue string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return defaultValue
}

// GetIntEnv gets an integer environment variable with a default value
func GetIntEnv(key string, defaultValue int) int {
	if value := os.Getenv(key); value != "" {
		if intValue, err := strconv.Atoi(value); err == nil {
			return intValue
		}
	}
	return defaultValue
}

// GetDurationEnv gets a duration environment variable with a default value
func GetDurationEnv(key string, defaultValue time.Duration) time.Duration {
	if value := os.Getenv(key); value != "" {
		if duration, err := time.ParseDuration(value); err == nil {
			return duration
		}
	}
	return defaultValue
}
