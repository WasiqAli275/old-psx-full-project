# modules/timeframe.py
import pandas as pd
import streamlit as st

def get_timeframe_indices(files_with_time, timeframe):
    """Get file indices based on timeframe (15min, 1hour, EOD)"""
    if not files_with_time:
        return []
    
    total_files = len(files_with_time)
    
    if timeframe == "15 Minutes":
        # Return all files (0 to total-1)
        return list(range(total_files))
    
    elif timeframe == "1 Hour":
        # First hour: 2 files (30 min), then every 4 files (1 hour), last: remaining files
        indices = []
        
        if total_files >= 2:
            indices.append(1)  # First 30 min (2 files, index 1)
        
        # Full hours: every 4 files starting from index 5
        current = 5
        while current < total_files:
            indices.append(current)
            current += 4
        
        # Last file if not already included
        if total_files - 1 not in indices:
            indices.append(total_files - 1)
        
        return indices
    
    elif timeframe == "per Day":
        # Only show if we have exactly 48 files or more
        if total_files >= 48:
            return [total_files - 1]  # Only last file
        else:
            return []  # Don't show anything if less than 48 files
    
    return []

def calculate_volume_difference(current_df, previous_df):
    """Calculate volume difference between current and previous dataframe"""
    # Check if Volume column exists
    if 'Volume' not in current_df.columns:
        # Try to find volume column with different name
        volume_cols = [col for col in current_df.columns if 'volume' in col.lower()]
        if volume_cols:
            current_df = current_df.rename(columns={volume_cols[0]: 'Volume'})
        else:
            # No volume column found, return as is
            st.warning("⚠️ Volume column not found in data")
            return current_df
    
    if previous_df is None:
        # First file, no previous data - show cumulative volume as is
        current_df['Volume_Period'] = current_df['Volume']
        return current_df
    
    # Check if Volume exists in previous df
    if 'Volume' not in previous_df.columns:
        volume_cols = [col for col in previous_df.columns if 'volume' in col.lower()]
        if volume_cols:
            previous_df = previous_df.rename(columns={volume_cols[0]: 'Volume'})
        else:
            current_df['Volume_Period'] = current_df['Volume']
            return current_df
    
    result_df = current_df.copy()
    result_df['Volume_Period'] = result_df['Volume']
    
    # Match stocks and calculate difference
    for idx, row in result_df.iterrows():
        try:
            symbol = str(row['Symbol']).strip()
            
            # Find matching stock in previous data
            prev_stock = previous_df[previous_df['Symbol'].astype(str).str.strip() == symbol]
            
            if not prev_stock.empty:
                prev_volume = prev_stock.iloc[0]['Volume']
                current_volume = row['Volume']
                
                try:
                    prev_vol = float(prev_volume) if pd.notna(prev_volume) else 0
                    curr_vol = float(current_volume) if pd.notna(current_volume) else 0
                    
                    vol_diff = curr_vol - prev_vol
                    
                    # If negative difference, use current volume (new trading period)
                    if vol_diff < 0:
                        result_df.at[idx, 'Volume_Period'] = curr_vol
                    else:
                        result_df.at[idx, 'Volume_Period'] = vol_diff
                except:
                    result_df.at[idx, 'Volume_Period'] = current_volume
            else:
                # Stock not found in previous data - use current volume
                result_df.at[idx, 'Volume_Period'] = current_volume
        except Exception as e:
            # Handle any errors for individual stocks
            result_df.at[idx, 'Volume_Period'] = 0
            continue
    
    return result_df

def get_previous_file_index(available_indices, current_position):
    """Get the previous file index from available indices"""
    if current_position == 0:
        return None
    return available_indices[current_position - 1]