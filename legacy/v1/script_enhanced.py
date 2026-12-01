import serial
import csv
import datetime
import os
import time

# Configuration
SERIAL_PORT = '/dev/cu.usbmodem2101'  # Change this to your Arduino port
BAUD_RATE = 9600
CSV_FILE = 'memory_game_scores.csv'

class GameSession:
    """Track data for a single game session"""
    def __init__(self):
        self.session_start = None
        self.session_end = None
        self.highest_level = 0
        self.total_attempts = 0
        self.reaction_times = []
        self.levels_reached = []
        self.game_active = False
        
    def start_session(self):
        """Start a new game session"""
        self.session_start = datetime.datetime.now()
        self.game_active = True
        self.highest_level = 0
        self.total_attempts = 0
        self.reaction_times = []
        self.levels_reached = []
        print(f"\nNew session started at {self.session_start.strftime('%H:%M:%S')}")
        
    def end_session(self):
        """End the current game session"""
        if self.game_active:
            self.session_end = datetime.datetime.now()
            self.game_active = False
            return True
        return False
    
    def get_session_length(self):
        """Get session length in seconds"""
        if self.session_start and self.session_end:
            return (self.session_end - self.session_start).total_seconds()
        return 0
    
    def get_average_reaction_time(self):
        """Calculate average reaction time"""
        if self.reaction_times:
            return sum(self.reaction_times) / len(self.reaction_times)
        return 0
    
    def update_highest_level(self, level):
        """Update highest level if current level is higher"""
        if level > self.highest_level:
            self.highest_level = level

def initialize_csv():
    """Create CSV file with headers if it doesn't exist"""
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, 'w', newline='') as file:
            writer = csv.writer(file)
            writer.writerow([
                'Timestamp', 
                'Score', 
                'Date', 
                'Time',
                'Session_Length_Seconds',
                'Highest_Level',
                'Total_Attempts',
                'Avg_Reaction_Time_MS',
                'Min_Reaction_Time_MS',
                'Max_Reaction_Time_MS',
                'Levels_Completed'
            ])
        print(f"Created new CSV file: {CSV_FILE}")
    else:
        print(f"Using existing CSV file: {CSV_FILE}")

def log_session(session):
    """Append session data to CSV file"""
    now = datetime.datetime.now()
    timestamp = now.strftime('%Y-%m-%d %H:%M:%S')
    date = now.strftime('%Y-%m-%d')
    time_str = now.strftime('%H:%M:%S')
    
    session_length = session.get_session_length()
    avg_reaction = session.get_average_reaction_time()
    min_reaction = min(session.reaction_times) if session.reaction_times else 0
    max_reaction = max(session.reaction_times) if session.reaction_times else 0
    levels_str = ','.join(map(str, session.levels_reached))
    
    with open(CSV_FILE, 'a', newline='') as file:
        writer = csv.writer(file)
        writer.writerow([
            timestamp,
            session.highest_level,
            date,
            time_str,
            round(session_length, 2),
            session.highest_level,
            session.total_attempts,
            round(avg_reaction, 2),
            round(min_reaction, 2),
            round(max_reaction, 2),
            levels_str
        ])
    
    print(f"\n📊 Session Summary:")
    print(f"   Duration: {session_length:.1f} seconds")
    print(f"   Highest Level: {session.highest_level}")
    print(f"   Total Attempts: {session.total_attempts}")
    print(f"   Avg Reaction Time: {avg_reaction:.0f} ms")
    if session.reaction_times:
        print(f"   Reaction Time Range: {min_reaction:.0f} - {max_reaction:.0f} ms")
    print(f"   Levels Completed: {levels_str}")
    print(f"✓ Logged to {CSV_FILE}\n")

def analyze_trends(num_recent=10):
    """Analyze recent performance trends"""
    try:
        with open(CSV_FILE, 'r') as file:
            reader = csv.DictReader(file)
            rows = list(reader)
            
            if len(rows) < 2:
                print("Not enough data for trend analysis yet.")
                return
            
            recent = rows[-num_recent:] if len(rows) >= num_recent else rows
            
            scores = [int(row['Score']) for row in recent if row['Score'].isdigit()]
            
            if scores:
                avg_score = sum(scores) / len(scores)
                max_score = max(scores)
                
                print(f"\n📈 Performance Trends (Last {len(recent)} sessions):")
                print(f"   Average Score: {avg_score:.1f}")
                print(f"   Best Score: {max_score}")
                print(f"   Score Range: {min(scores)} - {max_score}")
                
                # Check if there are reaction times (new format)
                if 'Avg_Reaction_Time_MS' in recent[-1] and recent[-1]['Avg_Reaction_Time_MS']:
                    reaction_times = [float(row['Avg_Reaction_Time_MS']) 
                                     for row in recent 
                                     if row.get('Avg_Reaction_Time_MS') and 
                                     row['Avg_Reaction_Time_MS'] != '0']
                    if reaction_times:
                        avg_reaction = sum(reaction_times) / len(reaction_times)
                        print(f"   Average Reaction Time: {avg_reaction:.0f} ms")
                
                # Simple trend indicator
                if len(scores) >= 3:
                    recent_avg = sum(scores[-3:]) / 3
                    older_avg = sum(scores[:-3]) / len(scores[:-3]) if len(scores) > 3 else scores[0]
                    if recent_avg > older_avg:
                        print(f"   Trend: 📈 Improving!")
                    elif recent_avg < older_avg:
                        print(f"   Trend: 📉 Keep practicing!")
                    else:
                        print(f"   Trend: ➡️  Stable")
    except FileNotFoundError:
        print("No data file found yet.")
    except Exception as e:
        print(f"Error analyzing trends: {e}")

