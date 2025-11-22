package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"time"

	"snow-sync/pkg/config"
	"snow-sync/pkg/servicenow"
	"snow-sync/pkg/snowclient"
)

func main() {
	// Command line flags
	testOnly := flag.Bool("test", false, "Test connections only (don't extract data)")
	tableName := flag.String("table", "", "Override ServiceNow table name")
	flag.Parse()

	fmt.Println("==========================================================")
	fmt.Println("  ServiceNow to Snowflake Data Extraction Pipeline")
	fmt.Println("==========================================================")
	fmt.Println()

	// Load configuration
	fmt.Println("[1/6] Loading configuration...")
	cfg, err := config.Load()
	if err != nil {
		fmt.Printf("[ERROR] Failed to load configuration: %v\n", err)
		os.Exit(1)
	}
	fmt.Println("[SUCCESS] Configuration loaded")
	fmt.Printf("  → ServiceNow Instance: %s\n", cfg.ServiceNow.Instance)
	fmt.Printf("  → Snowflake Database: %s.%s.%s\n",
		cfg.Snowflake.Database, cfg.Snowflake.Schema, cfg.Snowflake.TableName)

	// Override table name if specified
	if *tableName != "" {
		cfg.ServiceNow.TableName = *tableName
		fmt.Printf("  → Table override: %s\n", *tableName)
	}
	fmt.Println()

	// Create ServiceNow client
	fmt.Println("[2/6] Connecting to ServiceNow...")
	snClient := servicenow.NewClient(&cfg.ServiceNow)
	if err := snClient.TestConnection(); err != nil {
		fmt.Printf("[ERROR] ServiceNow connection failed: %v\n", err)
		fmt.Println()
		fmt.Println("💡 Troubleshooting:")
		fmt.Println("  1. Check SERVICENOW_USERNAME and SERVICENOW_PASSWORD in .env")
		fmt.Println("  2. Verify you have API access to ServiceNow")
		fmt.Println("  3. Check if ServiceNow instance URL is correct")
		os.Exit(1)
	}
	fmt.Println()

	// Create Snowflake client
	fmt.Println("[3/6] Connecting to Snowflake...")
	sfClient, err := snowclient.NewClient(&cfg.Snowflake)
	if err != nil {
		fmt.Printf("[ERROR] Snowflake connection failed: %v\n", err)
		fmt.Println()
		fmt.Println("💡 Troubleshooting:")
		fmt.Println("  1. Check SNOWFLAKE_* variables in .env")
		fmt.Println("  2. If using externalbrowser auth, a browser window should open")
		fmt.Println("  3. Verify warehouse, database, and schema exist")
		fmt.Println("  4. Check if you have permissions on the target table")
		os.Exit(1)
	}
	defer sfClient.Close()

	if err := sfClient.TestConnection(); err != nil {
		fmt.Printf("[ERROR] Snowflake connection test failed: %v\n", err)
		os.Exit(1)
	}
	fmt.Println()

	// If test-only mode, exit here
	if *testOnly {
		fmt.Println("==========================================================")
		fmt.Println("  ✅ Connection tests passed! Ready to extract data.")
		fmt.Println("==========================================================")
		fmt.Println()
		fmt.Println("Run without -test flag to start extraction:")
		fmt.Println("  go run cmd/extract/main.go")
		os.Exit(0)
	}

	// Extract data from ServiceNow
	fmt.Println("[4/6] Extracting data from ServiceNow...")
	fmt.Printf("  → Table: %s\n", cfg.ServiceNow.TableName)
	fmt.Printf("  → Page size: %d records/request\n", cfg.ServiceNow.PageSize)
	fmt.Println()

	startTime := time.Now()
	data, err := snClient.ExtractTable(cfg.ServiceNow.TableName)
	if err != nil {
		fmt.Printf("[ERROR] Extraction failed: %v\n", err)
		os.Exit(1)
	}

	extractDuration := time.Since(startTime)
	fmt.Println()
	fmt.Printf("[SUCCESS] Extraction complete!\n")
	fmt.Printf("  → Records extracted: %d\n", data.TotalCount)
	fmt.Printf("  → Duration: %v\n", extractDuration)
	fmt.Printf("  → Run ID: %s\n", data.RunID)
	fmt.Println()

	// Load data to Snowflake
	fmt.Println("[5/6] Loading data to Snowflake...")
	ctx := context.Background()

	result, err := sfClient.LoadData(ctx, data)
	if err != nil {
		fmt.Printf("[ERROR] Load failed: %v\n", err)
		os.Exit(1)
	}

	fmt.Println()
	fmt.Printf("[SUCCESS] Data loaded successfully!\n")
	fmt.Printf("  → Records inserted/updated: %d\n", result.RecordsInserted)
	fmt.Printf("  → Records failed: %d\n", result.RecordsFailed)
	fmt.Printf("  → Load duration: %v\n", result.Duration)
	fmt.Println()

	// Verify final count
	fmt.Println("[6/6] Verifying data in Snowflake...")
	finalCount, err := sfClient.GetRecordCount(ctx)
	if err != nil {
		fmt.Printf("[WARN] Could not verify record count: %v\n", err)
	} else {
		fmt.Printf("  → Total records in table: %d\n", finalCount)
	}
	fmt.Println()

	// Summary
	fmt.Println("==========================================================")
	fmt.Println("  ✅ EXTRACTION COMPLETE!")
	fmt.Println("==========================================================")
	fmt.Printf("Total Time: %v\n", time.Since(startTime))
	fmt.Printf("Success Rate: %.2f%%\n", float64(result.RecordsInserted)/float64(data.TotalCount)*100)
	fmt.Println()
	fmt.Println("Next steps:")
	fmt.Println("  1. Query data in Snowflake:")
	fmt.Printf("     SELECT * FROM %s.%s.%s LIMIT 10;\n",
		cfg.Snowflake.Database, cfg.Snowflake.Schema, cfg.Snowflake.TableName)
	fmt.Println()
	fmt.Println("  2. View structured data:")
	fmt.Printf("     SELECT * FROM %s.%s.V_SERVICENOW_CMDB_COMPUTER_STRUCTURED LIMIT 10;\n",
		cfg.Snowflake.Database, cfg.Snowflake.Schema)
	fmt.Println()
	fmt.Println("  3. Check extraction logs:")
	fmt.Printf("     SELECT * FROM %s.METADATA.ETL_RUN_LOG ORDER BY START_TIME DESC LIMIT 5;\n",
		cfg.Snowflake.Database)
	fmt.Println("==========================================================")
}
