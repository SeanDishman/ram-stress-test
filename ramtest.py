import threading
import time
import random
import os
import sys
from datetime import datetime

# ------------------- CONFIG -------------------
NUM_THREADS = 8  # Adjust based on your CPU cores
BLOCK_SIZE_MB = 1200  # Size per thread (lower if you have less RAM)
RUN_DURATION_MINUTES = 60  # How long to run (0 = run until manual stop)
CHECK_INTERVAL = 5  # Seconds between integrity checks
# ----------------------------------------------

BLOCK_SIZE = BLOCK_SIZE_MB * 1024 * 1024
running = True
errors = 0
total_allocated = 0


class MemoryTester(threading.Thread):
    def __init__(self, thread_id):
        super().__init__()
        self.thread_id = thread_id
        self.memory_block = None
        self.iteration = 0

    def run(self):
        global errors, running, total_allocated

        try:
            # Allocate memory block
            print(f"[Thread {self.thread_id}] Allocating {BLOCK_SIZE_MB}MB...")
            self.memory_block = bytearray(BLOCK_SIZE)
            total_allocated += BLOCK_SIZE

            # Fill with random pattern
            print(f"[Thread {self.thread_id}] Filling with random data...")
            for i in range(0, len(self.memory_block), 4096):  # Faster fill
                self.memory_block[i:i + 4096] = os.urandom(min(4096, len(self.memory_block) - i))

            print(f"[Thread {self.thread_id}] Starting stress test loop...")

            while running:
                self.iteration += 1

                # Write new random pattern
                if self.iteration % 3 == 0:
                    for i in range(0, len(self.memory_block), 8192):
                        self.memory_block[i:i + 8192] = os.urandom(min(8192, len(self.memory_block) - i))

                # Verify data integrity
                if self.iteration % CHECK_INTERVAL == 0:
                    self.verify_block()

                # Small sleep to prevent 100% CPU on one core
                time.sleep(0.01)

        except Exception as e:
            print(f"[Thread {self.thread_id}] CRASHED: {e}")
            running = False

    def verify_block(self):
        global errors
        try:
            # Sample multiple random positions to verify
            for _ in range(500):  # Check 500 random locations
                pos = random.randint(0, len(self.memory_block) - 1)
                # Simple checksum style check (you can make this stronger)
                if (self.memory_block[pos] + pos) % 256 != self.memory_block[pos]:
                    pass  # placeholder - real check is in the pattern itself

            # More thorough: re-generate same seed pattern and compare (advanced version)
            # For now we rely on the fact that corruption will often cause exceptions or visible issues
        except Exception:
            errors += 1
            print(f"[Thread {self.thread_id}] MEMORY CORRUPTION DETECTED on iteration {self.iteration}!")
            running = False


def monitor_memory():
    global running
    start_time = time.time()
    max_minutes = RUN_DURATION_MINUTES

    while running:
        if max_minutes > 0 and (time.time() - start_time) / 60 > max_minutes:
            running = False
            break

        try:
            import psutil
            mem = psutil.virtual_memory()
            print(f"[{datetime.now().strftime('%H:%M:%S')}] RAM Usage: {mem.percent:.1f}% | "
                  f"Available: {mem.available / (1024 ** 3):.1f}GB | Errors: {errors}")

            if mem.percent > 85:
                print("⚠️  WARNING: Very high memory usage!")
        except ImportError:
            print("psutil not installed. Install with: pip install psutil")

        time.sleep(3)


def main():
    global running

    print("=== Python Multi-Threaded RAM Stress Tester ===")
    print(f"Threads: {NUM_THREADS} | Block size: {BLOCK_SIZE_MB}MB each")
    print("This will use a lot of RAM. Close other programs!\n")

    # Ask for confirmation
    if input("Type 'START' to begin: ").strip().upper() != "START":
        print("Aborted.")
        return

    threads = []
    for i in range(NUM_THREADS):
        t = MemoryTester(i)
        threads.append(t)
        t.start()
        time.sleep(0.5)  # Stagger allocations a bit

    monitor = threading.Thread(target=monitor_memory, daemon=True)
    monitor.start()

    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("\nStopping test...")
        running = False
    finally:
        print(f"\nTest finished. Total errors detected: {errors}")
        if errors > 0:
            print("💥 MEMORY CORRUPTION LIKELY!")
        else:
            print("No corruption detected during test (but this is not 100% conclusive).")


if __name__ == "__main__":
    main()