def should_print_message(line, last_expected):
    """Determine if a message should be printed (filter spam)"""
    
    # Always print these important messages
    important_keywords = [
        'Level:',
        'CORRECT',
        'WRONG',
        'LEVEL_COMPLETE',
        'SCORE,',
        'GAME_START',
        'GAME_END',
        'TIMEOUT',
        'WRONG_BUTTON',
        'Seq:'
    ]
    
    for keyword in important_keywords:
        if keyword in line:
            return True, None
    
    # For "Expected:" messages, only print if it's different from the last one
    if line.startswith('Expected:'):
        if line != last_expected:
            return True, line
        else:
            return False, last_expected
    
    # Print everything else (just in case)
    return True, last_expected

def main():
    print("=" * 60)
    print("Arduino Memory Game - Enhanced Score Logger (Clean View)")
    print("=" * 60)
    print(f"Port: {SERIAL_PORT}")
    print(f"Baud Rate: {BAUD_RATE}")
    print(f"CSV File: {CSV_FILE}")
    print("=" * 60)
    print("💡 Tip: Repetitive messages are filtered for cleaner output")
    print("=" * 60)
    
    # Initialize CSV file
    initialize_csv()
    
    # Session tracking
    current_session = None
    last_level = 0
    level_start_time = None
    last_expected_message = None
    
    try:
        # Open serial connection
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
        print(f"\n✓ Connected to Arduino on {SERIAL_PORT}")
        print("Waiting for game data... (Press Ctrl+C to stop)\n")
        
        while True:
            # Read line from Arduino
            if ser.in_waiting > 0:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                
                if line:
                    # Check if we should print this message
                    should_print, last_expected_message = should_print_message(line, last_expected_message)
                    
                    if should_print:
                        print(f"Arduino: {line}")
                    
                    # Check for new level start
                    if line.startswith('Level:'):
                        try:
                            level = int(line.split()[1])
                            
                            # Start a new session if this is level 1
                            if level == 1:
                                if current_session and current_session.game_active:
                                    # End previous session if it was still active
                                    current_session.end_session()
                                    log_session(current_session)
                                
                                current_session = GameSession()
                                current_session.start_session()
                            
                            # Track level progression
                            if current_session:
                                last_level = level
                                level_start_time = time.time()
                                
                        except (IndexError, ValueError) as e:
                            print(f"Error parsing level: {e}")
                    
                    # Check for correct button press (reaction time)
                    if 'CORRECT' in line and current_session and level_start_time:
                        reaction_time = (time.time() - level_start_time) * 1000  # Convert to milliseconds
                        current_session.reaction_times.append(reaction_time)
                        print(f"   ⚡ Reaction time: {reaction_time:.0f} ms")
                    
                    # Check if it's a score line (game over)
                    if line.startswith('SCORE,'):
                        try:
                            score = int(line.split(',')[1])
                            
                            if current_session:
                                current_session.total_attempts += 1
                                current_session.levels_reached.append(score)
                                current_session.update_highest_level(score)
                                current_session.end_session()
                                
                                # Log the session
                                log_session(current_session)
                                
                                # Show trends every few games
                                if current_session.total_attempts % 5 == 0:
                                    analyze_trends()
                                
                                # Prepare for potential new session
                                current_session = None
                                level_start_time = None
                            
                        except (IndexError, ValueError) as e:
                            print(f"✗ Error parsing score: {e}")
    
    except serial.SerialException as e:
        print(f"\n✗ Serial connection error: {e}")
        print("\nTroubleshooting tips:")
        print("1. Make sure your Arduino is connected")
        print("2. Check if the port name is correct")
        print("3. Close Arduino IDE Serial Monitor if it's open")
        print("4. Try a different USB port")
        print("\nTo find your port on Mac:")
        print("  Run 'ls /dev/cu.*' in terminal")
    
    except KeyboardInterrupt:
        print("\n\n✓ Logger stopped by user")
        if current_session and current_session.game_active:
            current_session.end_session()
            log_session(current_session)
        analyze_trends()
    
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
    
    finally:
        if 'ser' in locals() and ser.is_open:
            ser.close()
            print("✓ Serial connection closed")

if __name__ == "__main__":
    main()
