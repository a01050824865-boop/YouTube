import os
import sys
import shutil
import zipfile
import requests
import subprocess

def get_ffmpeg_path():
    """
    Checks if FFmpeg is installed and returns its path.
    1. Looks inside PyInstaller's temporary directory if compiled as single EXE.
    2. Looks in the system environment PATH.
    3. Looks inside the local './bin' folder of the project.
    """
    # 1. Check PyInstaller temporary directory (sys._MEIPASS)
    if hasattr(sys, '_MEIPASS'):
        # Check inside unpacked bin folder
        embedded_ffmpeg_bin = os.path.join(sys._MEIPASS, "bin", "ffmpeg.exe")
        if os.path.exists(embedded_ffmpeg_bin):
            return embedded_ffmpeg_bin
        # Check inside unpacked root folder
        embedded_ffmpeg_root = os.path.join(sys._MEIPASS, "ffmpeg.exe")
        if os.path.exists(embedded_ffmpeg_root):
            return embedded_ffmpeg_root

    # 2. Check system PATH
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    
    # 3. Check local bin/ folder
    base_dir = os.path.dirname(os.path.abspath(__file__))
    local_ffmpeg = os.path.join(base_dir, "bin", "ffmpeg.exe")
    if os.path.exists(local_ffmpeg):
        return local_ffmpeg
    
    return None

def is_ffmpeg_installed():
    """
    Returns True if FFmpeg is verified to work properly, False otherwise.
    """
    path = get_ffmpeg_path()
    if not path:
        return False
    try:
        # Prevent popup window on Windows when calling subprocess
        startupinfo = None
        if os.name == 'nt':
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            
        subprocess.run(
            [path, "-version"], 
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL, 
            check=True, 
            startupinfo=startupinfo
        )
        return True
    except Exception:
        return False

def download_and_extract_ffmpeg(progress_callback=None):
    """
    Downloads FFmpeg Essentials zip from gyan.dev and extracts the executables
    directly into the local project 'bin' directory. Reports progress as 0-100 float.
    """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    local_bin_dir = os.path.join(base_dir, "bin")
    os.makedirs(local_bin_dir, exist_ok=True)
    
    # Gyan.dev official stable release zip (approx 95MB)
    url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
    temp_zip_path = os.path.join(base_dir, "ffmpeg_temp.zip")
    
    try:
        # Stream download to track progress
        response = requests.get(url, stream=True, timeout=20)
        total_size = int(response.headers.get('content-length', 0))
        
        downloaded = 0
        chunk_size = 1024 * 1024  # 1MB
        
        with open(temp_zip_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=chunk_size):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback and total_size > 0:
                        percent = (downloaded / total_size) * 80  # Max 80% for download stage
                        progress_callback(percent, f"FFmpeg 다운로드 중... ({percent:.1f}%)")
                        
        # Extraction stage (80% - 95%)
        if progress_callback:
            progress_callback(85.0, "FFmpeg 압축 해제 중...")
            
        with zipfile.ZipFile(temp_zip_path, 'r') as zip_ref:
            for member in zip_ref.namelist():
                filename = os.path.basename(member)
                # We only want these two core binaries
                if filename in ["ffmpeg.exe", "ffprobe.exe"]:
                    source_bytes = zip_ref.read(member)
                    target_path = os.path.join(local_bin_dir, filename)
                    with open(target_path, 'wb') as target_file:
                        target_file.write(source_bytes)
                        
        # Cleaning temporary zip
        if progress_callback:
            progress_callback(95.0, "임시 파일 정리 중...")
            
        if os.path.exists(temp_zip_path):
            os.remove(temp_zip_path)
            
        if progress_callback:
            progress_callback(100.0, "FFmpeg 엔진 설치 완료!")
        return True
        
    except Exception as e:
        if os.path.exists(temp_zip_path):
            try:
                os.remove(temp_zip_path)
            except Exception:
                pass
        raise e
