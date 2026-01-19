# modules/scraper.py
import streamlit as st
import subprocess
import sys
import os
import time
import glob

def run_scraper():
    """Run the PSX scraper and return the output file path"""
    try:
        st.info("🔄 Running PSX script... Please wait (may take 2-3 minutes)")
        
        # Show progress
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        status_text.text("🔧 Setting up driver...")
        progress_bar.progress(10)
        
        # Run the scraper script with better error handling
        process = subprocess.Popen([
            sys.executable, "final_fix_scrap.py"
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        
        status_text.text("🌐 Loading PSX website...")
        progress_bar.progress(30)
        
        # Wait for initial execution completion with timeout
        try:
            # Wait for initial run (should complete in ~2-3 minutes)
            stdout, stderr = process.communicate(timeout=180)  # 3 minutes timeout for initial run
            
            status_text.text("📊 Processing data...")
            progress_bar.progress(80)
            
            if process.returncode == 0:
                st.success("✅ Initial scraping completed successfully!")
                st.info("🔄 Automated loop started - script will continue running every 15 minutes")
                if stdout:
                    # Show last portion of output
                    output_lines = stdout.split('\n')
                    relevant_output = '\n'.join(output_lines[-50:])  # Last 50 lines
                    st.code(relevant_output)
                progress_bar.progress(100)
                status_text.text("✅ Completed! Loop running in background.")
                time.sleep(2)
                status_text.empty()
                progress_bar.empty()
                
                # Find the most recent timestamped file
                csv_files = glob.glob("psx_fixed_final_*.csv")
                if csv_files:
                    # Sort by modification time, get most recent
                    latest_file = max(csv_files, key=os.path.getmtime)
                    return latest_file
                else:
                    # Fallback to old filename for backward compatibility
                    return "psx_fixed_final.csv" if os.path.exists("psx_fixed_final.csv") else None
            else:
                st.error(f"❌ Script error: {stderr}")
                progress_bar.empty()
                status_text.empty()
                return None
                
        except subprocess.TimeoutExpired:
            # Script might still be running in background loop
            st.warning("⏱️ Initial run taking longer than expected, but script may continue in background")
            # Try to get partial output
            try:
                stdout, stderr = process.communicate(timeout=5)
                if stdout:
                    st.code(stdout[-500:])
            except:
                pass
            progress_bar.empty()
            status_text.empty()
            
            # Try to find any recent file
            csv_files = glob.glob("psx_fixed_final_*.csv")
            if csv_files:
                latest_file = max(csv_files, key=os.path.getmtime)
                return latest_file
            return None
            
    except Exception as e:
        st.error(f"❌ Error: {str(e)}")
        return None