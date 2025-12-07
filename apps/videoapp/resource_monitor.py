"""
STANDALONE RESOURCE MONITOR FOR VIDEO EDITING
Monitors CPU, RAM, Disk I/O in real-time for any external process
Run this in a separate terminal while running your video editing code
"""

import psutil
import time
import matplotlib.pyplot as plt
import pandas as pd
import threading
import os
from datetime import datetime
import numpy as np

class VideoEditingResourceMonitor:
    def __init__(self, update_interval=1.0):
        self.update_interval = update_interval
        self.monitoring = False
        self.data = []
        self.start_time = None
        self.operation_name = "Video Editing"
        
    def start_monitoring(self):
        """Start the resource monitoring"""
        self.monitoring = True
        self.start_time = time.time()
        self.data = []  # Clear previous data
        
        print("🚀 Starting Resource Monitor for Video Editing")
        print("=" * 60)
        print("Monitoring: CPU%, RAM%, Disk I/O, Process Count")
        print("Press Ctrl+C to stop monitoring")
        print("=" * 60)
        
        # Start monitoring thread
        self.monitor_thread = threading.Thread(target=self._monitor_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
        
    def _monitor_loop(self):
        """Main monitoring loop"""
        # Initial disk I/O counters
        prev_disk_io = psutil.disk_io_counters()
        
        while self.monitoring:
            try:
                # Get current timestamp
                current_time = time.time() - self.start_time
                
                # System CPU usage
                cpu_percent = psutil.cpu_percent(interval=0.1)
                
                # System memory usage
                memory = psutil.virtual_memory()
                memory_percent = memory.percent
                memory_used_gb = memory.used / (1024**3)  # Convert to GB
                
                # Disk I/O - calculate differences
                current_disk_io = psutil.disk_io_counters()
                if prev_disk_io:
                    read_speed = (current_disk_io.read_bytes - prev_disk_io.read_bytes) / self.update_interval
                    write_speed = (current_disk_io.write_bytes - prev_disk_io.write_bytes) / self.update_interval
                else:
                    read_speed = write_speed = 0
                
                prev_disk_io = current_disk_io
                
                # Count Python processes (likely video editing related)
                python_processes = 0
                total_processes = 0
                for proc in psutil.process_iter(['name']):
                    total_processes += 1
                    try:
                        if 'python' in proc.info['name'].lower():
                            python_processes += 1
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                
                # Store all data
                self.data.append({
                    'timestamp': current_time,
                    'cpu_percent': cpu_percent,
                    'memory_percent': memory_percent,
                    'memory_used_gb': memory_used_gb,
                    'disk_read_mb_s': read_speed / 1024 / 1024,  # MB/s
                    'disk_write_mb_s': write_speed / 1024 / 1024,  # MB/s
                    'python_processes': python_processes,
                    'total_processes': total_processes
                })
                
                # Display real-time information
                self._display_realtime_stats(
                    current_time, cpu_percent, memory_percent, 
                    memory_used_gb, read_speed, write_speed, python_processes
                )
                
                time.sleep(self.update_interval)
                
            except Exception as e:
                print(f"\n❌ Monitoring error: {e}")
                break
    
    def _display_realtime_stats(self, elapsed, cpu, memory_percent, memory_gb, read_speed, write_speed, python_procs):
        """Display real-time statistics in a formatted way"""
        # Clear line and print stats
        stats_line = (
            f"⏱️ {elapsed:6.1f}s | "
            f"💻 CPU: {cpu:5.1f}% | "
            f"💾 RAM: {memory_percent:5.1f}% ({memory_gb:5.2f}GB) | "
            f"📁 Disk: R:{read_speed/1024/1024:5.1f}MB/s W:{write_speed/1024/1024:5.1f}MB/s | "
            f"🐍 Python: {python_procs}"
        )
        print(f"\r{stats_line}", end="", flush=True)
    
    def stop_monitoring(self):
        """Stop the monitoring process"""
        self.monitoring = False
        if hasattr(self, 'monitor_thread'):
            self.monitor_thread.join(timeout=2)
        print("\n\n✅ Monitoring stopped")
    
    def generate_report(self):
        """Generate comprehensive report after monitoring"""
        if not self.data:
            print("❌ No data collected")
            return
        
        df = pd.DataFrame(self.data)
        
        print("\n" + "="*70)
        print("📊 VIDEO EDITING RESOURCE USAGE REPORT")
        print("="*70)
        
        # Summary statistics
        duration = df['timestamp'].max()
        avg_cpu = df['cpu_percent'].mean()
        max_cpu = df['cpu_percent'].max()
        avg_memory = df['memory_percent'].mean()
        max_memory = df['memory_percent'].max()
        peak_memory_gb = df['memory_used_gb'].max()
        total_read_gb = (df['disk_read_mb_s'] * self.update_interval).sum() / 1024
        total_write_gb = (df['disk_write_mb_s'] * self.update_interval).sum() / 1024
        
        print(f"📈 Monitoring Duration: {duration:.1f} seconds")
        print(f"💻 CPU Usage: Avg {avg_cpu:.1f}%, Peak {max_cpu:.1f}%")
        print(f"💾 Memory Usage: Avg {avg_memory:.1f}%, Peak {max_memory:.1f}%")
        print(f"💽 Peak Memory: {peak_memory_gb:.2f} GB")
        print(f"📁 Disk I/O: Read {total_read_gb:.2f} GB, Write {total_write_gb:.2f} GB")
        print(f"🐍 Max Python Processes: {df['python_processes'].max()}")
        
        # Performance analysis
        high_cpu_time = len(df[df['cpu_percent'] > 80]) * self.update_interval
        high_memory_time = len(df[df['memory_percent'] > 80]) * self.update_interval
        
        print(f"🔥 High CPU Time (>80%): {high_cpu_time:.1f}s ({high_cpu_time/duration*100:.1f}%)")
        print(f"💥 High Memory Time (>80%): {high_memory_time:.1f}s ({high_memory_time/duration*100:.1f}%)")
        
        return df
    
    def create_visualizations(self, df, save_dir="monitor_results"):
        """Create visualizations of the collected data"""
        os.makedirs(save_dir, exist_ok=True)
        
        # Create a comprehensive dashboard
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle('Video Editing Resource Usage Analysis', fontsize=16, fontweight='bold')
        
        # Plot 1: CPU and Memory
        ax1.plot(df['timestamp'], df['cpu_percent'], label='CPU %', color='red', linewidth=2)
        ax1.plot(df['timestamp'], df['memory_percent'], label='Memory %', color='blue', linewidth=2)
        ax1.set_title('CPU and Memory Usage')
        ax1.set_xlabel('Time (seconds)')
        ax1.set_ylabel('Percentage (%)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        ax1.set_ylim(0, 100)
        
        # Plot 2: Disk I/O
        ax2.plot(df['timestamp'], df['disk_read_mb_s'], label='Read Speed', color='green', linewidth=2)
        ax2.plot(df['timestamp'], df['disk_write_mb_s'], label='Write Speed', color='orange', linewidth=2)
        ax2.set_title('Disk I/O Speed')
        ax2.set_xlabel('Time (seconds)')
        ax2.set_ylabel('Speed (MB/s)')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        # Plot 3: Memory Usage in GB
        ax3.plot(df['timestamp'], df['memory_used_gb'], label='Memory Used', color='purple', linewidth=2)
        ax3.set_title('Memory Usage (GB)')
        ax3.set_xlabel('Time (seconds)')
        ax3.set_ylabel('Memory (GB)')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        # Plot 4: Process Count
        ax4.plot(df['timestamp'], df['python_processes'], label='Python Processes', color='brown', linewidth=2)
        ax4.plot(df['timestamp'], df['total_processes']/100, label='Total Processes/100', color='gray', linewidth=1, alpha=0.7)
        ax4.set_title('Process Monitoring')
        ax4.set_xlabel('Time (seconds)')
        ax4.set_ylabel('Process Count')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # Save the plot
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        plot_filename = f"{save_dir}/resource_usage_{timestamp}.png"
        plt.savefig(plot_filename, dpi=300, bbox_inches='tight')
        print(f"📈 Visualization saved: {plot_filename}")
        
        # Show plot
        plt.show()
        
        # Create a summary CSV
        csv_filename = f"{save_dir}/resource_data_{timestamp}.csv"
        df.to_csv(csv_filename, index=False)
        print(f"📄 Data saved: {csv_filename}")
    
    def run_interactive_monitor(self):
        """Run the monitor interactively"""
        print("🎬 Video Editing Resource Monitor - Standalone Version")
        print("=" * 60)
        print("This tool monitors system resources while you run video editing code.")
        print("Keep this running in a separate terminal during your video processing.")
        print()
        
        # Get monitoring parameters
        try:
            interval = float(input("Enter update interval in seconds (default 1.0): ") or "1.0")
        except ValueError:
            interval = 1.0
            print("Using default interval: 1.0 second")
        
        self.update_interval = interval
        
        print(f"\n🔄 Update interval: {interval} seconds")
        print("Starting monitoring in 3 seconds...")
        
        for i in range(3, 0, -1):
            print(f"{i}...", end=" ", flush=True)
            time.sleep(1)
        print("GO!")
        
        try:
            # Start monitoring
            self.start_monitoring()
            
            # Wait for user to stop
            input("\n\nPress Enter to stop monitoring...")
            
        except KeyboardInterrupt:
            print("\n\n⏹️  Stopping monitor...")
        finally:
            self.stop_monitoring()
            
            # Generate report
            df = self.generate_report()
            
            # Ask if user wants visualizations
            if df is not None:
                response = input("\nGenerate visualizations? (y/n): ").lower().strip()
                if response in ['y', 'yes']:
                    self.create_visualizations(df)
            
            print("\n🎉 Monitoring completed!")
            print("💡 Use this data to optimize your video editing workflow")

def quick_monitor(duration=60, interval=1.0):
    """
    Quick monitoring function for fixed duration
    Useful for benchmarking specific operations
    """
    monitor = VideoEditingResourceMonitor(update_interval=interval)
    
    print(f"⏱️  Quick Monitor - Running for {duration} seconds")
    monitor.start_monitoring()
    
    try:
        time.sleep(duration)
    except KeyboardInterrupt:
        pass
    finally:
        monitor.stop_monitoring()
        df = monitor.generate_report()
        if df is not None:
            monitor.create_visualizations(df, "quick_monitor_results")
        
        return df

if __name__ == "__main__":
    # Install required packages:
    # pip install psutil matplotlib pandas numpy
    
    # Check dependencies
    try:
        import psutil
        import matplotlib.pyplot as plt
        import pandas as pd
    except ImportError as e:
        print(f"❌ Missing required package: {e}")
        print("Please install: pip install psutil matplotlib pandas numpy")
        exit(1)
    
    print("🎬 STANDALONE VIDEO EDITING RESOURCE MONITOR")
    print("=" * 60)
    print("Choose monitoring mode:")
    print("1. Interactive Monitor (run until you stop it)")
    print("2. Quick Monitor (fixed duration - good for benchmarking)")
    print("3. Real-time Monitor with custom interval")
    
    try:
        choice = input("Enter choice (1/2/3): ").strip()
        
        if choice == "1":
            monitor = VideoEditingResourceMonitor()
            monitor.run_interactive_monitor()
            
        elif choice == "2":
            try:
                duration = int(input("Enter duration in seconds (default 60): ") or "60")
                df = quick_monitor(duration=duration)
            except ValueError:
                print("Invalid duration, using 60 seconds")
                df = quick_monitor(duration=60)
                
        elif choice == "3":
            try:
                interval = float(input("Enter update interval in seconds (default 0.5): ") or "0.5")
                monitor = VideoEditingResourceMonitor(update_interval=interval)
                monitor.run_interactive_monitor()
            except ValueError:
                print("Invalid interval, using 0.5 seconds")
                monitor = VideoEditingResourceMonitor(update_interval=0.5)
                monitor.run_interactive_monitor()
                
        else:
            print("Invalid choice. Starting interactive monitor...")
            monitor = VideoEditingResourceMonitor()
            monitor.run_interactive_monitor()
            
    except KeyboardInterrupt:
        print("\n\n👋 Monitor stopped by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")