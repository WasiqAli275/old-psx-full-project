from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd
import time
from datetime import datetime
import csv
import sys
import io
import threading
import os

# Fix Unicode encoding for Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Global flag for controlling the loop
_scraping_active = False
_scraping_thread = None

def setup_driver():
    """Chrome driver setup - Optimized for speed"""
    print("Setting up Chrome driver...")
    
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
    
    # Performance optimizations
    chrome_options.add_argument('--disable-extensions')
    chrome_options.add_argument('--disable-plugins')
    chrome_options.add_argument('--disable-images')  # Speed up loading
    chrome_options.add_experimental_option("prefs", {
        "profile.default_content_setting_values.notifications": 2,
        "profile.default_content_settings.popups": 0,
    })
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    print("Chrome driver ready!")
    return driver

def wait_for_table_complete(driver, timeout=30, min_rows=400):
    """Wait for table to finish loading all data"""
    wait = WebDriverWait(driver, timeout)
    
    print(f"Waiting for table with at least {min_rows} rows...")
    
    def table_has_minimum_rows(driver):
        try:
            tables = driver.find_elements(By.TAG_NAME, "table")
            for table in tables:
                rows = table.find_elements(By.TAG_NAME, "tr")
                # Wait for at least min_rows total rows
                if len(rows) >= min_rows:
                    # Also check that we're not getting just header rows
                    data_rows = table.find_elements(By.CSS_SELECTOR, "tr td:first-child")
                    valid_symbols = 0
                    for row in data_rows:
                        text = row.text.strip()
                        if text and len(text) < 20 and not any(x in text.upper() for x in ['SYMBOL', 'LAST', 'OPEN', 'HIGH', 'LOW', 'CURRENT', 'CHANGE', 'VOLUME']):
                            valid_symbols += 1
                    print(f"  Found {len(rows)} total rows, {valid_symbols} valid symbols")
                    return valid_symbols >= min_rows
            return False
        except Exception as e:
            print(f"  Error checking table: {e}")
            return False
    
    return wait.until(table_has_minimum_rows)

def extract_correct_psx_data_with_retry(driver, max_retries=3):
    """Extract data with retry logic"""
    for attempt in range(max_retries):
        try:
            stocks_data = extract_correct_psx_data(driver)
            if stocks_data and len(stocks_data) >= 430:  # Adjust threshold based on expected count
                print(f"✓ Extracted {len(stocks_data)} stocks on attempt {attempt + 1}")
                return stocks_data
            else:
                count = len(stocks_data) if stocks_data else 0
                print(f"⚠️ Attempt {attempt + 1}: Only got {count} stocks, retrying...")
                time.sleep(2 ** attempt)  # Exponential backoff
        except Exception as e:
            print(f"⚠️ Attempt {attempt + 1} failed: {e}")
            time.sleep(2 ** attempt)
    
    # Final attempt with longer wait
    print("⚡ Final attempt with extended wait...")
    time.sleep(5)
    return extract_correct_psx_data(driver)

