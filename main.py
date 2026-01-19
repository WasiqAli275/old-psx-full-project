# main.py
import streamlit as st
import pandas as pd
from datetime import datetime
import time
import sys
import os

# Add modules to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'modules'))

# Import modular functions
from modules.scraper import run_scraper
from modules.data_loader import load_csv_data, get_all_files_sorted, load_data
from modules.timeframe import get_timeframe_indices, calculate_volume_difference, get_previous_file_index
from modules.filters import filter_by_percentage, filter_by_volume, sort_alphabetically
from modules.visualizations import display_stock_metrics, create_volume_plots, create_performance_plot
from modules.utils import get_filesystem_safe_timestamp

# Page configuration
st.set_page_config(
    page_title="PSX Stock Analyzer Pro",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling with animations and gradients (from app.py)
st.markdown("""
<style>
    /* Main Header with Gradient and Animation */
    @keyframes typing {
        from { width: 0 }
        to { width: 100% }
    }
    
    @keyframes blink-cursor {
        0%, 100% { border-color: transparent }
        50% { border-color: #fff }
    }
    
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(30px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    @keyframes gradientShift {
        0% { background-position: 0% 50% }
        50% { background-position: 100% 50% }
        100% { background-position: 0% 50% }
    }
    
    .animated-header {
        font-size: 3rem;
        font-weight: bold;
        text-align: center;
        margin-bottom: 2rem;
        background: linear-gradient(45deg, #FF0000, #FF7F00, #FFFF00, #00FF00, #0000FF, #4B0082, #8B00FF);
        background-size: 400% 400%;
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        animation: 
            gradientShift 8s ease infinite,
            fadeInUp 1.5s ease-out;
        position: relative;
    }
    
    .animated-header::after {
        content: '|';
        animation: blink-cursor 0.7s infinite;
        margin-left: 5px;
    }
    
    .sub-header {
        font-size: 1.5rem;
        text-align: center;
        color: #666;
        margin-bottom: 3rem;
        animation: fadeInUp 1.8s ease-out;
        animation-delay: 0.3s;
        animation-fill-mode: both;
    }
    
    .success-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
        animation: fadeInUp 0.8s ease-out;
    }
    
    .info-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #d1ecf1;
        border: 1px solid #bee5eb;
        color: #0c5460;
        animation: fadeInUp 0.8s ease-out;
    }
    
    .stock-card {
        padding: 1rem;
        border-radius: 0.5rem;
        border: 1px solid #e0e0e0;
        margin: 0.5rem 0;
        transition: all 0.3s ease;
        animation: fadeInUp 0.6s ease-out;
    }
    
    .stock-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }
    
    .positive-change {
        color: #28a745;
        font-weight: bold;
    }
    
    .negative-change {
        color: #dc3545;
        font-weight: bold;
    }
    
    .metric-card {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
        transition: all 0.3s ease;
        animation: fadeInUp 0.8s ease-out;
    }
    
    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }
    
    .slider-disabled {
        opacity: 0.6;
        pointer-events: none;
    }
    
    /* Improved table styling */
    .dataframe-container {
        overflow-x: auto;
        border: 1px solid #e0e0e0;
        border-radius: 0.5rem;
        margin: 1rem 0;
        animation: fadeInUp 0.8s ease-out;
    }
    
    .dataframe table {
        width: 100%;
        min-width: 800px;
    }
    
    .dataframe th, .dataframe td {
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        max-width: 200px;
        padding: 0.5rem;
    }
    
    .dataframe thead th {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        position: sticky;
        top: 0;
        z-index: 10;
    }
    
    .dataframe tbody tr {
        transition: background-color 0.2s ease;
    }
    
    .dataframe tbody tr:hover {
        background-color: #f8f9fa;
    }
    
    /* Button animations */
    .stButton button {
        transition: all 0.3s ease;
    }
    
    .stButton button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.2);
    }
    
    /* Sidebar animations */
    .sidebar-content {
        animation: fadeInUp 1s ease-out;
    }
    
    /* Chart animations */
    .plotly-graph-div {
        animation: fadeInUp 1s ease-out;
    }
</style>
""", unsafe_allow_html=True)

def initialize_session_state():
    """Initialize session state variables"""
    if 'data_loaded' not in st.session_state:
        st.session_state.data_loaded = False
    if 'last_update' not in st.session_state:
        st.session_state.last_update = None
    if 'current_view' not in st.session_state:
        st.session_state.current_view = "percentage_filter"
    if 'slider_enabled' not in st.session_state:
        st.session_state.slider_enabled = True
    if 'timeframe' not in st.session_state:
        st.session_state.timeframe = "15 Minutes"
    if 'slider_position' not in st.session_state:
        st.session_state.slider_position = 0
    if 'view_mode' not in st.session_state:
        st.session_state.view_mode = "By Percentage Change"
    if 'auto_refresh' not in st.session_state:
        st.session_state.auto_refresh = False
    if 'files_with_time' not in st.session_state:
        st.session_state.files_with_time = []
    if 'available_indices' not in st.session_state:
        st.session_state.available_indices = []

def display_header():
    """Display the animated header"""
    st.markdown("""
    <div class="animated-header">
        🤖 PSX Stock Market Analyzer Pro
    </div>
    <div class="sub-header">
        Advanced Real-time Stock Analysis with Timeframe Filtering
    </div>
    """, unsafe_allow_html=True)

def sidebar_data_source():
    """Sidebar section 1: Data Source"""
    st.sidebar.markdown('<div class="sidebar-content">', unsafe_allow_html=True)
    st.sidebar.title("🔄 Data Source")
    st.sidebar.markdown("---")
    
    if st.sidebar.button("🚀 Scrape PSX Data", use_container_width=True, type="primary"):
        with st.spinner("Running script... This may take 2-3 minutes"):
            file_path = run_scraper()
            
            if file_path and os.path.exists(file_path):
                st.session_state.data_loaded = True
                st.session_state.last_update = datetime.now()
                st.session_state.files_with_time = get_all_files_sorted()
                st.rerun()
    
    # Auto-refresh toggle
    st.session_state.auto_refresh = st.sidebar.checkbox(
        "🔄 Auto-refresh every 30 seconds", 
        value=st.session_state.auto_refresh
    )
    
    st.sidebar.markdown('</div>', unsafe_allow_html=True)

def sidebar_timeframe_selection():
    """Sidebar section 2: Timeframe Selection"""
    st.sidebar.markdown('<div class="sidebar-content">', unsafe_allow_html=True)
    st.sidebar.markdown("---")
    st.sidebar.title("📊 Timeframe Selector")
    
    # Get all files if not already loaded
    if not st.session_state.files_with_time:
        st.session_state.files_with_time = get_all_files_sorted()
    
    if st.session_state.files_with_time:
        st.sidebar.success(f"✅ Total Files: {len(st.session_state.files_with_time)}")
    
    # Timeframe selection
    timeframe = st.sidebar.radio(
        "Select Timeframe:",
        ["15 Minutes", "1 Hour", "per Day"],
        index=["15 Minutes", "1 Hour", "per Day"].index(st.session_state.timeframe)
    )
    st.session_state.timeframe = timeframe
    
    # Get available indices for selected timeframe
    if st.session_state.files_with_time:
        st.session_state.available_indices = get_timeframe_indices(
            st.session_state.files_with_time, 
            timeframe
        )
    
    st.sidebar.markdown('</div>', unsafe_allow_html=True)
    
    return timeframe

def sidebar_time_navigator():
    """Sidebar section 3: Time Navigator"""
    if not st.session_state.available_indices:
        return None, None, None
    
    st.sidebar.markdown('<div class="sidebar-content">', unsafe_allow_html=True)
    st.sidebar.markdown("---")
    st.sidebar.title("⏱️ Time Navigator")
    
    # Time navigation slider
    if len(st.session_state.available_indices) > 1:
        slider_position = st.sidebar.slider(
            "Navigate through time points",
            min_value=0,
            max_value=len(st.session_state.available_indices) - 1,
            value=st.session_state.slider_position,
            format="%d"
        )
        st.session_state.slider_position = slider_position
        current_index = st.session_state.available_indices[slider_position]
    else:
        current_index = st.session_state.available_indices[0] if st.session_state.available_indices else 0
        st.sidebar.info(f"Only one data point available")
    
    # Display current selection info
    if st.session_state.files_with_time and current_index < len(st.session_state.files_with_time):
        current_file, current_time = st.session_state.files_with_time[current_index]
        
        st.sidebar.markdown("---")
        st.sidebar.subheader("📅 Current Selection")
        st.sidebar.info(f"**Timeframe:** {st.session_state.timeframe}")
        st.sidebar.info(f"**Date:** {current_time.strftime('%Y-%m-%d')}")
        st.sidebar.info(f"**Time:** {current_time.strftime('%H:%M:%S')}")
        st.sidebar.info(f"**Position:** {st.session_state.slider_position + 1} of {len(st.session_state.available_indices)}")
        st.sidebar.info(f"**File Index:** {current_index + 1} of {len(st.session_state.files_with_time)}")
        
        st.sidebar.markdown('</div>', unsafe_allow_html=True)
        
        return current_file, current_index, current_time
    
    st.sidebar.markdown('</div>', unsafe_allow_html=True)
    return None, None, None

def sidebar_filters_and_views():
    """Sidebar section 4: Filters & Views"""
    st.sidebar.markdown('<div class="sidebar-content">', unsafe_allow_html=True)
    st.sidebar.markdown("---")
    st.sidebar.title("🔍 Filters & Views")
    
    # View mode selection
    view_mode = st.sidebar.selectbox(
        "Select View",
        ["By Percentage Change", "By Volume", "Alphabetical Order"],
        index=["By Percentage Change", "By Volume", "Alphabetical Order"].index(st.session_state.view_mode)
    )
    st.session_state.view_mode = view_mode
    
    # Map view options
    view_map = {
        "By Percentage Change": "percentage_filter",
        "By Volume": "volume_filter", 
        "Alphabetical Order": "alphabetical_sort"
    }
    st.session_state.current_view = view_map[view_mode]
    
    # Filter enable/disable toggle
    slider_enabled = st.sidebar.checkbox(
        "Enable Filter", 
        value=st.session_state.slider_enabled,
        help="Enable/disable the filter functionality"
    )
    st.session_state.slider_enabled = slider_enabled
    
    filter_params = {}
    
    # Percentage filter options
    if st.session_state.current_view == "percentage_filter":
        filter_direction = st.sidebar.selectbox(
            "Filter Type",
            options=["Both", "Up-Trend Stocks", "Down-Trend Stocks"],
            index=0,
            disabled=not slider_enabled
        )
        
        direction_map = {
            "Both": "both",
            "Up-Trend Stocks": "positive", 
            "Down-Trend Stocks": "negative"
        }
        
        if slider_enabled:
            threshold = st.sidebar.slider(
                "Percentage Change Threshold", 
                min_value=0.0, 
                max_value=10.0, 
                value=0.0, 
                step=0.1,
                help="Filter stocks with percentage change above this threshold"
            )
        else:
            threshold = 0.0
        
        filter_params = {
            "threshold": threshold,
            "direction": direction_map[filter_direction]
        }
    
    # Volume filter options
    elif st.session_state.current_view == "volume_filter":
        volume_sort = st.sidebar.selectbox(
            "Volume Sort",
            options=["High to Low", "Low to High"],
            index=0,
            disabled=not slider_enabled
        )
        
        sort_map = {
            "High to Low": "high_to_low",
            "Low to High": "low_to_high"
        }
        
        if slider_enabled:
            min_volume = st.sidebar.number_input(
                "Minimum Volume",
                min_value=0,
                value=0,
                step=100000,
                help="Enter minimum volume threshold (use 100,000+ steps for large volumes)"
            )
        else:
            min_volume = 0
        
        filter_params = {
            "volume_sort": sort_map[volume_sort],
            "min_volume": min_volume
        }
    
    # Alphabetical sort options
    else:
        alpha_order = st.sidebar.selectbox(
            "Alphabetical Order",
            options=["A to Z", "Z to A"],
            index=0
        )
        
        order_map = {
            "A to Z": "ascending",
            "Z to A": "descending"
        }
        
        filter_params = {
            "order": order_map[alpha_order]
        }
    
    st.sidebar.markdown('</div>', unsafe_allow_html=True)
    
    return filter_params

def load_and_process_data(current_file, current_index):
    """Load data and calculate volume difference"""
    if not current_file:
        return None
    
    # Load current data
    df_current, timestamp = load_csv_data(current_file)
    if df_current is None:
        return None
    
    # Load previous data for volume calculation
    df_previous = None
    if current_index > 0:
        previous_file_index = get_previous_file_index(st.session_state.available_indices, current_index)
        if previous_file_index is not None and previous_file_index < len(st.session_state.files_with_time):
            previous_file, _ = st.session_state.files_with_time[previous_file_index]
            df_previous, _ = load_csv_data(previous_file)
    
    # Calculate volume difference
    df_display = calculate_volume_difference(df_current, df_previous)
    
    return df_display

def apply_filters(df, view_mode, filter_params):
    """Apply filters based on view mode"""
    if df is None:
        return None
    
    if view_mode == "By Percentage Change":
        return filter_by_percentage(
            df, 
            threshold=filter_params.get("threshold", 0),
            direction=filter_params.get("direction", "both")
        )
    elif view_mode == "By Volume":
        return filter_by_volume(
            df,
            volume_sort=filter_params.get("volume_sort", "high_to_low"),
            min_volume=filter_params.get("min_volume", 0)
        )
    else:  # Alphabetical Order
        return sort_alphabetically(
            df, 
            order=filter_params.get("order", "ascending")
        )

def display_results(df, filtered_df):
    """Display the filtered results with tables and charts"""
    if df is None or filtered_df is None:
        st.warning("No data available. Please scrape data first.")
        return
    
    # Display metrics
    display_stock_metrics(filtered_df)
    
    # Display table with pagination
    st.markdown("### 📋 Stock Data")
    
    # UPDATED: Increased page size options
    page_size = st.selectbox("Rows per page", [25, 50, 100, 200, 300, 500], index=2)
    total_pages = max(1, (len(filtered_df) + page_size - 1) // page_size)
    
    page_number = st.number_input(
        "Page Number",
        min_value=1,
        max_value=total_pages,
        value=1,
        step=1
    )
    
    start_idx = (page_number - 1) * page_size
    end_idx = min(start_idx + page_size, len(filtered_df))
    
    # UPDATED: Show all data if page_size is large enough
    if page_size >= len(filtered_df):
        display_data = filtered_df.copy()
    else:
        display_data = filtered_df.iloc[start_idx:end_idx].copy()
    
    # Format numeric columns for display
    display_data_formatted = display_data.copy()
    numeric_columns = ['LDCP', 'Open', 'High', 'Low', 'Current', 'Change', 'Volume', 'Volume_Period']
    
    for col in numeric_columns:
        if col in display_data_formatted.columns:
            if col == 'Volume' or col == 'Volume_Period':
                display_data_formatted[col] = display_data_formatted[col].apply(
                    lambda x: f"{x:,.0f}" if pd.notna(x) else "N/A"
                )
            else:
                display_data_formatted[col] = display_data_formatted[col].apply(
                    lambda x: f"{x:.2f}" if pd.notna(x) else "N/A"
                )
    
    # Display with st.dataframe for better interactivity
    st.markdown('<div class="dataframe-container">', unsafe_allow_html=True)
    st.dataframe(
        display_data_formatted,
        use_container_width=True,
        height=min(800, (len(display_data) + 1) * 35 + 3)
    )
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Page info
    if page_size < len(filtered_df):
        st.write(f"**Page {page_number} of {total_pages} - Showing: {start_idx + 1}-{end_idx}**")
    else:
        st.write(f"**Showing all {len(display_data)} rows**")
    
    # Download button
    csv = filtered_df.to_csv(index=False)
    st.download_button(
        label="📥 Download Filtered Data (CSV)",
        data=csv,
        file_name=f"stock_data_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
        mime="text/csv",
        use_container_width=True
    )
    
    # Plotly Visualizations
    st.markdown("---")
    st.subheader("📈 Data Visualizations")
    
    # Volume plots
    if 'Volume' in df.columns and 'Symbol' in df.columns:
        fig_top, fig_bottom = create_volume_plots(df)
        if fig_top and fig_bottom:
            col1, col2 = st.columns(2)
            with col1:
                st.plotly_chart(fig_top, use_container_width=True)
            with col2:
                st.plotly_chart(fig_bottom, use_container_width=True)
    
    # Performance plot
    if 'Change(%)' in df.columns and 'Volume' in df.columns:
        fig_performance = create_performance_plot(df)
        if fig_performance:
            st.plotly_chart(fig_performance, use_container_width=True)
    
    # Top gainers and losers
    if st.session_state.current_view == "percentage_filter" and 'Change(%)' in df.columns:
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📈 UP Trending Stocks")
            top_gainers = df.nlargest(5, 'Change(%)')[['Symbol', 'Current', 'Change(%)', 'Volume']]
            for _, stock in top_gainers.iterrows():
                with st.container():
                    st.markdown(f"""
                    <div class="stock-card">
                        <strong>{stock['Symbol']}</strong><br>
                        Price: {stock['Current']:.2f} | 
                        Change: <span class="positive-change">+{stock['Change(%)']:.2f}%</span><br>
                        Volume: {stock['Volume']:,.0f}
                    </div>
                    """, unsafe_allow_html=True)
        
        with col2:
            st.subheader("📉 Down Trending Stocks")
            top_losers = df.nsmallest(5, 'Change(%)')[['Symbol', 'Current', 'Change(%)', 'Volume']]
            for _, stock in top_losers.iterrows():
                with st.container():
                    st.markdown(f"""
                    <div class="stock-card">
                        <strong>{stock['Symbol']}</strong><br>
                        Price: {stock['Current']:.2f} | 
                        Change: <span class="negative-change">{stock['Change(%)']:.2f}%</span><br>
                        Volume: {stock['Volume']:,.0f}
                    </div>
                    """, unsafe_allow_html=True)

def welcome_message():
    """Display welcome message when no data is loaded"""
    st.markdown("""
    <div class="info-box">
        <h3>👋 Welcome to PSX Stock Analyzer Pro!</h3>
        <p>This advanced application combines timeframe analysis with powerful filtering.</p>
        <p><strong>How to use:</strong></p>
        <ol>
            <li>Click <strong>"Scrape PSX Data"</strong> button to collect latest stock data</li>
            <li>Select your <strong>timeframe</strong> (15 Min / 1 Hour / per Day)</li>
            <li>Use the <strong>time navigator</strong> to browse through historical data</li>
            <li>Choose your <strong>view mode</strong> (Percentage / Volume / Alphabetical)</li>
            <li>Apply filters and explore the data with interactive charts</li>
        </ol>
        <p><strong>Key Features:</strong></p>
        <ul>
            <li>📊 Timeframe-based volume difference calculation</li>
            <li>⏱️ Historical data navigation</li>
            <li>🎯 Advanced filtering and sorting options</li>
            <li>📈 Interactive data visualizations</li>
            <li>💾 Data export functionality</li>
            <li>🎨 Beautiful animations and UI</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

def main():
    """Main application controller"""
    # Initialize session state
    initialize_session_state()
    
    # Display header
    display_header()
    
    # Sidebar sections
    sidebar_data_source()
    timeframe = sidebar_timeframe_selection()
    current_file, current_index, current_time = sidebar_time_navigator()
    filter_params = sidebar_filters_and_views()
    
    # Check if we have enough data for per Day view
    if timeframe == "per Day" and not st.session_state.available_indices:
        st.error("❌ per Day view requires at least 48 files. Currently have: " + str(len(st.session_state.files_with_time)))
        st.info("Please wait for more data to be collected or select a different timeframe.")
        return
    
    # Load and process data
    if current_file:
        df = load_and_process_data(current_file, st.session_state.slider_position)
        
        if df is not None:
            # Apply filters based on view mode
            filtered_df = apply_filters(df, st.session_state.view_mode, filter_params)
            
            # Display results
            if filtered_df is not None and len(filtered_df) > 0:
                display_results(df, filtered_df)
            else:
                st.warning("🤷‍♂️ No stocks match the filter criteria")
            
            # Show last update info
            if current_time:
                st.sidebar.markdown("---")
                st.sidebar.info(
                    f"**Last Update:**\n"
                    f"{current_time.strftime('%Y-%m-%d %H:%M:%S')}"
                )
        else:
            welcome_message()
    else:
        welcome_message()
    
    # Auto-refresh logic
    if st.session_state.auto_refresh:
        time.sleep(30)
        st.rerun()

if __name__ == "__main__":
    main()