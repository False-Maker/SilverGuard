"""
Utility to suppress common third-party library warnings.
"""

import warnings
import sys


def suppress_third_party_warnings():
    """Suppress known third-party library warnings that we can't control."""
    
    # Suppress webrtcvad pkg_resources deprecation warning
    warnings.filterwarnings(
        "ignore",
        message="pkg_resources is deprecated as an API.*",
        category=UserWarning,
        module="webrtcvad"
    )
    
    # Suppress other common warnings
    warnings.filterwarnings(
        "ignore",
        message=".*pkg_resources.*",
        category=UserWarning
    )
    
    # Suppress pytest cache warnings on Windows
    warnings.filterwarnings(
        "ignore",
        message=".*could not create cache path.*",
        category=UserWarning
    )


def setup_clean_environment():
    """Set up a clean environment with suppressed third-party warnings."""
    suppress_third_party_warnings()
    
    # Optionally set environment variables to reduce noise
    import os
    os.environ.setdefault('PYTHONWARNINGS', 'ignore::UserWarning:webrtcvad')


if __name__ == "__main__":
    setup_clean_environment()
    print("Warning suppression configured successfully!")