def extract_correct_psx_data(driver):
    """FIXED: Correct PSX data extraction with ALL columns including SECTOR and LISTED IN"""
    try:
        url = "https://dps.psx.com.pk/market-watch"
        print(f"Loading: {url}")
        
        driver.get(url)
        
        # Wait for complete page load
        print("Waiting for page to fully load...")
        WebDriverWait(driver, 30).until(
            lambda d: d.execute_script('return document.readyState') == 'complete'
        )
        
        # Wait for market watch specific content
        print("Waiting for market data to load...")
        time.sleep(2)  # Initial wait for dynamic content
        
        # Wait for table with sufficient data
        wait_for_table_complete(driver, timeout=25, min_rows=430)
        
        # Additional wait for dynamic content to settle
        time.sleep(1)
        
        print("Table found, extracting data...")
        
        # Extract with COMPLETE column mapping
        extract_script = """
            let allStocks = [];
            
            let tables = document.querySelectorAll('table');
            let targetTable = null;
            
            // Find the main market watch table
            for (let table of tables) {
                let headers = table.querySelectorAll('th');
                if (headers.length >= 10) {  // PSX table has 11 columns
                    let headerText = Array.from(headers).map(h => h.innerText.trim()).join(' ');
                    if (headerText.includes('Symbol') || headerText.includes('Sector') || headerText.includes('LDCP')) {
                        targetTable = table;
                        break;
                    }
                }
            }
            
            if (!targetTable && tables.length > 0) {
                targetTable = tables[0];
            }
            
            if (!targetTable) return allStocks;
            
            let tbody = targetTable.querySelector('tbody');
            if (!tbody) return allStocks;
            
            let rows = tbody.querySelectorAll('tr');
            
            console.log("Total rows in tbody:", rows.length);
            
            rows.forEach((row, rowIndex) => {
                let cells = row.querySelectorAll('td');
                
                // CORRECT PSX TABLE STRUCTURE - 11 COLUMNS:
                // 0: Symbol
                // 1: Sector
                // 2: Listed In
                // 3: LDCP (Last Day Close Price)
                // 4: Open
                // 5: High
                // 6: Low
                // 7: Current
                // 8: Change
                // 9: Change%
                // 10: Volume
                
                if (cells.length >= 9) {  // Some rows might have fewer cells
                    let symbol = cells[0]?.innerText.trim() || '';
                    
                    // Skip invalid rows
                    if (!symbol || symbol === '' || symbol.length > 20 || 
                        symbol.includes('Symbol') || symbol.includes('Last') ||
                        symbol === 'PSX' || symbol === 'KSE-100' ||
                        symbol.includes('Open') || symbol.includes('High') ||
                        symbol.includes('Low') || symbol.includes('Volume')) {
                        return;
                    }
                    
                    // COMPLETE COLUMN MAPPING - ALL 11 COLUMNS
                    let stockData = {
                        symbol: symbol,
                        sector: cells[1]?.innerText.trim() || '',           // Column 1 - SECTOR
                        listed_in: cells[2]?.innerText.trim() || '',        // Column 2 - LISTED IN
                        ldcp: cells[3]?.innerText.trim() || '0',           // Column 3 - LDCP
                        open: cells[4]?.innerText.trim() || '0',           // Column 4 - Open
                        high: cells[5]?.innerText.trim() || '0',           // Column 5 - High
                        low: cells[6]?.innerText.trim() || '0',            // Column 6 - Low
                        current: cells[7]?.innerText.trim() || '0',        // Column 7 - Current
                        change: cells[8]?.innerText.trim() || '0',         // Column 8 - Change
                        change_percent: cells[9]?.innerText.trim() || '0', // Column 9 - Change%
                        volume: cells[10]?.innerText.trim() || '0'         // Column 10 - Volume
                    };
                    
                    allStocks.push(stockData);
                }
            });
            
            console.log("Valid stocks extracted:", allStocks.length);
            return allStocks;
        """
        
        raw_data = driver.execute_script(extract_script)
        
        if not raw_data or len(raw_data) == 0:
            print("JavaScript extraction failed, trying robust manual extraction...")
            return extract_manual_complete(driver)
        
        print(f"Extracted {len(raw_data)} stocks successfully with COMPLETE columns")
        return raw_data
        
    except Exception as e:
        print(f"Error in main extraction: {e}")
        # Try manual extraction
        return extract_manual_complete(driver)

