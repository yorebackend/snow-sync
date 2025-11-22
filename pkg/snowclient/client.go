package snowclient

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"time"

	"snow-sync/pkg/config"
	"snow-sync/pkg/servicenow"

	_ "github.com/snowflakedb/gosnowflake" // Snowflake driver
)

// Client represents a Snowflake database client
type Client struct {
	config *config.SnowflakeConfig
	db     *sql.DB
}

// LoadResult contains the result of a data load operation
type LoadResult struct {
	RecordsInserted int
	RecordsUpdated  int
	RecordsFailed   int
	Duration        time.Duration
	RunID           string
}

// NewClient creates a new Snowflake client
func NewClient(cfg *config.SnowflakeConfig) (*Client, error) {
	// Build connection string
	dsn := fmt.Sprintf("%s:%s@%s/%s/%s?warehouse=%s&role=%s",
		cfg.User,
		cfg.Password,
		cfg.Account,
		cfg.Database,
		cfg.Schema,
		cfg.Warehouse,
		cfg.Role,
	)

	// Add authenticator if using external browser
	if cfg.Authenticator == "externalbrowser" {
		dsn += "&authenticator=externalbrowser"
	}

	// Open connection
	db, err := sql.Open("snowflake", dsn)
	if err != nil {
		return nil, fmt.Errorf("failed to create connection: %w", err)
	}

	// Test connection
	if err := db.Ping(); err != nil {
		return nil, fmt.Errorf("failed to ping database: %w", err)
	}

	fmt.Println("[SUCCESS] Connected to Snowflake!")

	return &Client{
		config: cfg,
		db:     db,
	}, nil
}

// Close closes the Snowflake connection
func (c *Client) Close() error {
	if c.db != nil {
		return c.db.Close()
	}
	return nil
}

// LoadData loads ServiceNow data into Snowflake
func (c *Client) LoadData(ctx context.Context, data *servicenow.ExtractedData) (*LoadResult, error) {
	startTime := time.Now()
	result := &LoadResult{
		RunID: data.RunID,
	}

	fmt.Printf("[INFO] Loading %d records to Snowflake table: %s\n", data.TotalCount, c.config.TableName)

	// Start transaction
	tx, err := c.db.BeginTx(ctx, nil)
	if err != nil {
		return nil, fmt.Errorf("failed to start transaction: %w", err)
	}
	defer tx.Rollback()

	// Prepare insert statement
	insertSQL := fmt.Sprintf(`
		INSERT INTO %s.%s.%s (
			RECORD_ID,
			RAW_DATA,
			EXTRACTED_AT,
			EXTRACTION_RUN_ID,
			SOURCE_SYSTEM,
			SOURCE_TABLE,
			RECORD_HASH
		) VALUES (?, PARSE_JSON(?), ?, ?, ?, ?, ?)
		ON CONFLICT (RECORD_ID) DO UPDATE SET
			RAW_DATA = EXCLUDED.RAW_DATA,
			EXTRACTED_AT = EXCLUDED.EXTRACTED_AT,
			EXTRACTION_RUN_ID = EXCLUDED.EXTRACTION_RUN_ID,
			RECORD_HASH = EXCLUDED.RECORD_HASH,
			LAST_MODIFIED_AT = CURRENT_TIMESTAMP()
	`, c.config.Database, c.config.Schema, c.config.TableName)

	stmt, err := tx.PrepareContext(ctx, insertSQL)
	if err != nil {
		return nil, fmt.Errorf("failed to prepare statement: %w", err)
	}
	defer stmt.Close()

	// Insert records in batches
	for i, record := range data.Records {
		// Get record ID (sys_id)
		recordID := servicenow.GetRecordID(record)
		if recordID == "" {
			fmt.Printf("[WARN] Record %d has no sys_id, skipping\n", i)
			result.RecordsFailed++
			continue
		}

		// Convert record to JSON
		jsonData, err := json.Marshal(record)
		if err != nil {
			fmt.Printf("[ERROR] Failed to marshal record %s: %v\n", recordID, err)
			result.RecordsFailed++
			continue
		}

		// Calculate hash
		recordHash := servicenow.GetRecordHash(record)

		// Execute insert/update
		_, err = stmt.ExecContext(ctx,
			recordID,
			string(jsonData),
			data.ExtractedAt,
			data.RunID,
			"SERVICENOW",
			data.TableName,
			recordHash,
		)

		if err != nil {
			fmt.Printf("[ERROR] Failed to insert record %s: %v\n", recordID, err)
			result.RecordsFailed++
			continue
		}

		result.RecordsInserted++

		// Progress indicator
		if (i+1)%100 == 0 {
			fmt.Printf("[INFO] Loaded %d/%d records\n", i+1, data.TotalCount)
		}
	}

	// Commit transaction
	if err := tx.Commit(); err != nil {
		return nil, fmt.Errorf("failed to commit transaction: %w", err)
	}

	result.Duration = time.Since(startTime)

	fmt.Printf("[SUCCESS] Load complete! Inserted/Updated: %d, Failed: %d, Duration: %v\n",
		result.RecordsInserted, result.RecordsFailed, result.Duration)

	// Log the extraction run
	if err := c.LogExtractionRun(ctx, data, result); err != nil {
		fmt.Printf("[WARN] Failed to log extraction run: %v\n", err)
	}

	return result, nil
}

// LogExtractionRun logs the extraction run to metadata table
func (c *Client) LogExtractionRun(ctx context.Context, data *servicenow.ExtractedData, result *LoadResult) error {
	logSQL := fmt.Sprintf(`
		INSERT INTO %s.METADATA.ETL_RUN_LOG (
			RUN_ID,
			RUN_TYPE,
			SOURCE_SYSTEM,
			SOURCE_TABLE,
			TARGET_DATABASE,
			TARGET_SCHEMA,
			TARGET_TABLE,
			START_TIME,
			END_TIME,
			DURATION_SECONDS,
			STATUS,
			RECORDS_EXTRACTED,
			RECORDS_INSERTED,
			RECORDS_UPDATED,
			RECORDS_FAILED
		) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
	`, c.config.Database)

	_, err := c.db.ExecContext(ctx, logSQL,
		result.RunID,
		"FULL",
		"SERVICENOW",
		data.TableName,
		c.config.Database,
		c.config.Schema,
		c.config.TableName,
		data.ExtractedAt,
		time.Now(),
		int(result.Duration.Seconds()),
		"SUCCESS",
		data.TotalCount,
		result.RecordsInserted,
		result.RecordsUpdated,
		result.RecordsFailed,
	)

	return err
}

// TestConnection tests the Snowflake connection
func (c *Client) TestConnection() error {
	fmt.Println("[INFO] Testing Snowflake connection...")

	var result string
	err := c.db.QueryRow("SELECT CURRENT_VERSION()").Scan(&result)
	if err != nil {
		return fmt.Errorf("connection test failed: %w", err)
	}

	fmt.Printf("[SUCCESS] Snowflake connection successful! Version: %s\n", result)
	return nil
}

// GetRecordCount gets the count of records in the target table
func (c *Client) GetRecordCount(ctx context.Context) (int, error) {
	var count int
	query := fmt.Sprintf("SELECT COUNT(*) FROM %s.%s.%s",
		c.config.Database, c.config.Schema, c.config.TableName)

	err := c.db.QueryRowContext(ctx, query).Scan(&count)
	return count, err
}
