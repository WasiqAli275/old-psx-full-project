# modules/data_loader.py
import pandas as pd
import glob
import os
from datetime import datetime
import streamlit as st

def load_csv_data(filepath):
    """Load CSV and extract stock data with timestamp"""
    timestamp = None
    try:
        # Read first few lines to get execution timestamp
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            header_lines = 0
            for i, line in enumerate(lines[:10]):
                if 'Execution Timestamp' in line:
                    timestamp_str = line.split(',')[1].strip()
                    timestamp = pd.to_datetime(timestamp_str)
                
                # Count header lines until we find Symbol column
                if line.strip().startswith('Symbol'):
                    header_lines = i
                    break
        
        if timestamp is None:
            return None, None
        
        # Read data starting from the line after Symbol header
        df = pd.read_csv(filepath, skiprows=header_lines)
        df.columns = df.columns.str.strip()
        
        return df, timestamp
    except Exception as e:
        st.error(f"Error in load_csv_data: {str(e)}")
        return None, None

def get_all_files_sorted():
    """Get all CSV files sorted by timestamp"""
    csv_pattern = "psx_fixed_final*.csv"
    csv_files = glob.glob(csv_pattern)
    
    files_with_time = []
    for file in csv_files:
        df, timestamp = load_csv_data(file)
        if timestamp:
            files_with_time.append((file, timestamp))
    
    # Sort by timestamp
    files_with_time.sort(key=lambda x: x[1])
    return files_with_time

def load_data(file_path, file_type='csv'):
    """Load and clean the scraped data - supports multiple file types"""
    try:
        # Check if file exists and has content
        if not os.path.exists(file_path):
            st.error(f"❌ File not found: {file_path}")
            return None
            
        file_size = os.path.getsize(file_path)
        if file_size == 0:
            st.error("❌ File is empty")
            return None
        
        # Read the file based on type
        try:
            if file_type == 'csv':
                # Try to read with skiprows first for PSX format
                try:
                    df = pd.read_csv(file_path, skiprows=5)
                except:
                    # If that fails, try without skiprows
                    df = pd.read_csv(file_path)
            elif file_type == 'excel':
                df = pd.read_excel(file_path)
            else:
                st.error(f"❌ Unsupported file type: {file_type}")
                return None
                
        except Exception as e:
            st.error(f"❌ Error reading {file_type.upper()} file: {e}")
            return None
        
        # Clean column names
        df.columns = [col.strip() for col in df.columns]
        
        # For PSX data, remove metadata rows manually
        if file_type == 'csv' and 'Symbol' in df.columns:
            df = df[df['Symbol'].str.len() <= 20]  # Keep only rows with reasonable symbol length
        
        # Ensure required columns exist
        required_columns = ['Symbol', 'Current']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            st.error(f"❌ Required columns missing: {missing_columns}")
            st.info(f"📋 Available columns: {list(df.columns)}")
            return None
        
        # Clean numeric columns
        numeric_columns = ['LDCP', 'Open', 'High', 'Low', 'Current', 'Change']
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(
                    df[col].astype(str).str.replace(',', '').str.replace('N/A', '0').str.replace('-', '0'), 
                    errors='coerce'
                ).fillna(0)
        
        # Clean Change(%) column if exists
        if 'Change(%)' in df.columns:
            df['Change(%)'] = pd.to_numeric(
                df['Change(%)'].astype(str).str.replace('%', '').str.replace(',', '').str.replace('N/A', '0'), 
                errors='coerce'
            ).fillna(0)
        
        # Clean Volume column if exists
        if 'Volume' in df.columns:
            df['Volume'] = pd.to_numeric(
                df['Volume'].astype(str).str.replace(',', '').str.replace('N/A', '0'), 
                errors='coerce'
            ).fillna(0)
        
        # Remove any completely empty rows
        df = df.dropna(how='all')
        
        return df
    
    except Exception as e:
        st.error(f"❌ Error loading data: {str(e)}")
        import traceback
        st.code(traceback.format_exc())
        return None