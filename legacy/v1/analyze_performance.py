import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime
import os

CSV_FILE = 'memory_game_scores.csv'

def load_data():
    """Load the CSV data"""
    if not os.path.exists(CSV_FILE):
        print(f"Error: {CSV_FILE} not found!")
        return None
    
    try:
        df = pd.read_csv(CSV_FILE)
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])
        return df
    except Exception as e:
        print(f"Error loading data: {e}")
        return None

def generate_performance_report(df):
    """Generate a comprehensive performance report"""
    print("\n" + "="*60)
    print("MEMORY GAME PERFORMANCE REPORT")
    print("="*60)
    
    # Overall statistics
    print("\n📊 OVERALL STATISTICS")
    print(f"   Total Games Played: {len(df)}")
    print(f"   Date Range: {df['Timestamp'].min().date()} to {df['Timestamp'].max().date()}")
    print(f"   Average Score: {df['Score'].mean():.2f}")
    print(f"   Highest Score Ever: {df['Score'].max()}")
    print(f"   Lowest Score: {df['Score'].min()}")
    print(f"   Median Score: {df['Score'].median():.1f}")
    
    # Recent performance (last 10 games)
    recent_df = df.tail(10)
    print("\n📈 RECENT PERFORMANCE (Last 10 Games)")
    print(f"   Average Score: {recent_df['Score'].mean():.2f}")
    print(f"   Best Recent Score: {recent_df['Score'].max()}")
    print(f"   Consistency (Std Dev): {recent_df['Score'].std():.2f}")
    
    # Check for enhanced metrics
    if 'Session_Length_Seconds' in df.columns:
        valid_sessions = df[df['Session_Length_Seconds'] > 0]
        if len(valid_sessions) > 0:
            print("\n⏱️  SESSION METRICS")
            print(f"   Average Session Length: {valid_sessions['Session_Length_Seconds'].mean():.1f} seconds")
            print(f"   Total Time Played: {valid_sessions['Session_Length_Seconds'].sum()/60:.1f} minutes")
            
        if 'Avg_Reaction_Time_MS' in df.columns:
            valid_reactions = df[df['Avg_Reaction_Time_MS'] > 0]
            if len(valid_reactions) > 0:
                print("\n⚡ REACTION TIME METRICS")
                print(f"   Average Reaction Time: {valid_reactions['Avg_Reaction_Time_MS'].mean():.0f} ms")
                print(f"   Best Reaction Time: {valid_reactions['Min_Reaction_Time_MS'].min():.0f} ms")
                print(f"   Slowest Reaction Time: {valid_reactions['Max_Reaction_Time_MS'].max():.0f} ms")
    
    # Performance by day of week
    df['DayOfWeek'] = df['Timestamp'].dt.day_name()
    day_performance = df.groupby('DayOfWeek')['Score'].agg(['mean', 'count']).round(2)
    if len(day_performance) > 1:
        print("\n📅 PERFORMANCE BY DAY OF WEEK")
        for day, row in day_performance.iterrows():
            if row['count'] > 0:
                print(f"   {day}: Avg {row['mean']:.1f} ({int(row['count'])} games)")
    
    # Score distribution
    print("\n📊 SCORE DISTRIBUTION")
    score_counts = df['Score'].value_counts().sort_index()
    for score, count in score_counts.items():
        percentage = (count / len(df)) * 100
        bar = '█' * int(percentage / 2)
        print(f"   Level {score}: {bar} {count} games ({percentage:.1f}%)")
    
    # Improvement trend
    if len(df) >= 10:
        first_half_avg = df.head(len(df)//2)['Score'].mean()
        second_half_avg = df.tail(len(df)//2)['Score'].mean()
        improvement = second_half_avg - first_half_avg
        
        print("\n📈 OVERALL IMPROVEMENT")
        print(f"   First Half Average: {first_half_avg:.2f}")
        print(f"   Second Half Average: {second_half_avg:.2f}")
        if improvement > 0:
            print(f"   Improvement: +{improvement:.2f} levels ({(improvement/first_half_avg*100):.1f}% better) 🎉")
        elif improvement < 0:
            print(f"   Change: {improvement:.2f} levels")
        else:
            print(f"   Stable performance")
    
    print("\n" + "="*60)

def plot_performance_over_time(df):
    """Create visualizations of performance trends"""
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    fig.suptitle('Memory Game Performance Analysis', fontsize=16, fontweight='bold')
    
    # Plot 1: Scores over time
    axes[0, 0].plot(df.index, df['Score'], marker='o', linestyle='-', linewidth=1, markersize=4)
    axes[0, 0].set_title('Scores Over Time')
    axes[0, 0].set_xlabel('Game Number')
    axes[0, 0].set_ylabel('Score (Level Reached)')
    axes[0, 0].grid(True, alpha=0.3)
    
    # Add trend line
    z = np.polyfit(df.index, df['Score'], 1)
    p = np.poly1d(z)
    axes[0, 0].plot(df.index, p(df.index), "r--", alpha=0.8, label=f'Trend')
    axes[0, 0].legend()
    
    # Plot 2: Score distribution
    axes[0, 1].hist(df['Score'], bins=range(df['Score'].min(), df['Score'].max()+2), 
                    edgecolor='black', alpha=0.7)
    axes[0, 1].set_title('Score Distribution')
    axes[0, 1].set_xlabel('Score (Level Reached)')
    axes[0, 1].set_ylabel('Frequency')
    axes[0, 1].grid(True, alpha=0.3)
    
    # Plot 3: Moving average
    window_size = min(5, len(df))
    df['Moving_Avg'] = df['Score'].rolling(window=window_size).mean()
    axes[1, 0].plot(df.index, df['Score'], alpha=0.3, label='Individual Scores')
    axes[1, 0].plot(df.index, df['Moving_Avg'], linewidth=2, label=f'{window_size}-Game Moving Average')
    axes[1, 0].set_title('Performance Trend (Moving Average)')
    axes[1, 0].set_xlabel('Game Number')
    axes[1, 0].set_ylabel('Score')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)
    
    # Plot 4: Reaction time over time (if available)
    if 'Avg_Reaction_Time_MS' in df.columns and df['Avg_Reaction_Time_MS'].sum() > 0:
        valid_reactions = df[df['Avg_Reaction_Time_MS'] > 0]
        axes[1, 1].plot(valid_reactions.index, valid_reactions['Avg_Reaction_Time_MS'], 
                       marker='o', linestyle='-', color='green')
        axes[1, 1].set_title('Average Reaction Time Over Time')
        axes[1, 1].set_xlabel('Game Number')
        axes[1, 1].set_ylabel('Reaction Time (ms)')
        axes[1, 1].grid(True, alpha=0.3)
    else:
        axes[1, 1].text(0.5, 0.5, 'Reaction time data\nnot available yet\n\n(Use enhanced script)', 
                       ha='center', va='center', fontsize=12)
        axes[1, 1].set_title('Average Reaction Time')
    
    plt.tight_layout()
    plt.savefig('memory_game_analysis.png', dpi=150, bbox_inches='tight')
    print("\n📊 Performance charts saved as 'memory_game_analysis.png'")
    plt.show()

def generate_weekly_summary(df):
    """Generate a weekly performance summary"""
    df['Week'] = df['Timestamp'].dt.to_period('W')
    weekly = df.groupby('Week').agg({
        'Score': ['mean', 'max', 'count'],
        'Avg_Reaction_Time_MS': 'mean' if 'Avg_Reaction_Time_MS' in df.columns else lambda x: 0
    }).round(2)
    
    print("\n📅 WEEKLY PERFORMANCE SUMMARY")
    print("-" * 60)
    for week, row in weekly.iterrows():
        print(f"Week of {week.start_time.date()}:")
        print(f"   Games Played: {int(row['Score']['count'])}")
        print(f"   Average Score: {row['Score']['mean']:.1f}")
        print(f"   Best Score: {int(row['Score']['max'])}")
        if 'Avg_Reaction_Time_MS' in df.columns and row['Avg_Reaction_Time_MS']['mean'] > 0:
            print(f"   Avg Reaction: {row['Avg_Reaction_Time_MS']['mean']:.0f} ms")
        print()

def main():
    """Main analysis function"""
    print("Loading data...")
    df = load_data()
    
    if df is None or len(df) == 0:
        print("No data to analyze!")
        return
    
    # Generate text report
    generate_performance_report(df)
    
    # Generate weekly summary if enough data
    if len(df) > 5:
        generate_weekly_summary(df)
    
    # Create visualizations
    try:
        plot_performance_over_time(df)
    except Exception as e:
        print(f"\n⚠️  Could not generate charts: {e}")
        print("Make sure you have matplotlib and numpy installed:")
        print("   pip3 install matplotlib numpy pandas")

if __name__ == "__main__":
    main()
