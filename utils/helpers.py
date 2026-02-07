"""
Utility Functions for Audio-to-Visual Pipeline
===============================================
Common helper functions used across modules.
"""

import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Union
from scipy import interpolate


def normalize_array(arr: np.ndarray, min_val: float = 0.0, max_val: float = 1.0) -> np.ndarray:
    """
    Normalize an array to a specified range.
    
    Args:
        arr: Input numpy array
        min_val: Minimum value of output range
        max_val: Maximum value of output range
        
    Returns:
        Normalized array
    """
    arr_min = np.min(arr)
    arr_max = np.max(arr)
    
    if arr_max - arr_min == 0:
        return np.full_like(arr, (min_val + max_val) / 2)
    
    normalized = (arr - arr_min) / (arr_max - arr_min)
    return normalized * (max_val - min_val) + min_val


def interpolate_to_fps(
    data: np.ndarray,
    original_times: np.ndarray,
    target_fps: int,
    duration: float
) -> np.ndarray:
    """
    Interpolate time-series data to match target FPS.
    
    Args:
        data: Original data array
        original_times: Time points of original data
        target_fps: Target frames per second
        duration: Total duration in seconds
        
    Returns:
        Interpolated data array matching target FPS
    """
    num_frames = int(duration * target_fps)
    target_times = np.linspace(0, duration, num_frames)
    
    # Create interpolation function
    f = interpolate.interp1d(
        original_times,
        data,
        kind='linear',
        bounds_error=False,
        fill_value=(data[0], data[-1])
    )
    
    return f(target_times)


def create_timestamp() -> str:
    """Create a timestamp string for file naming."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted string like "2m 30s" or "1h 5m 30s"
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"


def ensure_path(path: Union[str, Path]) -> Path:
    """
    Ensure a path exists and return as Path object.
    
    Args:
        path: Path string or Path object
        
    Returns:
        Path object with parent directories created
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def smooth_curve(data: np.ndarray, window_size: int = 5) -> np.ndarray:
    """
    Apply moving average smoothing to reduce jitter.
    
    Args:
        data: Input data array
        window_size: Size of smoothing window
        
    Returns:
        Smoothed data array
    """
    if len(data) < window_size:
        return data
    
    kernel = np.ones(window_size) / window_size
    smoothed = np.convolve(data, kernel, mode='same')
    
    # Fix edges
    half_window = window_size // 2
    smoothed[:half_window] = data[:half_window]
    smoothed[-half_window:] = data[-half_window:]
    
    return smoothed


def exponential_decay(
    data: np.ndarray,
    decay_rate: float = 0.9
) -> np.ndarray:
    """
    Apply exponential decay for smoother visual transitions.
    
    Args:
        data: Input data array (peaks/onsets)
        decay_rate: Decay multiplier per sample
        
    Returns:
        Data with exponential decay applied
    """
    result = np.zeros_like(data)
    current = 0.0
    
    for i, val in enumerate(data):
        # New peak or decayed value
        current = max(val, current * decay_rate)
        result[i] = current
    
    return result