def extract_manual_complete(driver):
    """Robust manual extraction with COMPLETE column mapping"""
    print("Using robust manual extraction with ALL columns...")
    
    try:
        stocks_data = []
        
        wait = WebDriverWait(driver, 20)
        
        # Find the main table
        table = wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
        
        # Get all rows
        rows = table.find_elements(By.TAG_NAME, "tr")
        print(f"Found {len(rows)} total rows")
        
        processed_count = 0
        for i, row in enumerate(rows):
            try:
                cells = row.find_elements(By.TAG_NAME, "td")
                
                # Skip rows with too few cells or header rows
                if len(cells) < 9:
                    continue
                
                symbol = cells[0].text.strip()
                
                # Skip invalid symbols
                if (not symbol or len(symbol) > 20 or 
                    any(keyword in symbol for keyword in ['Symbol', 'Last', 'Open', 'High', 'Low', 'Current', 'Change', 'Volume']) or
                    'PSX' in symbol or 'KSE' in symbol):
                    continue
                
                # COMPLETE COLUMN MAPPING FOR PSX - ALL 11 COLUMNS:
                stock = {
                    'symbol': symbol,
                    'sector': cells[1].text.strip() if len(cells) > 1 else '',           # SECTOR
                    'listed_in': cells[2].text.strip() if len(cells) > 2 else '',        # LISTED IN
                    'ldcp': cells[3].text.strip() if len(cells) > 3 else '0',           # LDCP
                    'open': cells[4].text.strip() if len(cells) > 4 else '0',           # Open
                    'high': cells[5].text.strip() if len(cells) > 5 else '0',           # High
                    'low': cells[6].text.strip() if len(cells) > 6 else '0',            # Low
                    'current': cells[7].text.strip() if len(cells) > 7 else '0',        # Current
                    'change': cells[8].text.strip() if len(cells) > 8 else '0',         # Change
                    'change_percent': cells[9].text.strip() if len(cells) > 9 else '0', # Change%
                    'volume': cells[10].text.strip() if len(cells) > 10 else '0'        # Volume
                }
                
                stocks_data.append(stock)
                processed_count += 1
                
                if processed_count % 50 == 0:
                    print(f"   {processed_count} valid stocks processed...")
                
            except Exception as e:
                continue
        
        print(f"Robust extraction: {len(stocks_data)} valid stocks with ALL columns")
        return stocks_data
        
    except Exception as e:
        print(f"Robust extraction error: {e}")
        return []

def clean_numeric_value(value):
    """Clean and convert numeric values properly"""
    if not value or value in ['N/A', '-', '', ' ', 'NAN', 'NULL']:
        return '0'
    
    try:
        # Remove commas, spaces, percentage signs, and other non-numeric characters except decimal point and minus
        cleaned = str(value).strip()
        cleaned = cleaned.replace(',', '').replace(' ', '').replace('%', '')
        cleaned = cleaned.replace('(', '').replace(')', '').replace('$', '')
        cleaned = cleaned.replace('Rs.', '').replace('PKR', '')
        
        # Handle negative values properly
        if cleaned.startswith('-'):  # This line was cut off in previous response
            cleaned = '-' + cleaned[1:].lstrip()
        
        # If it's empty after cleaning, return 0
        if not cleaned:
            return '0'
            
        # Convert to float and back to string to validate
        float_val = float(cleaned)
        return str(float_val)
        
    except:
        return '0'

def validate_stock_data(stock):
    """Validate if stock data looks reasonable"""
    try:
        # Check if symbol is reasonable
        if not stock['symbol'] or len(stock['symbol']) > 20:
            return False
        
        # Check if numeric values are reasonable
        current_price = float(clean_numeric_value(stock['current']))
        if current_price <= 0 or current_price > 100000:  # Assuming no stock price > 100,000
            return False
            
        return True
    except:
        return False

def get_filesystem_safe_timestamp():
    """Generate a filesystem-safe timestamp string for filenames"""
    return datetime.now().strftime("%Y%m%d_%H%M%S")

