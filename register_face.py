"""
Face Registration Tool for JARVIS
Run this file to register your face for authentication.

Usage:
    python register_face.py
    python register_face.py "Your Name"
"""
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.face_auth import FaceAuthenticator
import config


def main():
    print("""
    +-------------------------------------------------------+
    |                                                       |
    |           JARVIS Face Registration                    |
    |                                                       |
    |   Register your face to access the JARVIS system      |
    |                                                       |
    +-------------------------------------------------------+
    """)
    
    # Get username from command line or prompt
    if len(sys.argv) > 1:
        username = sys.argv[1]
    else:
        username = input("Enter your name: ").strip()
        if not username:
            print("[ERROR] Name is required!")
            return
    
    print(f"\n[*] Registering face for: {username}")
    print("[*] Instructions:")
    print("    - Look at the camera")
    print("    - Wait for 'Face detected!' message")
    print("    - Press SPACE to capture")
    print("    - Press Q to cancel\n")
    
    # Initialize authenticator
    auth = FaceAuthenticator(data_dir=config.FACE_AUTH_DATA_DIR)
    
    # Register face
    result = auth.register_face(username)
    
    if result.get("success"):
        print("\n" + "=" * 50)
        print(f"[SUCCESS] {result['message']}")
        print("=" * 50)
        print("\nYou can now run 'python jarvis.py' to authenticate and use JARVIS.")
    else:
        print("\n" + "=" * 50)
        print(f"[ERROR] {result.get('error', 'Registration failed')}")
        print("=" * 50)


if __name__ == "__main__":
    main()
