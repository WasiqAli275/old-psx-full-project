# modules/filters.py
import pandas as pd

def filter_by_percentage(df, threshold=0, direction="both"):
    """Filter stocks based on percentage change using single threshold"""
    if df is None or 'Change(%)' not in df.columns:
        return df
    
    filtered_df = df.copy()
    
    if direction == "positive":
        filtered_df = filtered_df[filtered_df['Change(%)'] >= threshold]
    elif direction == "negative":
        filtered_df = filtered_df[filtered_df['Change(%)'] <= -threshold]
    else:  # both
        filtered_df = filtered_df[
            (filtered_df['Change(%)'] >= threshold) | 
            (filtered_df['Change(%)'] <= -threshold)
        ]
    
    return filtered_df

def filter_by_volume(df, volume_sort="high_to_low", min_volume=0):
    """Filter and sort stocks based on volume"""
    if df is None or 'Volume' not in df.columns:
        return df
    
    filtered_df = df.copy()
    
    # Apply volume filter
    if min_volume > 0:
        filtered_df = filtered_df[filtered_df['Volume'] >= min_volume]
    
    # Apply sorting
    if volume_sort == "high_to_low":
        filtered_df = filtered_df.sort_values('Volume', ascending=False)
    elif volume_sort == "low_to_high":
        filtered_df = filtered_df.sort_values('Volume', ascending=True)
    
    return filtered_df

def sort_alphabetically(df, order="ascending"):
    """Sort stocks alphabetically"""
    if df is None:
        return df
    
    if order == "ascending":
        return df.sort_values('Symbol')
    else:
        return df.sort_values('Symbol', ascending=False)