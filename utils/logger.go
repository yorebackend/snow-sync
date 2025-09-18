package utils

import (
	"fmt"
	"log"
	"os"
	"time"
)

// Logger represents a structured logger
type Logger struct {
	verbose bool
	logger  *log.Logger
}

// NewLogger creates a new logger instance
func NewLogger(verbose bool) *Logger {
	flags := log.LstdFlags
	if verbose {
		flags |= log.Lshortfile
	}

	return &Logger{
		verbose: verbose,
		logger:  log.New(os.Stdout, "", flags),
	}
}

// Info logs an info message
func (l *Logger) Info(msg string, args ...interface{}) {
	l.log("INFO", msg, args...)
}

// Warn logs a warning message
func (l *Logger) Warn(msg string, args ...interface{}) {
	l.log("WARN", msg, args...)
}

// Error logs an error message
func (l *Logger) Error(msg string, args ...interface{}) {
	l.log("ERROR", msg, args...)
}

// Debug logs a debug message (only if verbose is enabled)
func (l *Logger) Debug(msg string, args ...interface{}) {
	if l.verbose {
		l.log("DEBUG", msg, args...)
	}
}

// Fatal logs a fatal message and exits
func (l *Logger) Fatal(msg string, args ...interface{}) {
	l.log("FATAL", msg, args...)
	os.Exit(1)
}

// log formats and logs a message
func (l *Logger) log(level, msg string, args ...interface{}) {
	timestamp := time.Now().Format("2006-01-02 15:04:05")

	// Format the message with arguments
	formattedMsg := msg
	if len(args) > 0 {
		formattedMsg = formatMessage(msg, args...)
	}

	l.logger.Printf("[%s] %s: %s", timestamp, level, formattedMsg)
}

// formatMessage formats a message with key-value pairs
func formatMessage(msg string, args ...interface{}) string {
	if len(args) == 0 {
		return msg
	}

	// Simple key-value formatting
	formatted := msg
	for i := 0; i < len(args); i += 2 {
		if i+1 < len(args) {
			key := args[i]
			value := args[i+1]
			formatted += " " + toString(key) + "=" + toString(value)
		}
	}

	return formatted
}

// toString converts a value to string
func toString(v interface{}) string {
	switch val := v.(type) {
	case string:
		return val
	case int, int64, float64:
		return fmt.Sprintf("%v", val)
	case bool:
		return fmt.Sprintf("%t", val)
	case []string:
		return fmt.Sprintf("%v", val)
	default:
		return fmt.Sprintf("%v", val)
	}
}
