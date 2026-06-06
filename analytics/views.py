import uuid
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from django.conf import settings
from django.shortcuts import render


DATA_FILE = settings.BASE_DIR / 'data' / 'tax_data.csv'
IMAGE_DIR = settings.BASE_DIR / 'static' / 'images'


def load_dataset():
    df = pd.read_csv(DATA_FILE)
    df['payment_date'] = pd.to_datetime(df['payment_date'], errors='coerce')
    df['due_date'] = pd.to_datetime(df['due_date'], errors='coerce')
    numeric_cols = [
        'property_area_sqft', 'tax_amount', 'tax_paid', 'pending_amount',
        'year', 'penalty_amount', 'discount_applied'
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    return df


def apply_filters(df, params):
    filtered = df.copy()
    zone = params.get('zone')
    property_type = params.get('property_type')
    payment_status = params.get('payment_status')
    payment_mode = params.get('payment_mode')
    year = params.get('year')
    start_date = params.get('start_date')
    end_date = params.get('end_date')

    if zone:
        filtered = filtered[filtered['zone'] == zone]
    if property_type:
        filtered = filtered[filtered['property_type'] == property_type]
    if payment_status:
        filtered = filtered[filtered['payment_status'] == payment_status]
    if payment_mode:
        filtered = filtered[filtered['payment_mode'] == payment_mode]
    if year:
        filtered = filtered[filtered['year'] == int(year)]
    if start_date:
        filtered = filtered[filtered['payment_date'] >= pd.to_datetime(start_date)]
    if end_date:
        filtered = filtered[filtered['payment_date'] <= pd.to_datetime(end_date)]
    return filtered


def top_10_plus_others(series):
    series = series.sort_values(ascending=False)
    if len(series) > 10:
        top = series.iloc[:10].copy()
        top.loc['Others'] = series.iloc[10:].sum()
        return top
    return series


def save_chart(fig, prefix):
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    filename = f'{prefix}_{uuid.uuid4().hex[:8]}.png'
    full_path = IMAGE_DIR / filename
    fig.tight_layout()
    fig.savefig(full_path, dpi=120, bbox_inches='tight')
    plt.close(fig)
    return f'images/{filename}'


def create_charts(df):
    if df.empty:
        empty_df = pd.DataFrame({'Label': ['No Data'], 'Value': [0]})
        # zone bar
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.bar(empty_df['Label'], empty_df['Value'], label='Tax Collection')
        ax.set_title('Tax Collection by Zone')
        ax.set_xlabel('Zone')
        ax.set_ylabel('Collected Tax')
        ax.legend()
        zone_chart = save_chart(fig, 'zone_collection')

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.plot([0], [0], marker='o', label='Collected Tax')
        ax.set_title('Tax Collection Over Time')
        ax.set_xlabel('Payment Date')
        ax.set_ylabel('Collected Tax')
        ax.legend()
        time_chart = save_chart(fig, 'collection_over_time')

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.bar(empty_df['Label'], empty_df['Value'], label='Tax Amount')
        ax.set_title('Top 10 Properties by Tax Amount')
        ax.set_xlabel('Property ID')
        ax.set_ylabel('Tax Amount')
        ax.legend()
        top_chart = save_chart(fig, 'top_properties')

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.scatter([0], [0], label='Properties')
        ax.set_title('Penalty Amount vs Pending Amount')
        ax.set_xlabel('Penalty Amount')
        ax.set_ylabel('Pending Amount')
        ax.legend()
        scatter_chart = save_chart(fig, 'penalty_vs_pending')
        return {
            'zone_chart': zone_chart,
            'time_chart': time_chart,
            'top_chart': top_chart,
            'scatter_chart': scatter_chart,
        }

    zone_collection = df.groupby('zone', as_index=True)['tax_paid'].sum()
    zone_collection = top_10_plus_others(zone_collection)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(zone_collection.index.astype(str), zone_collection.values, label='Tax Collection')
    ax.set_title('Tax Collection by Zone')
    ax.set_xlabel('Zone')
    ax.set_ylabel('Collected Tax')
    ax.tick_params(axis='x', rotation=25)
    ax.legend()
    zone_chart = save_chart(fig, 'zone_collection')

    over_time = df.dropna(subset=['payment_date']).copy()
    over_time = over_time.sort_values('payment_date')

    unique_days = over_time['payment_date'].dt.date.nunique()
    if unique_days > 31:
        over_time = over_time.groupby(over_time['payment_date'].dt.to_period('M'))['tax_paid'].sum()
        x_labels = [str(period) for period in over_time.index]
        x_title = 'Month'
    else:
        over_time = over_time.groupby(over_time['payment_date'].dt.date)['tax_paid'].sum()
        x_labels = [str(day) for day in over_time.index]
        x_title = 'Payment Date'

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(range(len(over_time)), over_time.values, linewidth=2, label='Collected Tax')
    ax.set_title('Tax Collection Over Time')
    ax.set_xlabel(x_title)
    ax.set_ylabel('Collected Tax')

    if len(x_labels) > 12:
        tick_positions = np.linspace(0, len(x_labels) - 1, 12, dtype=int)
        tick_positions = np.unique(tick_positions)
        tick_labels = [x_labels[idx] for idx in tick_positions]
        ax.set_xticks(tick_positions)
        ax.set_xticklabels(tick_labels, rotation=30, ha='right')
    else:
        ax.set_xticks(range(len(x_labels)))
        ax.set_xticklabels(x_labels, rotation=30, ha='right')

    ax.legend()
    time_chart = save_chart(fig, 'collection_over_time')

    top_properties = df.groupby('property_id', as_index=True)['tax_amount'].sum()
    top_properties = top_10_plus_others(top_properties)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(top_properties.index.astype(str), top_properties.values, label='Tax Amount')
    ax.set_title('Top 10 Properties by Tax Amount')
    ax.set_xlabel('Property ID')
    ax.set_ylabel('Tax Amount')
    ax.tick_params(axis='x', rotation=40)
    ax.legend()
    top_chart = save_chart(fig, 'top_properties')

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.scatter(df['penalty_amount'], df['pending_amount'], label='Properties')
    ax.set_title('Penalty Amount vs Pending Amount')
    ax.set_xlabel('Penalty Amount')
    ax.set_ylabel('Pending Amount')
    ax.legend()
    scatter_chart = save_chart(fig, 'penalty_vs_pending')

    return {
        'zone_chart': zone_chart,
        'time_chart': time_chart,
        'top_chart': top_chart,
        'scatter_chart': scatter_chart,
    }


def dashboard_view(request):
    df = load_dataset()
    filtered_df = apply_filters(df, request.GET)
    chart_paths = create_charts(filtered_df)

    total_tax = float(np.sum(filtered_df['tax_amount'])) if not filtered_df.empty else 0.0
    total_collected = float(np.sum(filtered_df['tax_paid'])) if not filtered_df.empty else 0.0
    total_pending = float(np.sum(filtered_df['pending_amount'])) if not filtered_df.empty else 0.0
    average_tax = float(np.mean(filtered_df['tax_amount'])) if not filtered_df.empty else 0.0

    table_rows = filtered_df.sort_values(['payment_date', 'property_id'], ascending=[False, True]).head(15)
    table_rows = table_rows.fillna('')
    table_records = table_rows.to_dict(orient='records')

    context = {
        'title': 'Municipal Tax Collection Analytics System',
        'filters': {
            'zones': sorted(df['zone'].dropna().unique().tolist()),
            'property_types': sorted(df['property_type'].dropna().unique().tolist()),
            'payment_statuses': sorted(df['payment_status'].dropna().unique().tolist()),
            'payment_modes': sorted(df['payment_mode'].dropna().unique().tolist()),
            'years': sorted(df['year'].dropna().astype(int).unique().tolist()),
        },
        'selected': {
            'zone': request.GET.get('zone', ''),
            'property_type': request.GET.get('property_type', ''),
            'payment_status': request.GET.get('payment_status', ''),
            'payment_mode': request.GET.get('payment_mode', ''),
            'year': request.GET.get('year', ''),
            'start_date': request.GET.get('start_date', ''),
            'end_date': request.GET.get('end_date', ''),
        },
        'summary': {
            'total_tax': round(total_tax, 2),
            'total_collected': round(total_collected, 2),
            'total_pending': round(total_pending, 2),
            'average_tax': round(average_tax, 2),
            'record_count': int(filtered_df.shape[0]),
        },
        'charts': chart_paths,
        'rows': table_records,
    }
    return render(request, 'analytics/dashboard.html', context)