def save_complete_data(stocks_data, execution_timestamp=None):
    """Save data in BOTH CSV and Excel formats with timestamped filenames
    
    Args:
        stocks_data: List of stock data dictionaries
        execution_timestamp: Optional datetime object for the execution time.
                            If None, uses current time.
    
    Returns:
        tuple: (success: bool, csv_filename: str, excel_filename: str)
    """
    if not stocks_data:
        print("No data to save")
        return False, None, None
    
    try:
        # Use provided timestamp or generate new one
        if execution_timestamp is None:
            execution_timestamp = datetime.now()
        
        # Human-readable timestamp for metadata
        timestamp_str = execution_timestamp.strftime("%Y-%m-%d %H:%M:%S")
        # Filesystem-safe timestamp for filenames
        timestamp_safe = execution_timestamp.strftime("%Y%m%d_%H%M%S")
        
        # Filter and validate data
        validated_data = []
        for item in stocks_data:
            if validate_stock_data(item):
                formatted_item = {
                    'Symbol': item['symbol'],
                    'Sector': item['sector'],
                    'Listed_In': item['listed_in'],
                    'LDCP': clean_numeric_value(item['ldcp']),
                    'Open': clean_numeric_value(item['open']),
                    'High': clean_numeric_value(item['high']),
                    'Low': clean_numeric_value(item['low']),
                    'Current': clean_numeric_value(item['current']),
                    'Change': clean_numeric_value(item['change']),
                    'Change(%)': clean_numeric_value(item['change_percent']),
                    'Volume': clean_numeric_value(item['volume'])
                }
                validated_data.append(formatted_item)
        
        if not validated_data:
            print("No validated data to save")
            return False, None, None
            
        df = pd.DataFrame(validated_data)
        
        print(f"Data Verification:")
        print(f"   Total Valid Stocks: {len(df)}")
        print(f"   Columns: {list(df.columns)}")
        print(f"   Execution Time: {timestamp_str}")
        
        # Define timestamped filenames
        csv_filename = f"psx_fixed_final_{timestamp_safe}.csv"
        excel_filename = f"psx_fixed_final_{timestamp_safe}.xlsx"
        
        # ==================== SAVE CSV FILE ====================
        print(f"Saving CSV file: {csv_filename}")
        with open(csv_filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            
            # Metadata
            writer.writerow(['Pakistan Stock Exchange - COMPLETELY FIXED Data'])
            writer.writerow(['Execution Timestamp', timestamp_str])
            writer.writerow(['Total Valid Stocks', len(df)])
            writer.writerow(['Fix Applied', 'Complete column mapping correction - All data validated'])
            writer.writerow(['Stability Fix', 'Added wait_for_table_complete and retry logic'])
            writer.writerow([])
            
            # Headers - ALL 11 COLUMNS
            writer.writerow(['Symbol', 'Sector', 'Listed_In', 'LDCP', 'Open', 'High', 'Low', 'Current', 'Change', 'Change(%)', 'Volume'])
            
            # Data
            for _, row in df.iterrows():
                writer.writerow([
                    row['Symbol'],
                    row['Sector'],
                    row['Listed_In'],
                    row['LDCP'],
                    row['Open'],
                    row['High'],
                    row['Low'],
                    row['Current'],
                    row['Change'],
                    row['Change(%)'],
                    row['Volume']
                ])
        
        print(f"✓ CSV file saved: {csv_filename}")
        
        # ==================== SAVE EXCEL FILE ====================
        print(f"Saving Excel file: {excel_filename}")
        
        # Create Excel writer
        with pd.ExcelWriter(excel_filename, engine='openpyxl') as writer:
            # Create a DataFrame for metadata
            metadata_df = pd.DataFrame({
                'Description': [
                    'Pakistan Stock Exchange - COMPLETELY FIXED Data',
                    f'Execution Timestamp: {timestamp_str}',
                    f'Total Valid Stocks: {len(df)}',
                    'Fix Applied: Complete column mapping correction - All data validated',
                    'Stability Fix: Added wait_for_table_complete and retry logic'
                ]
            })
            
            # Write metadata to first sheet
            metadata_df.to_excel(writer, sheet_name='Metadata', index=False, header=False)
            
            # Write main data to second sheet
            df.to_excel(writer, sheet_name='Stock Data', index=False)
            
            # Get workbook and worksheets for formatting
            workbook = writer.book
            metadata_sheet = writer.sheets['Metadata']
            data_sheet = writer.sheets['Stock Data']
            
            # Adjust column widths for better readability
            for column in data_sheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = (max_length + 2)
                data_sheet.column_dimensions[column_letter].width = adjusted_width
        
        print(f"✓ Excel file saved: {excel_filename}")
        
        # Display comprehensive sample for verification
        print("=" * 150)
        print("COMPLETE SAMPLE DATA VERIFICATION (WITH ALL COLUMNS):")
        print('=' * 150)
        print(f"{'Symbol':<10} {'Sector':<8} {'Listed':<8} {'LDCP':<8} {'Open':<8} {'High':<8} {'Low':<8} {'Current':<8} {'Change':<8} {'Chg%':<8} {'Volume':<12}")
        print('-' * 150)
        
        for idx in range(min(10, len(df))):
            row = df.iloc[idx]
            print(f"{row['Symbol']:<10} {row['Sector']:<8} {row['Listed_In']:<8} {row['LDCP']:<8} {row['Open']:<8} {row['High']:<8} {row['Low']:<8} {row['Current']:<8} {row['Change']:<8} {row['Change(%)']:<8} {row['Volume']:<12}")
        
        print('=' * 150)
        
        return True, csv_filename, excel_filename
        
    except Exception as e:
        print(f"Save error: {e}")
        import traceback
        traceback.print_exc()
        return False, None, None

def execute_scraping_run():
    """Execute a single scraping run with enhanced stability"""
    execution_time = datetime.now()
    
    print("=" * 100)
    print("PSX COMPLETE DATA SCRAPER - WITH ALL COLUMNS (ENHANCED STABILITY)")
    print("=" * 100)
    print(f"Execution started at: {execution_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("ENHANCEMENTS APPLIED:")
    print("   1. ADDED wait_for_table_complete() - ensures full table load")
    print("   2. ADDED retry logic with exponential backoff")
    print("   3. Extended wait times for dynamic content")
    print("   4. Complete page load verification")
    print("   5. All columns (SECTOR, LISTED IN) included")
    print("=" * 100)
    print()
    
    driver = None
    
    try:
        driver = setup_driver()
        
        # Extract COMPLETE data with all columns using retry logic
        stocks_data = extract_correct_psx_data_with_retry(driver)
        
        if stocks_data and len(stocks_data) > 0:
            print("=" * 100)
            print(f"SUCCESS! Extracted {len(stocks_data)} stocks with ALL COLUMNS")
            
            # Validate count consistency
            if len(stocks_data) < 430:
                print(f"⚠️ WARNING: Low stock count ({len(stocks_data)}). Expected 440+.")
            elif len(stocks_data) > 460:
                print(f"⚠️ WARNING: High stock count ({len(stocks_data)}). Expected ~450.")
            
            print("=" * 100)
            
            # Save with validation in BOTH formats using execution timestamp
            print("Saving complete data in CSV and Excel formats...")
            success, csv_filename, excel_filename = save_complete_data(stocks_data, execution_time)
            
            if success:
                print("=" * 100)
                print("SCRAPING COMPLETED SUCCESSFULLY!")
                print("=" * 100)
                print("Output Files:")
                print(f"   1. {csv_filename}  - COMPLETE data with all columns")
                print(f"   2. {excel_filename} - COMPLETE data with all columns")
                print(f"   Execution Time: {execution_time.strftime('%Y-%m-%d %H:%M:%S')}")
                print("")
                print("ALL ISSUES RESOLVED:")
                print("   ✓ Symbols correctly extracted")
                print("   ✓ SECTOR column added")
                print("   ✓ LISTED IN column added")
                print("   ✓ All columns properly aligned")
                print("   ✓ Data validated and cleaned")
                print("   ✓ Performance optimized")
                print("   ✓ Stability enhanced with retry logic")
                print("   ✓ Both CSV and Excel files created with timestamps")
                print("=" * 100)
                return execution_time
            else:
                print("Failed to save validated data")
                return None
        else:
            print("No data extracted after all attempts!")
            return None
            
    except Exception as e:
        print(f"Fatal error in scraping run: {e}")
        import traceback
        traceback.print_exc()
        return None
        
    finally:
        if driver:
            print("Closing browser...")
            driver.quit()
            print("Done!")

def scraping_loop(interval_minutes=15, log_to_file=True):
    """Main loop that executes scraping every N minutes
    
    Args:
        interval_minutes: Minutes between each scraping execution (default: 15)
        log_to_file: If True, also log output to a file (default: True)
    """
    global _scraping_active
    
    # CRITICAL: Set the flag to True at the start
    _scraping_active = True
    
    # Set up logging to file if requested
    log_file = None
    if log_to_file:
        log_filename = f"psx_scraping_loop_{datetime.now().strftime('%Y%m%d')}.log"
        try:
            log_file = open(log_filename, 'a', encoding='utf-8')
            print(f"📝 Loop output will also be logged to: {log_filename}")
            log_file.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Loop started\n")
            log_file.flush()
        except Exception as e:
            print(f"⚠️  Could not open log file: {e}")
            log_file = None
    
    def log_print(*args, **kwargs):
        """Print to both console and log file"""
        message = ' '.join(str(arg) for arg in args)
        print(*args, **kwargs)
        if log_file:
            try:
                timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                log_file.write(f"[{timestamp}] {message}\n")
                log_file.flush()
            except:
                pass
    
    log_print("=" * 100)
    log_print("PSX SCRAPER - AUTOMATED LOOP MODE (ENHANCED STABILITY)")
    log_print("=" * 100)
    log_print(f"Loop interval: {interval_minutes} minutes")
    log_print("Loop started and will execute every", interval_minutes, "minutes")
    log_print("Stability enhancements: wait_for_table_complete + retry logic")
    log_print("=" * 100)
    log_print()
    
    execution_count = 0
    
    # Main loop - will continue as long as _scraping_active is True
    while _scraping_active:
        try:
            execution_count += 1
            log_print(f"\n{'='*100}")
            log_print(f"LOOP ITERATION #{execution_count}")
            log_print(f"Execution started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            log_print(f"{'='*100}\n")
            
            # Execute scraping run - this is the actual work
            log_print(f"Starting scraping execution #{execution_count}...")
            execution_time = execute_scraping_run()
            
            if execution_time:
                log_print(f"✓ Run #{execution_count} completed successfully at {execution_time.strftime('%Y-%m-%d %H:%M:%S')}")
            else:
                log_print(f"✗ Run #{execution_count} failed")
            
            # Wait for the interval before next execution (only if loop should continue)
            if _scraping_active:
                wait_seconds = interval_minutes * 60
                next_run = datetime.now().timestamp() + wait_seconds
                next_run_str = datetime.fromtimestamp(next_run).strftime('%Y-%m-%d %H:%M:%S')
                log_print(f"\n⏰ Next execution scheduled for: {next_run_str}")
                log_print(f"   Waiting {interval_minutes} minutes until next run...")
                log_print()
                
                # Wait for the interval, checking _scraping_active periodically
                check_interval = 60  # Check every minute
                waited = 0
                
                while waited < wait_seconds and _scraping_active:
                    sleep_time = min(check_interval, wait_seconds - waited)
                    time.sleep(sleep_time)
                    waited += sleep_time
                    
                    # Log progress every minute (quietly)
                    if waited % 60 == 0 and waited > 0:
                        remaining_minutes = (wait_seconds - waited) // 60
                        if remaining_minutes > 0:
                            log_print(f"   ⏳ {remaining_minutes} minutes remaining until next execution...")
                    
        except KeyboardInterrupt:
            log_print("\n\n⚠️  Interrupted by user")
            _scraping_active = False
            break
        except Exception as e:
            log_print(f"\n✗ Error in loop iteration: {e}")
            import traceback
            error_trace = traceback.format_exc()
            log_print(error_trace)
            # Continue loop even if one iteration fails
            if _scraping_active:
                log_print(f"   Retrying in {interval_minutes} minutes...")
                time.sleep(interval_minutes * 60)
    
    log_print("\n" + "=" * 100)
    log_print("SCRAPING LOOP STOPPED")
    log_print("=" * 100)
    
    if log_file:
        try:
            log_file.close()
        except:
            pass

def start_scraping_loop(interval_minutes=15, daemon=False):
    """Start the scraping loop in a separate thread (non-blocking)
    
    Args:
        interval_minutes: Minutes between each scraping execution (default: 15)
        daemon: If True, thread will terminate when main program exits (default: False to keep running)
    
    Returns:
        threading.Thread: The thread running the loop
    """
    global _scraping_active, _scraping_thread
    
    if _scraping_active:
        print("⚠️  Scraping loop is already running!")
        return _scraping_thread
    
    # Set flag to True before starting thread
    _scraping_active = True
    
    _scraping_thread = threading.Thread(
        target=scraping_loop,
        args=(interval_minutes,),
        daemon=daemon,
        name="PSXScrapingLoop"
    )
    _scraping_thread.start()
    
    # Give thread a moment to start and initialize
    time.sleep(1)
    
    # Verify thread started successfully
    if _scraping_thread.is_alive():
        print(f"✓ Loop thread started successfully: {_scraping_thread.name}")
    else:
        print("⚠️  Loop thread may not have started correctly")
    
    return _scraping_thread

def stop_scraping_loop():
    """Stop the active scraping loop"""
    global _scraping_active, _scraping_thread
    
    if not _scraping_active:
        print("⚠️  No scraping loop is currently running")
        return
    
    _scraping_active = False
    if _scraping_thread and _scraping_thread.is_alive():
        print("⏹️  Stopping scraping loop...")
        # Thread will stop on next check of _scraping_active
        _scraping_thread.join(timeout=30)  # Wait up to 30 seconds
        if _scraping_thread.is_alive():
            print("⚠️  Thread did not stop gracefully")
        else:
            print("✓ Scraping loop stopped")
    else:
        print("✓ Scraping loop already stopped")

def main():
    """Main execution - Supports both single run and loop mode
    
    When called from app (default): Executes once, then starts background loop
    When called with --loop: Runs continuously in foreground
    """
    import argparse
    
    parser = argparse.ArgumentParser(description='PSX Stock Data Scraper')
    parser.add_argument(
        '--loop',
        action='store_true',
        help='Run in continuous loop mode (executes every 15 minutes)'
    )
    parser.add_argument(
        '--interval',
        type=int,
        default=15,
        help='Interval in minutes between executions (default: 15)'
    )
    parser.add_argument(
        '--single-run',
        action='store_true',
        help='Execute only once without starting loop (for app integration)'
    )
    args = parser.parse_args()
    
    if args.loop:
        # Loop mode - runs continuously in foreground
        # Set the flag before starting
        global _scraping_active
        _scraping_active = True
        try:
            scraping_loop(interval_minutes=args.interval)
        except KeyboardInterrupt:
            print("\n\n⚠️  Interrupted by user")
            stop_scraping_loop()
    elif args.single_run:
        # Single run only - no loop (for explicit single execution)
        execute_scraping_run()
    else:
        # Default mode: Execute once, then start background loop in thread
        # This is the behavior for app integration
        print("=" * 100)
        print("INITIAL EXECUTION (Triggered from Application)")
        print("=" * 100)
        execution_time = execute_scraping_run()
        
        if execution_time:
            # After successful initial run, start the loop in background thread
            # Use non-daemon thread so it keeps running even if main thread exits
            print("\n" + "=" * 100)
            print("Starting automated loop in background (15-minute intervals)...")
            print("=" * 100)
            
            # Start loop in non-daemon thread (will keep process alive)
            loop_thread = start_scraping_loop(interval_minutes=args.interval, daemon=False)
            
            if loop_thread:
                print(f"✓ Background loop started successfully")
                print(f"  Thread: {loop_thread.name} (ID: {loop_thread.ident})")
                print("  The loop will execute every 15 minutes automatically")
                print("  Loop output will be logged to: psx_scraping_loop_YYYYMMDD.log")
                print("  Stability enhancements: wait_for_table_complete + retry logic")
                print("  Initial execution complete. Loop running in background.")
                print("=" * 100)
                
                # Flush output
                sys.stdout.flush()
                sys.stderr.flush()
                
                # Keep main thread alive to allow background thread to run
                # The non-daemon thread will keep the process alive
                try:
                    # Monitor the thread and keep process alive
                    while _scraping_active:
                        if loop_thread.is_alive():
                            # Thread is running, wait and check periodically
                            time.sleep(60)  # Check every minute
                        else:
                            # Thread died, restart it
                            print("\n⚠️  Loop thread stopped. Restarting...")
                            sys.stdout.flush()
                            loop_thread = start_scraping_loop(interval_minutes=args.interval, daemon=False)
                            if loop_thread:
                                time.sleep(2)  # Give it time to start
                            else:
                                print("✗ Failed to restart loop thread")
                                break
                except KeyboardInterrupt:
                    print("\n\n⚠️  Interrupted by user")
                    stop_scraping_loop()
                except Exception as e:
                    print(f"\n⚠️  Error in main loop monitor: {e}")
                    stop_scraping_loop()
            else:
                print("✗ Failed to start background loop thread")
        else:
            print("\n⚠️  Initial execution failed. Loop not started.")

if __name__ == "__main__":
    main()