# modules/visualizations.py
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd

def display_stock_metrics(df):
    """Display key stock market metrics"""
    if df is None:
        return
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric("Total Stocks", len(df))
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        gainers = len(df[df['Change(%)'] > 0]) if 'Change(%)' in df.columns else "N/A"
        st.metric("Gaining Stocks", gainers)
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col3:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        losers = len(df[df['Change(%)'] < 0]) if 'Change(%)' in df.columns else "N/A"
        st.metric("Losing Stocks", losers)
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col4:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        unchanged = len(df[df['Change(%)'] == 0]) if 'Change(%)' in df.columns else "N/A"
        st.metric("Unchanged", unchanged)
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col5:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        total_volume = f"{df['Volume'].sum():,}" if 'Volume' in df.columns else "N/A"
        st.metric("Total Volume", total_volume)
        st.markdown('</div>', unsafe_allow_html=True)

def create_volume_plots(df):
    """Create Plotly volume visualization plots"""
    if df is None or 'Volume' not in df.columns or 'Symbol' not in df.columns:
        return None, None
    
    # Top 10 stocks by volume
    top_10_volume = df.nlargest(10, 'Volume')[['Symbol', 'Volume']]
    
    fig_top = px.bar(
        top_10_volume, 
        x='Symbol', 
        y='Volume',
        title='📊 Top 10 Stocks by Volume',
        color='Volume',
        color_continuous_scale='Greens'
    )
    fig_top.update_layout(
        xaxis_title='Stock Symbol',
        yaxis_title='Volume',
        showlegend=False
    )
    
    # Bottom 10 stocks by volume (excluding zeros)
    non_zero_volume = df[df['Volume'] > 0]
    if len(non_zero_volume) >= 10:
        bottom_10_volume = non_zero_volume.nsmallest(10, 'Volume')[['Symbol', 'Volume']]
    else:
        bottom_10_volume = non_zero_volume.nsmallest(len(non_zero_volume), 'Volume')[['Symbol', 'Volume']]
    
    fig_bottom = px.bar(
        bottom_10_volume, 
        x='Symbol', 
        y='Volume',
        title='📊 Bottom 10 Stocks by Volume',
        color='Volume',
        color_continuous_scale='Reds'
    )
    fig_bottom.update_layout(
        xaxis_title='Stock Symbol',
        yaxis_title='Volume',
        showlegend=False
    )
    
    return fig_top, fig_bottom

def create_performance_plot(df):
    """Create performance scatter plot"""
    if df is None or 'Change(%)' not in df.columns or 'Volume' not in df.columns:
        return None
    
    fig = px.scatter(
        df,
        x='Volume',
        y='Change(%)',
        size='Current',
        color='Change(%)',
        hover_name='Symbol',
        title='📈 Stock Performance: Change(%) vs Volume',
        color_continuous_scale='RdYlGn',
        size_max=20
    )
    fig.update_layout(
        xaxis_title='Volume (Log Scale)',
        yaxis_title='Change (%)'
    )
    fig.update_xaxes(type="log")
    
    return fig