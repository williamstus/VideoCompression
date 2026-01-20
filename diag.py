import sys
import importlib.util

print("Python path:", sys.executable)
print("\nChecking moviepy installation:")

spec = importlib.util.find_spec("moviepy")
if spec:
    print(f"moviepy found at: {spec.origin}")
    import moviepy
    print(f"moviepy version: {moviepy.__version__}")
    print(f"\nContents of moviepy package:")
    import os
    moviepy_dir = os.path.dirname(spec.origin)
    print(os.listdir(moviepy_dir))
else:
    print("moviepy not found!")