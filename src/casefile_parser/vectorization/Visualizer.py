"""
Visualizer Module

This module provides minimalist visualization components for analyzing
vectorized case file data. It includes methods for creating bar charts,
histograms, spiral projections, and combined missing values/data types
visualizations.

Classes:
    Visualizer: Static methods for data visualization
"""

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np


class Visualizer:
    """Minimalist visualization components."""

    @staticmethod
    def bar_chart(data, title, xlabel="", ylabel="", color='steelblue', horizontal=False, threshold=None):
        """Generic bar chart with optional threshold line."""
        fig, ax = plt.subplots(figsize=(10, 5))

        if isinstance(data, dict):
            keys, values = list(data.keys()), list(data.values())
        elif isinstance(data, pd.Series):
            keys, values = data.index.tolist(), data.values.tolist()
        else:  # DataFrame
            keys = data.iloc[:, 0].tolist()
            values = data.iloc[:, 1].tolist()

        if horizontal:
            bars = ax.barh(keys, values, color=color, edgecolor='black')
            ax.set_xlabel(xlabel or 'Value')
        else:
            bars = ax.bar(keys, values, color=color, edgecolor='black')
            ax.set_ylabel(ylabel or 'Value')
            plt.xticks(rotation=45, ha='right')

        # Add value labels on bars
        for bar in bars:
            height = bar.get_height() if not horizontal else bar.get_width()
            ax.text(bar.get_x() + bar.get_width()/2. if not horizontal else height,
                    height if not horizontal else bar.get_y() + bar.get_height()/2.,
                    f'{int(height)}' if height > 1 else f'{height:.1f}',
                    ha='center' if not horizontal else 'left',
                    va='bottom' if not horizontal else 'center', fontsize=9)

        if threshold:
            line_func = ax.axhline if horizontal else ax.axvline
            line_func(threshold, color='red', linestyle='--', alpha=0.7, label=f'Threshold: {threshold}')
            ax.legend()

        ax.set_title(title, fontsize=12, fontweight='bold')
        plt.tight_layout()
        plt.show()

    @staticmethod
    def multi_hist(data_dict, title_prefix="", cols=3):
        """Combined histogram for multiple numeric distributions."""
        num_plots = len(data_dict)
        if num_plots == 0:
            return

        rows = (num_plots + cols - 1) // cols
        fig, axes = plt.subplots(rows, cols, figsize=(5*cols, 4*rows), squeeze=False)
        axes = axes.flatten()

        colors = ['steelblue', 'coral', 'lightgreen', 'mediumpurple', 'orange']

        for idx, (name, data) in enumerate(data_dict.items()):
            if idx >= len(axes):
                break

            ax = axes[idx]
            if isinstance(data, dict):
                values = data.get('values', [])
                bins = data.get('bins', 20)
            else:
                values = data
                bins = 20

            if len(values) > 0:
                ax.hist(values, bins=bins, color=colors[idx % len(colors)],
                       edgecolor='black', alpha=0.7)
                ax.set_title(f'{title_prefix} {name}', fontsize=10)
                ax.set_xlabel(name, fontsize=9)
                ax.set_ylabel('Frequency', fontsize=9)

                # Add mean line
                if len(values) > 0:
                    mean_val = np.mean(values)
                    ax.axvline(mean_val, color='red', linestyle='--', linewidth=1, alpha=0.7)

        # Hide unused subplots
        for idx in range(num_plots, len(axes)):
            axes[idx].axis('off')

        plt.tight_layout()
        plt.show()

    @staticmethod
    def spiral_projection(df, col_prefix, title="Spiral Projection"):
        """Visualize spiral vectorization with combined start/end view."""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

        # Helper to format column names
        def col(infix, suffix):
            return f"{col_prefix}_{infix}_{suffix}"

        # Combined linear distribution
        linear_data = pd.concat([
            df[col('start', 'linear_t')].dropna(),
            df[col('end', 'linear_t')].dropna()
        ])

        ax1.hist(linear_data, bins=20, color='steelblue', edgecolor='black', alpha=0.7)
        ax1.set_xlabel('Linear Time')
        ax1.set_title(f'{title}: Linear Component')
        ax1.axvline(linear_data.mean(), color='red', linestyle='--',
                   label=f'Mean: {linear_data.mean():.0f}')
        ax1.legend()

        # Combined angular projection
        for prefix, color, alpha in [('start', 'blue', 0.5), ('end', 'red', 0.5)]:
            x = df[col(prefix, 'angular_x')].dropna()
            y = df[col(prefix, 'angular_y')].dropna()
            ax2.scatter(x, y, s=50, alpha=alpha, c=color, label=prefix.capitalize())

        circle = plt.Circle((0, 0), 1, fill=False, color='gray', linestyle='--', linewidth=1)
        ax2.add_patch(circle)
        ax2.set_xlabel('Angular X')
        ax2.set_ylabel('Angular Y')
        ax2.set_title(f'{title}: Angular Projection')
        ax2.set_xlim(-1.2, 1.2)
        ax2.set_ylim(-1.2, 1.2)
        ax2.set_aspect('equal')
        ax2.grid(True, alpha=0.3)
        ax2.legend()

        plt.tight_layout()
        plt.show()

    @staticmethod
    def missing_and_dtypes(df, threshold=50):
        """Combined missing values and data types visualization."""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

        # Missing values
        missing = df.isnull().sum()
        missing_pct = (missing / len(df) * 100).round(1)
        missing_df = pd.DataFrame({'col': missing.index, 'pct': missing_pct.values})
        missing_df = missing_df[missing_df['pct'] > 0].sort_values('pct', ascending=False).head(10)

        if len(missing_df) > 0:
            ax1.barh(missing_df['col'], missing_df['pct'], color='coral')
            ax1.axvline(threshold, color='red', linestyle='--', alpha=0.7)
            ax1.set_xlabel('Missing %')
            ax1.set_title(f'Top Missing Values (>{threshold}%: {(missing_pct > threshold).sum()})')
        else:
            ax1.text(0.5, 0.5, '✓ No missing values', ha='center', va='center', fontsize=14)
            ax1.set_title('Missing Values')

        # Data types pie
        dtype_counts = df.dtypes.value_counts()
        ax2.pie(dtype_counts.values, labels=dtype_counts.index, autopct='%1.1f%%',
                colors=plt.cm.Set3.colors, startangle=90)
        ax2.set_title('Data Types Distribution')

        plt.tight_layout()
        plt.show()

        print(f"Dataset: {len(df)} rows × {len(df.columns)} cols | "
              f"Missing: {(missing > 0).sum()}/{len(df.columns)} cols | "
              f"Numeric: {len(df.select_dtypes(include=[np.number]).columns)} cols")

    @staticmethod
    def pca_scatter(df, pc1='PC1', pc2='PC2', color_by=None, title='PCA Projection'):
        """
        Visualize PCA projection as a 2D scatter plot.

        Args:
            df: DataFrame containing PCA components
            pc1: Name of first principal component column
            pc2: Name of second principal component column
            color_by: Optional column name to color points by
            title: Plot title
        """
        fig, ax = plt.subplots(figsize=(10, 8))

        if color_by and color_by in df.columns:
            # Color by categorical variable
            unique_values = df[color_by].unique()
            colors = plt.cm.Set3(np.linspace(0, 1, len(unique_values)))

            for idx, value in enumerate(unique_values):
                mask = df[color_by] == value
                ax.scatter(
                    df.loc[mask, pc1],
                    df.loc[mask, pc2],
                    c=[colors[idx]],
                    label=str(value),
                    s=100,
                    alpha=0.6,
                    edgecolors='black'
                )
            ax.legend(title=color_by, bbox_to_anchor=(1.05, 1), loc='upper left')
        else:
            # No coloring
            ax.scatter(df[pc1], df[pc2], s=100, alpha=0.6, c='steelblue', edgecolors='black')

        ax.set_xlabel(f'{pc1}', fontsize=12)
        ax.set_ylabel(f'{pc2}', fontsize=12)
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.axhline(0, color='gray', linestyle='--', linewidth=1, alpha=0.5)
        ax.axvline(0, color='gray', linestyle='--', linewidth=1, alpha=0.5)

        plt.tight_layout()
        plt.show()
